
from typing import TypedDict

from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.prebuilt.tool_node import ToolRuntime


class TestContext(TypedDict):
    access_token: str


@tool
def inspect_runtime_context(
    runtime: ToolRuntime[TestContext],
) -> str:
    """Read the access token from runtime context."""
    return runtime.context["access_token"]


def test_runtime_context_injection() -> None:
    builder = StateGraph(
        MessagesState,
        context_schema=TestContext,
    )

    builder.add_node(
        "tools",
        ToolNode([inspect_runtime_context]),
    )

    builder.add_edge(START, "tools")

    graph = builder.compile()

    result = graph.invoke(
        {
            "messages": [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "inspect_runtime_context",
                            "args": {},
                            "id": "test-call-1",
                            "type": "tool_call",
                        }
                    ],
                )
            ]
        },
        context={"access_token": "test-jwt-token"},
    )

    tool_message = result["messages"][-1]

    assert tool_message.content == "test-jwt-token"

    print("Runtime context injection successful!")
    print(f"Received token: {tool_message.content}")


if __name__ == "__main__":
    test_runtime_context_injection()
