
import asyncio

import httpx

from mcp import ClientSession
from mcp.client.streamable_http import (
    streamable_http_client
)


BASE_URL = "http://localhost:8000"


async def main():

    async with httpx.AsyncClient() as api:

        response = await api.post(
            f"{BASE_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Bengaluru",
                "budget": 500
            }
        )

        response.raise_for_status()

        token = response.json()["token"]

    print("Evaluation token created successfully.")

    async with httpx.AsyncClient(
        headers={
            "Authorization": f"Bearer {token}"
        },
        timeout=30
    ) as http_client:

        async with streamable_http_client(
            f"{BASE_URL}/mcp",
            http_client=http_client
        ) as (read, write, _):

            async with ClientSession(
                read, write
            ) as session:

                await session.initialize()

                print("MCP connection successful.")

                result = await session.list_tools()

                names = {tool.name for tool in result.tools}

                print("\nAvailable MCP tools:")

                for name in sorted(names):
                    print("-", name)

                required = {
                    "search_restaurants",
                    "get_menu",
                    "add_to_cart",
                    "view_cart",
                    "preview_order",
                    "place_order",
                    "track_order",
                    "cancel_order"
                }

                assert required.issubset(names)

                search = await session.call_tool(
                    "search_restaurants",
                    arguments={
                        "max_price": 300,
                        "min_spice": 4,
                        "limit": 3
                    }
                )

                assert not search.isError

                print("\nSearch results:")
                print(search.structuredContent)

                menu = await session.call_tool(
                    "get_menu",
                    arguments={
                        "restaurant_id": "R001"
                    }
                )

                assert not menu.isError

                print("\nMenu retrieved successfully.")

                cart = await session.call_tool(
                    "view_cart",
                    arguments={}
                )

                assert not cart.isError

                print("\nCart:")
                print(cart.structuredContent)

                print("\nAll MCP smoke tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
