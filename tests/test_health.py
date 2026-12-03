import asyncio

from aiohttp.test_utils import TestClient, TestServer

from main import build_health_app


def test_health_returns_ok():
    async def check():
        async with TestClient(TestServer(build_health_app())) as client:
            response = await client.get("/health")
            assert response.status == 200
            assert await response.text() == "ok"

    asyncio.run(check())
