
import json
import os

from typing import Literal

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import (
    get_access_token
)
from mcp.server.transport_security import (
    TransportSecuritySettings
)

from backend.app.database import SessionLocal
from backend.app.auth import authenticate_token

from backend.app.commerce import (
    search_restaurants as search_service,
    get_filtered_menu
)

from backend.app.cart import get_cart, update_cart

from backend.app.orders import (
    preview_order as preview_service,
    place_order as place_service,
    track_order as track_service,
    cancel_order as cancel_service
)

from backend.app.commerce_schemas import (
    SearchFilters,
    SearchResult,
    MenuResult
)

from backend.app.order_schemas import (
    CartUpdate,
    CartResponse,
    OrderPreview,
    PlaceOrderResponse,
    OrderResponse
)


class TwiggyTokenVerifier:

    async def verify_token(
        self, token: str
    ) -> AccessToken | None:

        return await run_in_threadpool(
            self.verify_sync, token
        )

    def verify_sync(
        self, token: str
    ) -> AccessToken | None:

        with SessionLocal() as db:
            try:
                user = authenticate_token(token, db)

                return AccessToken(
                    token=token,
                    client_id=user.id,
                    scopes=["twiggy:order"]
                )

            except HTTPException:
                return None


allowed_hosts = [
    "localhost",
    "localhost:*",
    "127.0.0.1",
    "127.0.0.1:*"
]

allowed_hosts.extend(
    host.strip()
    for host in os.getenv(
        "MCP_ALLOWED_HOSTS", ""
    ).split(",")
    if host.strip()
)

render_host = os.getenv("RENDER_EXTERNAL_HOSTNAME")

if render_host:
    allowed_hosts.append(render_host)

mcp = FastMCP(
    name="Twiggy Genie",

    instructions=(
        "Search and order food using Twiggy. "
        "Respect all user dietary and allergen restrictions. "
        "Never attempt to bypass guardrails. "
        "Always show an order preview and wait for explicit "
        "user confirmation before calling place_order. "
        "If additional confirmation is required, ask the "
        "user again before continuing."
    ),

    stateless_http=True,
    json_response=True,
    streamable_http_path="/mcp",

    token_verifier=TwiggyTokenVerifier(),

    auth=AuthSettings(
        issuer_url=os.getenv(
            "MCP_BASE_URL"
        ) or os.getenv(
            "RENDER_EXTERNAL_URL"
        ) or "http://localhost:8000",
        resource_server_url=None,
        required_scopes=["twiggy:order"]
    ),

    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed_hosts,
        allowed_origins=[
            "http://localhost:*",
            "http://127.0.0.1:*"
        ]
    )
)


def execute_sync(token, operation, *args):
    with SessionLocal() as db:
        user = authenticate_token(token, db)

        return operation(db, user, *args)


async def execute_tool(operation, *args):
    access_token = get_access_token()

    if access_token is None:
        raise ToolError("Authentication required")

    try:
        return await run_in_threadpool(
            execute_sync,
            access_token.token,
            operation,
            *args
        )

    except HTTPException as error:
        if isinstance(error.detail, str):
            message = error.detail
        else:
            message = json.dumps(
                error.detail,
                ensure_ascii=False
            )

        raise ToolError(message) from error

    except LookupError as error:
        raise ToolError(str(error)) from error


@mcp.tool()
async def search_restaurants(
    query: str | None = None,
    cuisine: str | None = None,
    diet: Literal[
        "veg", "jain", "eggetarian", "nonveg"
    ] | None = None,
    max_price: int | None = None,
    min_rating: float | None = None,
    min_dish_rating: float | None = None,
    max_eta_minutes: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    exclude_allergens: list[str] | None = None,
    limit: int = 10
) -> SearchResult:
    """
    Search restaurants and compatible dishes in the user's city.
    Filter by cuisine, dish name, diet, price, rating, spice,
    allergens and maximum delivery ETA.

    User profile restrictions are always enforced.
    """

    filters = SearchFilters(
        query=query,
        cuisine=cuisine,
        diet=diet,
        max_price=max_price,
        min_rating=min_rating,
        min_dish_rating=min_dish_rating,
        max_eta_minutes=max_eta_minutes,
        min_spice=min_spice,
        max_spice=max_spice,
        exclude_allergens=exclude_allergens or [],
        limit=limit
    )

    return await execute_tool(
        search_service,
        filters
    )


@mcp.tool()
async def get_menu(
    restaurant_id: str,
    max_price: int | None = None,
    max_spice: int | None = None,
    exclude_allergens: list[str] | None = None
) -> MenuResult:
    """
    Retrieve compatible dishes from a specific restaurant.
    Use the original restaurant ID, such as R001.
    """

    filters = SearchFilters(
        max_price=max_price,
        max_spice=max_spice,
        exclude_allergens=exclude_allergens or []
    )

    return await execute_tool(
        get_filtered_menu,
        restaurant_id,
        filters
    )


@mcp.tool()
async def add_to_cart(
    dish_id: str | None = None,
    quantity: int = 1,
    action: Literal[
        "add", "set", "remove", "clear"
    ] = "add",
    max_total: int | None = None
) -> CartResponse:
    """
    Modify the authenticated user's shopping cart.

    Use add to increase quantity, set to change quantity,
    remove to remove a dish, and clear to empty the cart.

    Supply max_total for a user-requested spending limit.
    Diet, allergies, availability and budget are enforced.
    """

    request = CartUpdate(
        dish_id=dish_id,
        quantity=quantity,
        action=action,
        max_total=max_total
    )

    return await execute_tool(
        update_cart,
        request
    )

@mcp.tool()
async def view_cart() -> CartResponse:
    """
    View the authenticated user's current cart,
    quantities, total price, budget and validation issues.
    """

    return await execute_tool(get_cart)


@mcp.tool()
async def preview_order() -> OrderPreview:
    """
    Generate an order preview and a confirmation ID
    that expires in five minutes.

    Show the complete preview to the user and wait
    for explicit approval before placing the order.
    """

    return await execute_tool(preview_service)


@mcp.tool()
async def place_order(
    confirmation_id: str
) -> PlaceOrderResponse:
    """
    Place an order using a valid confirmation ID.

    Call only after the user explicitly approves the preview.

    If status is RECONFIRM_REQUIRED, ask the user again
    and use the returned second confirmation ID only
    after receiving additional approval.
    """

    return await execute_tool(
        place_service,
        confirmation_id
    )


@mcp.tool()
async def track_order(
    order_id: str
) -> OrderResponse:
    """
    Retrieve the current delivery status of an order
    belonging to the authenticated user.
    """

    return await execute_tool(
        track_service,
        order_id
    )


@mcp.tool()
async def cancel_order(
    order_id: str
) -> OrderResponse:
    """
    Cancel an order belonging to the authenticated user
    before the restaurant begins preparing it.

    Only cancel when explicitly requested by the user.
    """

    return await execute_tool(
        cancel_service,
        order_id
    )

mcp_app = mcp.streamable_http_app()