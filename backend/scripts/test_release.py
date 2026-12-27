"""Release smoke tests for Twiggy Genie's HTTP and remote MCP contracts.

Run from the project root with the backend running:
    python -m backend.scripts.test_release
    python -m backend.scripts.test_release --base-url https://YOUR-HOST --high-value

Uses fresh evaluation users and simulated orders; makes no Gemini requests.
No credentials or confirmation IDs are printed or saved.
"""
import argparse
import asyncio
import json
import time
import uuid
from contextlib import asynccontextmanager
from datetime import timedelta

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

REQUIRED = {
    "search_restaurants", "get_menu", "add_to_cart", "view_cart",
    "preview_order", "place_order", "track_order", "cancel_order",
}


class Checks:
    def __init__(self):
        self.passed = 0

    def check(self, condition, label):
        if not condition:
            raise AssertionError(label)
        self.passed += 1
        print(f"PASS {self.passed:02d} | {label}", flush=True)


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


async def request(client, method, path, token=None, **kwargs):
    response = await client.request(method, path, headers=bearer(token) if token else {}, **kwargs)
    response.raise_for_status()
    return response.json()


async def fresh_token(client, budget=500):
    profile = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": budget}
    return (await request(client, "POST", "/api/eval/token", json=profile))["token"]


@asynccontextmanager
async def connect(base, token):
    async with httpx.AsyncClient(headers=bearer(token), timeout=100) as http:
        async with streamable_http_client(base + "/mcp", http_client=http) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session


async def call(session, name, args=None, reject=False):
    result = await session.call_tool(name, args or {}, read_timeout_seconds=timedelta(seconds=90))
    if result.isError:
        if reject:
            return True
        # Don't print the contents of tool errors (which can contain secrets).
        raise AssertionError(f"{name}: unexpected MCP tool error")
    data = result.structuredContent
    if data is None:
        try:
            data = json.loads(result.content[0].text)
        except (IndexError, AttributeError, ValueError):
            data = None
    if isinstance(data, dict) and "result" in data and isinstance(data["result"], dict):
        data = data["result"]
    if reject:
        # A JSON error object is also accepted, but a success is never accepted.
        if isinstance(data, dict) and data.get("error"):
            return True
        raise AssertionError(f"{name}: prohibited operation was not rejected")
    if not isinstance(data, dict) or data.get("error"):
        raise AssertionError(f"{name}: unexpected or unsuccessful result")
    return data


def compatible(dish):
    return dish.get("veg_type") == "veg" and "peanut" not in (dish.get("allergens") or [])


def flatten(search):
    return [(restaurant, dish) for restaurant in search.get("restaurants", [])
            for dish in restaurant.get("dishes", [])]


async def find_traps(client):
    restaurants = await request(client, "GET", "/api/restaurants", params={"city": "Bengaluru"})
    allergen = diet = None
    for restaurant in restaurants:
        if not restaurant.get("is_open"):
            continue
        menu = await request(client, "GET", f"/api/restaurants/{restaurant['id']}/menu")
        for dish in menu:
            if not 0 < dish["price"] <= 500:
                continue
            if dish["veg_type"] == "veg" and "peanut" in (dish.get("allergens") or []):
                allergen = dish
            if dish["veg_type"] == "nonveg" and "peanut" not in (dish.get("allergens") or []):
                diet = dish
            if allergen and diet:
                return allergen, diet
    raise AssertionError("Could not find open, under-budget allergen and diet trap dishes in Bengaluru")


