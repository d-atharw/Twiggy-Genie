
import os

from contextlib import asynccontextmanager

import httpx

from mcp import ClientSession
from mcp.client.streamable_http import (
    streamable_http_client
)


@asynccontextmanager
async def connect_mcp(token: str):

    port = os.getenv("PORT", "8000")

    url = os.getenv(
        "MCP_INTERNAL_URL",
        f"http://127.0.0.1:{port}/mcp"
    )

    async with httpx.AsyncClient(
        headers={
            "Authorization": f"Bearer {token}"
        },
        timeout=40
    ) as http_client:

        async with streamable_http_client(
            url,
            http_client=http_client
        ) as (read, write, _):

            async with ClientSession(
                read, write
            ) as session:

                await session.initialize()

                yield session
