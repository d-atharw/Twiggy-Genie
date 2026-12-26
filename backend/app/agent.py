
import asyncio
import json
import os
import re
import time
import token

from google import genai
from google.genai import types
from google.genai import errors

from starlette.concurrency import run_in_threadpool

from backend.app.agent_prompt import SYSTEM_PROMPT
from backend.app.chat_memory import load_state, save_state
from backend.app.mcp_client import connect_mcp


USER_LOCKS = {}

MODEL_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "track_order"
}

YES_WORDS = {
    "yes", "yes please", "confirm",
    "confirm order", "place order",
    "yes, place order", "haan", "ha", "han",
    "haan kar do", "confirm kar do"
}

NO_WORDS = {
    "no", "no thanks", "not now",
    "don't order", "nahi", "nahin"
}


def normalize_message(message):
    return message.strip().lower().rstrip(".!?")


def extract_budget(message):
    match = re.search(
        r"(?:under|below|within|up to|budget(?: of)?)"
        r"\s*(?:₹|rs\.?|inr)?\s*(\d[\d,]*)",
        message,
        flags=re.IGNORECASE
    )

    if match:
        amount = int(
            match.group(1).replace(",", "")
        )

        return amount if amount > 0 else None

    return None


def clean_schema(value):
    """
    Remove defaults and titles from MCP input schemas.
    Optional nullable arguments can simply be omitted.
    """

    if isinstance(value, list):
        return [clean_schema(item) for item in value]

    if not isinstance(value, dict):
        return value

    if "anyOf" in value:
        variants = [
            item for item in value["anyOf"]
            if item.get("type") != "null"
        ]

        if len(variants) == 1:
            return clean_schema(variants[0])

    return {
        key: clean_schema(item)
        for key, item in value.items()
        if key not in {
            "title", "default", "additionalProperties"
        }
    }


async def call_mcp(session, name, arguments):
    result = await session.call_tool(
        name,
        arguments=arguments
    )

    if result.isError:
        return {
            "error": " ".join(
                item.text
                for item in result.content
                if hasattr(item, "text")
            )
        }

    if result.structuredContent is not None:
        return result.structuredContent

    return {
        "result": " ".join(
            item.text
            for item in result.content
            if hasattr(item, "text")
        )
    }


def preview_text(cart):
    lines = ["Here's your order preview:"]

    for item in cart["items"]:
        lines.append(
            f"- {item['name']} x{item['quantity']} "
            f"- Rs. {item['line_total']}"
        )

    lines.append(f"Total: Rs. {cart['total']}")

    if cart["items"]:
        eta = max(
            item["eta_minutes"]
            for item in cart["items"]
        )
        lines.append(f"Estimated delivery: {eta} minutes")

    if cart["requires_additional_confirmation"]:
        lines.append(
            "This order requires additional confirmation."
        )

    lines.append(
        "Would you like me to place this order? "
        "Reply yes to confirm."
    )

    return "\n".join(lines)

async def generate_with_retry(client, model, contents, config):
    max_attempts = 3

    for attempt in range(max_attempts):
        try:
            return await run_in_threadpool(
                client.models.generate_content,
                model=model,
                contents=contents,
                config=config,
            )

        except errors.APIError as exc:
            retryable = exc.code in (
                429,
                500,
                502,
                503,
                504,
            )

            if not retryable or attempt == max_attempts - 1:
                raise

            delay = 15 * (2 ** attempt)

            print(
                f"[Genie] Gemini error {exc.code}. "
                f"Retrying in {delay} seconds...",
                flush=True,
            )

            await asyncio.sleep(delay)