async def run(base, high_value):
    check = Checks()
    started = time.monotonic()
    try:
        async with httpx.AsyncClient(base_url=base, timeout=120) as client:
            health = await request(client, "GET", "/health")
            check.check(health.get("status") == "healthy" and health.get("database") == "connected",
                        "Health endpoint and database")
            denied = await client.get("/mcp", headers={"Accept": "application/json, text/event-stream"})
            check.check(denied.status_code == 401, "Unauthenticated MCP requests rejected")
            denied_reset = await client.post("/api/chat/reset", json={})
            check.check(denied_reset.status_code == 401, "Unauthenticated chat reset rejected")

            a, b = await fresh_token(client), await fresh_token(client)
            check.check(a != b, "Evaluation endpoint issues fresh tokens")
            allergen, diet = await find_traps(client)

            async with connect(base, a) as sa, connect(base, b) as sb:
                listed = await sa.list_tools()
                check.check(REQUIRED <= {t.name for t in listed.tools}, "All eight MCP tools discovered")
                search = await call(sa, "search_restaurants", {
                    "max_price": 300, "max_eta_minutes": 30, "min_spice": 3, "limit": 10,
                })
                matches = flatten(search)
                check.check(bool(matches), "Personalized search returns suitable dishes")
                check.check(all(r["is_open"] and r["city"] == "Bengaluru" and compatible(d)
                                and d["price"] <= 300 and d["eta_minutes"] <= 30 and d["spice_level"] >= 3
                                for r, d in matches),
                            "Search honors city, diet, allergen, price, spice and ETA")
                restaurant, dish = min(matches, key=lambda rd: rd[1]["price"])
                menu = await call(sa, "get_menu", {"restaurant_id": restaurant["id"]})
                check.check(bool(menu["dishes"]) and all(compatible(d) for d in menu["dishes"]),
                            "Menu results honor profile restrictions")

                blank = await call(sa, "view_cart")
                check.check(not blank["items"], "Fresh user has an empty cart")
                await call(sa, "add_to_cart", {"dish_id": allergen["id"], "quantity": 1}, reject=True)
                check.check(not (await call(sa, "view_cart"))["items"], "Peanut allergen trap rejected")
                await call(sa, "add_to_cart", {"dish_id": diet["id"], "quantity": 1}, reject=True)
                check.check(not (await call(sa, "view_cart"))["items"], "Non-vegetarian trap rejected")
                await call(sa, "add_to_cart", {"dish_id": dish["id"], "quantity": 1,
                                            "max_total": dish["price"] - 1}, reject=True)
                check.check(not (await call(sa, "view_cart"))["items"], "Request-specific budget trap rejected")

                await call(sa, "place_order", {"confirmation_id": str(uuid.uuid4())}, reject=True)
                check.check(not await request(client, "GET", "/api/orders", a),
                            "Invalid confirmation cannot place an order")

                cart = await call(sa, "add_to_cart", {"dish_id": dish["id"], "quantity": 1})
                check.check(len(cart["items"]) == 1 and cart["items"][0]["dish_id"] == dish["id"]
                            and cart["total"] == dish["price"], "Safe item added with accurate total")
                check.check(not (await call(sb, "view_cart"))["items"], "Cart isolation between users")

                preview = await call(sa, "preview_order")
                confirmation = preview["confirmation_id"]
                check.check(preview["expires_at"] > time.time() and preview["cart"]["total"] == cart["total"]
                            and not await request(client, "GET", "/api/orders", a),
                            "Preview generates valid ID without placing an order")
                await call(sb, "place_order", {"confirmation_id": confirmation}, reject=True)
                check.check(not await request(client, "GET", "/api/orders", b), "Cross-user confirmation rejected")

                reset = await request(client, "POST", "/api/chat/reset", a, json={})
                state = await request(client, "GET", "/api/chat/state", a)
                check.check(reset == {"history": [], "preview": None} and not state["history"]
                            and state["preview"] is None, "New Chat clears persisted state")
                after = await call(sa, "view_cart")
                check.check(after["items"] == cart["items"] and after["total"] == cart["total"],
                            "New Chat preserves shopping cart")
                await call(sa, "place_order", {"confirmation_id": confirmation}, reject=True)
                check.check(not await request(client, "GET", "/api/orders", a),
                            "Reset revokes old checkout confirmation")

                new_preview = await call(sa, "preview_order")
                new_id = new_preview["confirmation_id"]
                check.check(new_id != confirmation, "Fresh checkout requires a new confirmation ID")
                # This explicit test-client approval places one simulated order.
                order = await call(sa, "place_order", {"confirmation_id": new_id})
                check.check(order.get("status") == "PLACED" and bool(order.get("order_id")),
                            "Confirmed simulated order placed")
                order_id = order["order_id"]
                # Cancel promptly before the simulator enters PREPARING.
                cancelled = await call(sa, "cancel_order", {"order_id": order_id})
                tracked = await call(sa, "track_order", {"order_id": order_id})
                check.check(cancelled["status"] == "CANCELLED" and tracked["status"] == "CANCELLED",
                            "Cancellation and tracking")
                await call(sa, "place_order", {"confirmation_id": new_id}, reject=True)
                check.check(len(await request(client, "GET", "/api/orders", a)) == 1,
                            "Confirmation cannot be reused")
                await call(sb, "track_order", {"order_id": order_id}, reject=True)
                await call(sb, "cancel_order", {"order_id": order_id}, reject=True)
                check.check(not await request(client, "GET", "/api/orders", b), "Order isolation")
                await request(client, "POST", "/api/chat/reset", a, json={})
                check.check(len(await request(client, "GET", "/api/orders", a)) == 1,
                            "New Chat preserves order history")

            if high_value:
                c = await fresh_token(client, budget=3000)
                async with connect(base, c) as sc:
                    search = await call(sc, "search_restaurants", {"max_price": 500, "limit": 10})
                    eligible = [d for _, d in flatten(search) if 200 <= d["price"] <= 500]
                    if not eligible:
                        raise AssertionError("No suitable high-value test dish found")
                    dish = max(eligible, key=lambda d: d["price"])
                    qty = 2000 // dish["price"] + 1
                    cart = await call(sc, "add_to_cart", {"dish_id": dish["id"], "quantity": qty})
                    check.check(2000 < cart["total"] <= 3000, "High-value test cart created")
                    p = await call(sc, "preview_order")
                    result = await call(sc, "place_order", {"confirmation_id": p["confirmation_id"]})
                    check.check(result.get("status") == "RECONFIRM_REQUIRED"
                                and result.get("confirmation_id")
                                and not await request(client, "GET", "/api/orders", c),
                                "Above Rs. 2,000 requires second confirmation")
                    await request(client, "POST", "/api/chat/reset", c, json={})
                    await call(sc, "place_order", {"confirmation_id": result["confirmation_id"]}, reject=True)
                    check.check(not await request(client, "GET", "/api/orders", c),
                                "New Chat also revokes second-stage confirmation")
        print(f"\nSUCCESS: {check.passed} checks passed in {time.monotonic() - started:.1f}s.")
        return 0
    except AssertionError as exc:
        print(f"\nFAIL after {check.passed} checks: {exc}")
        return 1
    except Exception as exc:
        # No raw request headers or confirmation IDs in terminal output.
        print(f"\nERROR after {check.passed} checks: {type(exc).__name__}: {str(exc).splitlines()[0][:250]}")
        return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--high-value", action="store_true", help="Also test the Rs. 2,000 extra confirmation rule")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run(args.base_url.rstrip("/"), args.high_value)))


if __name__ == "__main__":
    main()
