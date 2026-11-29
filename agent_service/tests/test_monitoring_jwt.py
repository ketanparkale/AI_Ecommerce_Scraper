
import asyncio
import json
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from langchain_core.messages import AIMessage
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from app.agents.agent_context import AgentContext
from app.tools import monitoring_tools


async def run_test() -> None:
    captured = {}
    variant_id = uuid4()
    watch_id = uuid4()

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
            captured["watch_request"] = request

            return SimpleNamespace(watch_id=watch_id)

    # Replace the real HTTP client with our fake client.
    original_client = monitoring_tools.MonitoringClient
    monitoring_tools.MonitoringClient = FakeMonitoringClient

    try:
        tool = monitoring_tools.create_price_watch_tool()

        builder = StateGraph(
            MessagesState,
            context_schema=AgentContext,
        )

        builder.add_node("tools", ToolNode([tool]))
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
                            }
                        ],
                    )
                ]
            },
            context={
                "access_token": "test-jwt-token",
            },
        )

        tool_message = result["messages"][-1]
        response = json.loads(tool_message.content)
        assert response["success"] is True, response
        assert "watch_request" in captured
        # Verify JWT propagation.
        assert captured["access_token"] == "test-jwt-token"

        # Verify product resolution.
        assert captured["product_url"] == (
            "https://www.flipkart.com/test-product"
        )

        # Verify the correct watch configuration.
        request = captured["watch_request"]

        assert request.product_variant_id == str(variant_id)
        assert request.target_price == Decimal("2500")
        assert request.monitor_price is True
        assert request.monitor_availability is False

        # Verify successful tool response.
        assert response["success"] is True
        assert response["watch_id"] == str(watch_id)

        print("Monitoring tool execution successful!")
        print("JWT propagation verified.")
        print("Product resolution verified.")
        print("Price watch request verified.")
        print("No real HTTP request was made.")

    finally:
        monitoring_tools.MonitoringClient = original_client


if __name__ == "__main__":
    asyncio.run(run_test())