async def run_agent(token, profile, message):

    started = time.monotonic()

    user_id = profile["id"]

    lock = USER_LOCKS.setdefault(
        user_id, asyncio.Lock()
    )

    async with lock:

        history, pending = await run_in_threadpool(
            load_state, user_id
        )

        normalized = normalize_message(message)

        tool_count = 0
        input_tokens = 0
        output_tokens = 0

        answer = ""
        order = None

        print("[Genie] Connecting to MCP...", flush=True)

        async with connect_mcp(token) as session:

            print("[Genie] MCP connected", flush=True)

            # Handle real user approval outside the LLM.
            if pending and normalized in YES_WORDS:

                old_pending = pending
                pending = None

                # Consume the pending chat approval before
                # attempting the order.
                await run_in_threadpool(
                    save_state,
                    user_id,
                    history,
                    None
                )

                yield {
                    "type": "tool_call",
                    "name": "place_order",
                    "arguments": {
                        "confirmation_id": "[protected]"
                    }
                }

                tool_count += 1

                result = await call_mcp(
                    session,
                    "place_order",
                    {
                        "confirmation_id":
                            old_pending["confirmation_id"]
                    }
                )

                public_result = {
                    key: value
                    for key, value in result.items()
                    if key != "confirmation_id"
                }

                yield {
                    "type": "tool_result",
                    "name": "place_order",
                    "result": public_result
                }

                if result.get("error"):
                    answer = (
                        "I couldn't place your order: "
                        + result["error"]
                        + ". Please request a new preview."
                    )

                elif result.get("status") == "RECONFIRM_REQUIRED":

                    pending = {
                        "confirmation_id":
                            result["confirmation_id"],
                        "expires_at": result["expires_at"],
                        "cart": old_pending["cart"]
                    }

                    answer = (
                        f"Your total is Rs. "
                        f"{pending['cart']['total']}, "
                        "which exceeds Rs. 2000. "
                        "Please reply yes again to confirm."
                    )

                else:
                    order = result.get("order")

                    if order:
                        answer = (
                            "Your order has been placed! "
                            f"Order ID: {order['order_id']}. "
                            f"Total: Rs. {order['total']}."
                        )

                        yield {
                            "type": "order",
                            "order": order
                        }
                    else:
                        answer = (
                            "The order could not be verified. "
                            "Please check before retrying."
                        )

            # User declines the pending order.
            elif pending and normalized in NO_WORDS:

                pending = None

                answer = (
                    "No problem. I haven't placed the order. "
                    "Your items are still in your cart."
                )

            # Explicit cancellation with an order ID.
            elif re.fullmatch(
                r"cancel order [a-f0-9-]{36}",
                normalized
            ):
                order_id = normalized.split()[-1]

                pending = None
                tool_count += 1

                yield {
                    "type": "tool_call",
                    "name": "cancel_order",
                    "arguments": {"order_id": order_id}
                }

                result = await call_mcp(
                    session,
                    "cancel_order",
                    {"order_id": order_id}
                )

                yield {
                    "type": "tool_result",
                    "name": "cancel_order",
                    "result": result
                }

                if result.get("error"):
                    answer = result["error"]
                else:
                    answer = "Your order has been cancelled."

            else:
                # Any new request invalidates the previous
                # pending chat approval.
                pending = None

                await run_in_threadpool(
                    save_state,
                    user_id,
                    history,
                    None
                )

                key = os.getenv("GEMINI_API_KEY")
                model = os.getenv("GEMINI_MODEL")

                if not key or not model:
                    raise RuntimeError(
                        "Gemini configuration is missing"
                    )

                print("[Genie] Discovering tools...", flush=True)
                discovery = await session.list_tools()
                print("[Genie] Tools discovered", flush=True)

                declarations = [
                    types.FunctionDeclaration(
                        name=tool.name,
                        description=tool.description or "",
                        parameters_json_schema=clean_schema(
                            tool.inputSchema
                        )
                    )
                    for tool in discovery.tools
                    if tool.name in MODEL_TOOLS
                ]

                safe_profile = {
                    "city": profile["city"],
                    "diet": profile["diet"],
                    "allergens": profile["allergens"],
                    "budget": profile["budget"]
                }

                config = types.GenerateContentConfig(
                    system_instruction=(
                        SYSTEM_PROMPT
                        + "\nAuthenticated user profile:\n"
                        + json.dumps(safe_profile)
                    ),
                    tools=[
                        types.Tool(
                            function_declarations=declarations
                        )
                    ],
                    automatic_function_calling=(
                        types.AutomaticFunctionCallingConfig(
                            disable=True
                        )
                    ),
                    temperature=0.2,
                    max_output_tokens=2048
                )

                contents = [
                    types.Content(
                        role=entry["role"],
                        parts=[
                            types.Part.from_text(
                                text=entry["text"]
                            )
                        ]
                    )
                    for entry in history
                ]

                contents.append(
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_text(text=message)
                        ]
                    )
                )

                request_budget = extract_budget(message)
                cart_changed = False

                with genai.Client(
                    api_key=key,
                    http_options=types.HttpOptions(timeout=45000)
                ) as client:

                    for _ in range(8):

                        parts = []
                        round_text = ""
                        usage = None

                        print("[Genie] Calling Gemini...", flush=True)

                        response = await generate_with_retry(
                            client=client,
                            model=model,
                            contents=contents,
                            config=config,
                        )

                        print("[Genie] Gemini responded", flush=True)

                        usage = response.usage_metadata

                        if response.candidates:
                            content = response.candidates[0].content

                            if content and content.parts:
                                parts = content.parts

                                for part in parts:
                                    if part.text and not part.thought:
                                        round_text += part.text

                                        yield {
                                            "type": "text_delta",
                                            "text": part.text
                                        }

                        if usage:
                            input_tokens += (
                                usage.prompt_token_count or 0
                            )

                            output_tokens += (
                                usage.candidates_token_count or 0
                            ) + (
                                getattr(
                                    usage,
                                    "thoughts_token_count",
                                    0
                                ) or 0
                            )

                        calls = [
                            part.function_call
                            for part in parts
                            if part.function_call is not None
                        ]

                        if not calls:
                            answer = round_text.strip()
                            break

                        contents.append(
                            types.Content(
                                role="model",
                                parts=parts
                            )
                        )

                        responses = []

                        for call in calls:

                            name = call.name
                            arguments = dict(call.args or {})

                            if (
                                name not in MODEL_TOOLS
                                or tool_count >= 12
                            ):
                                result = {
                                    "error": (
                                        "Tool unavailable or "
                                        "tool-call limit reached"
                                    )
                                }

                            else:
                                if (
                                    name == "add_to_cart"
                                    and request_budget is not None
                                ):
                                    arguments["max_total"] = min(
                                        request_budget,
                                        arguments.get(
                                            "max_total"
                                        ) or request_budget
                                    )

                                yield {
                                    "type": "tool_call",
                                    "name": name,
                                    "arguments": arguments
                                }

                                tool_count += 1

                                result = await call_mcp(
                                    session, name, arguments
                                )

                                yield {
                                    "type": "tool_result",
                                    "name": name,
                                    "result": result
                                }

                                if (
                                    name == "add_to_cart"
                                    and not result.get("error")
                                ):
                                    cart_changed = True

                                    yield {
                                        "type": "cart",
                                        "cart": result
                                    }

                            response_args = {
                                "name": name,
                                "response": result
                            }

                            if getattr(call, "id", None):
                                response_args["id"] = call.id

                            responses.append(
                                types.Part(
                                    function_response=(
                                        types.FunctionResponse(
                                            **response_args
                                        )
                                    )
                                )
                            )

                        contents.append(
                            types.Content(
                                role="user",
                                parts=responses
                            )
                        )

                    else:
                        answer = (
                            "I couldn't complete the request. "
                            "Please try a more specific request."
                        )

                # Create confirmation only after cart edits,
                # or when the user explicitly requests checkout.
                checkout_requested = normalized in {
                    "checkout", "place my order",
                    "order my cart", "preview order"
                }

                if cart_changed or checkout_requested:

                    yield {
                        "type": "tool_call",
                        "name": "preview_order",
                        "arguments": {}
                    }

                    tool_count += 1

                    result = await call_mcp(
                        session,
                        "preview_order",
                        {}
                    )

                    if not result.get("error"):

                        pending = result

                        yield {
                            "type": "tool_result",
                            "name": "preview_order",
                            "result": {
                                "cart": result["cart"],
                                "expires_at": result["expires_at"]
                            }
                        }

                        yield {
                            "type": "preview",
                            "cart": result["cart"],
                            "expires_at": result["expires_at"]
                        }

                        answer = preview_text(result["cart"])

                    else:
                        yield {
                            "type": "tool_result",
                            "name": "preview_order",
                            "result": result
                        }

                        if not answer:
                            answer = result["error"]

        if not answer:
            answer = "Could you clarify what you'd like to order?"

        history.extend([
            {"role": "user", "text": message},
            {"role": "model", "text": answer}
        ])

        await run_in_threadpool(
            save_state,
            user_id,
            history,
            pending
        )

        yield {
            "type": "message",
            "text": answer
        }

        yield {
            "type": "done",
            "metrics": {
                "tool_calls": tool_count,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "latency_ms": round(
                    (time.monotonic() - started) * 1000
                )
            }
        }
