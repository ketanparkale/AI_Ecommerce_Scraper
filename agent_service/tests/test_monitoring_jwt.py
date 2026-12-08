
import asyncio
import json
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from langchain_core.messages import AIMessage
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from app.agents.agent_context import AgentContext
from app.models.product_models import ProductResponse
from app.tools import monitoring_tools


async def run_test() -> None:
    captured = {"watch_requests": []}
    variant_id = uuid4()
    watch_id = uuid4()
    image_url = "https://images.example.com/product.jpg"

    class FakeMonitoringClient:
        def __init__(self, access_token: str):
            captured["access_token"] = access_token

        async def resolve_product(self, product_url: str):
            captured["product_url"] = product_url

            return SimpleNamespace(
                title="Adidas Running Shoes",
                variants=[
                    SimpleNamespace(
                        variant_id=str(variant_id),
                        size="UK 8",
                        color="Black",
                        is_available=True,
                        current_price=Decimal("3000"),
                    )
                ],
            )

        async def create_watch(self, request):
            captured["watch_requests"].append(request)

            return SimpleNamespace(watch_id=watch_id)

    class FakeScraperClient:
        async def scrape(self, product_url: str) -> ProductResponse:
            captured["scraped_product_url"] = product_url
            return ProductResponse(
                title="Adidas Running Shoes",
                image_url=image_url,
                colors=[],
            )

    # Replace the real HTTP client with our fake client.
    original_client = monitoring_tools.MonitoringClient
    monitoring_tools.MonitoringClient = FakeMonitoringClient

    try:
        scraper_client = FakeScraperClient()
        tools = [
            monitoring_tools.create_price_watch_tool(scraper_client),
            monitoring_tools.create_size_availability_watch_tool(
                scraper_client
            ),
        ]

        builder = StateGraph(
            MessagesState,
            context_schema=AgentContext,
        )

        builder.add_node("tools", ToolNode(tools))
        builder.add_edge(START, "tools")

        graph = builder.compile()

        result = await graph.ainvoke(
            {
                "messages": [
                    AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "name": "create_price_watch",
                                "args": {
                                    "product_url": (
                                        "https://www.flipkart.com/test-product"
                                    ),
                                    "target_price": 2500,
                                    "size": "UK 8",
                                    "color": "Black",
                                },
                                "id": "test-price-watch-1",
                                "type": "tool_call",
                            },
                            {
                                "name": "create_size_availability_watch",
                                "args": {
                                    "product_url": (
                                        "https://www.flipkart.com/test-product"
                                    ),
                                    "size": "UK 8",
                                    "color": "Black",
                                },
                                "id": "test-availability-watch-1",
                                "type": "tool_call",
                            },
                        ],
                    )
                ]
            },
            context={
                "access_token": "test-jwt-token",
            },
        )

        responses = [
            json.loads(message.content)
            for message in result["messages"][-2:]
        ]
        assert all(response["success"] for response in responses), responses
        assert len(captured["watch_requests"]) == 2
        # Verify JWT propagation.
        assert captured["access_token"] == "test-jwt-token"

        # Verify product resolution.
        assert captured["product_url"] == (
            "https://www.flipkart.com/test-product"
        )
        assert captured["scraped_product_url"] == (
            "https://www.flipkart.com/test-product"
        )

        # Verify the correct watch configuration.
        price_request = next(
            request
            for request in captured["watch_requests"]
            if request.monitor_price
        )
        availability_request = next(
            request
            for request in captured["watch_requests"]
            if request.monitor_availability
        )
        for request in (price_request, availability_request):
            assert request.product_variant_id == str(variant_id)
            assert request.img_url == image_url
            assert request.model_dump(
                by_alias=True,
                exclude_none=True,
            )["imgUrl"] == image_url

        assert price_request.target_price == Decimal("2500")
        assert price_request.monitor_price is True
        assert price_request.monitor_availability is False
        assert availability_request.target_price is None
        assert availability_request.monitor_price is False
        assert availability_request.monitor_availability is True

        # Verify successful tool response.
        assert all(
            response["watch_id"] == str(watch_id)
            for response in responses
        )

        print("Monitoring tool execution successful!")
        print("JWT propagation verified.")
        print("Product resolution verified.")
        print("Price and availability watch requests verified.")
        print("No real HTTP request was made.")

    finally:
        monitoring_tools.MonitoringClient = original_client


if __name__ == "__main__":
    asyncio.run(run_test())
