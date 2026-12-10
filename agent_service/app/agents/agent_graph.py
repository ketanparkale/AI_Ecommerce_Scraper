
import json
import logging
import re

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import PydanticOutputParser
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode

from app.agents.agent_context import AgentContext
from app.agents.graph_state import AgentState
from app.models.agent_response import ReviewSummary
from app.models.api_models import AnswerSection
from app.prompts.product_prompt import product_assistant_prompt
from app.prompts.review_analysis_prompt import REVIEW_ANALYSIS_PROMPT

logger = logging.getLogger(__name__)

THINK_PATTERN = re.compile(r"<think>.*?</think>", re.DOTALL)

MAX_REVIEW_SEARCH_ATTEMPTS = 2


def _turn_messages(state: AgentState) -> list:
    """Return the latest user message and all messages after it."""
    messages = state.get("messages", [])

    last_human_index = next(
        (
            index
            for index in range(len(messages) - 1, -1, -1)
            if isinstance(messages[index], HumanMessage)
        ),
        -1,
    )

    return messages[last_human_index:] if last_human_index >= 0 else []


def _latest_user_text(state: AgentState) -> str:
    """Get the latest user message as text."""
    for message in reversed(_turn_messages(state)):
        if isinstance(message, HumanMessage):
            return str(message.content)

    return ""


def _last_ai_text(state: AgentState) -> str:
    """Get the latest assistant text response for the current turn."""
    for message in reversed(_turn_messages(state)):
        if (
            isinstance(message, AIMessage)
            and not message.tool_calls
            and message.content
        ):
            return str(message.content).strip()

    return ""


def _review_search_attempts(state: AgentState) -> int:
    """Count review search tool calls during the current turn."""
    return sum(
        1
        for message in _turn_messages(state)
        if isinstance(message, AIMessage)
        for tool_call in message.tool_calls
        if tool_call.get("name") == "search_product_reviews"
    )


def _build_review_evidence(results: list[dict]) -> str:
    """Convert retrieved reviews into structured evidence for the LLM."""
    evidence = []

    for item in results:
        review = item.get("review", {})

        evidence.append(
            {
                "title": review.get("title"),
                "text": review.get("text"),
                "rating": review.get("rating"),
                "author": review.get("author"),
                "date": review.get("date"),
                "match_type": item.get("match_type"),
                "distance": item.get("distance"),
            }
        )

    return json.dumps(
        evidence,
        ensure_ascii=False,
        default=str,
        indent=2,
    )


def _strip_think(text: str) -> str:
    """Remove Qwen reasoning tags from the response."""
    return THINK_PATTERN.sub("", text or "").strip()


def build_agent_graph(llm, tools, checkpointer):
    llm_with_tools = llm.bind_tools(tools)

    tool_names = {
        getattr(tool, "name", None)
        for tool in tools
    }

    if "search_product_reviews" not in tool_names:
        raise ValueError(
            "The agent tools must include 'search_product_reviews'."
        )

    builder = StateGraph(
        AgentState,
        context_schema=AgentContext,
    )

    async def reset_request_state(state: AgentState):
        """Clear request-specific values before processing a new turn."""
        return {
            "review_search_status": None,
            "review_search_results": [],
            "answer": None,
        }

    async def agent_node(state: AgentState):
        """Let the LLM decide whether to answer or call a tool."""
        prompt_value = product_assistant_prompt.invoke(
            {"messages": state["messages"]}
        )

        response = await llm_with_tools.ainvoke(prompt_value)

        if not response.tool_calls and isinstance(response.content, str):
            response = response.model_copy(
                update={
                    "content": _strip_think(response.content)
                }
            )

        logger.info(
            "Agent response | tool_calls=%s",
            len(response.tool_calls),
        )

        return {"messages": [response]}

    async def format_response_node(state: AgentState):
        """Format review evidence or preserve a normal agent response."""
        review_results = state.get("review_search_results", [])

        # No review evidence: return the normal agent response.
        if not review_results:
            draft = _strip_think(_last_ai_text(state))

            answer = ReviewSummary(
                summary=draft or "I couldn't generate a response.",
                sections=[],
                reviews=[],
            )

            return {"answer": answer}

        parser = PydanticOutputParser(
            pydantic_object=ReviewSummary
        )

        prompt = REVIEW_ANALYSIS_PROMPT.format(
            user_question=_latest_user_text(state),
            product_context=(
                state.get("current_product_title") or "Not available"
            ),
            review_evidence=_build_review_evidence(review_results),
            format_instructions=parser.get_format_instructions(),
        )

        answer = None

        for attempt in range(2):
            try:
                response = await llm.ainvoke(prompt)

                answer = parser.parse(
                    _strip_think(str(response.content))
                )

                break

            except Exception:
                logger.exception(
                    "Review response formatting failed | attempt=%s",
                    attempt + 1,
                )

        if answer is None:
            answer = ReviewSummary(
                summary=(
                    f"I retrieved {len(review_results)} reviews, "
                    "but couldn't summarise them reliably. "
                    "Please try again."
                ),
                sections=[],
                reviews=[],
            )

        return {
            "answer": answer,
            "messages": [AIMessage(content=answer.summary)],
        }

    async def no_matches_node(state: AgentState):
        """Handle review searches that returned no relevant matches."""
        answer = ReviewSummary(
            summary=(
                "I couldn't find sufficiently relevant customer reviews "
                "to answer your question."
            ),
            sections=[
                AnswerSection(
                    title="Search results",
                    content=(
                        "The review search returned no sufficiently "
                        "relevant matches after the allowed attempts."
                    ),
                )
            ],
            reviews=[],
        )

        return {
            "answer": answer,
            "messages": [AIMessage(content=answer.summary)],
        }

    async def search_error_node(state: AgentState):
        """Handle review retrieval failures."""
        answer = ReviewSummary(
            summary=(
                "I couldn't retrieve the reviews needed to answer "
                "that question right now. Please try again later."
            ),
            sections=[],
            reviews=[],
        )

        return {
            "answer": answer,
            "messages": [AIMessage(content=answer.summary)],
        }

    def route_after_agent(state: AgentState) -> str:
        """Route based on the LLM's response."""
        last_message = state["messages"][-1]

        if (
            isinstance(last_message, AIMessage)
            and last_message.tool_calls
        ):
            return "tools"

        return "format_response"

    def route_after_tools(state: AgentState) -> str:
        """Route according to the result of the executed tools."""
        status = state.get("review_search_status")

        if status == "success":
            return "format_response"

        if status == "no_matches":
            attempts = _review_search_attempts(state)

            logger.info(
                "Review search returned no matches | attempts=%s",
                attempts,
            )

            if attempts < MAX_REVIEW_SEARCH_ATTEMPTS:
                return "agent"

            return "no_matches"

        if status == "error":
            return "search_error"

        # Other tools, such as product and monitoring tools,
        # return control to the agent.
        return "agent"

    # Register nodes.
    builder.add_node("reset_request_state", reset_request_state)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", ToolNode(tools))
    builder.add_node("format_response", format_response_node)
    builder.add_node("no_matches", no_matches_node)
    builder.add_node("search_error", search_error_node)

    # Register edges.
    builder.add_edge(START, "reset_request_state")
    builder.add_edge("reset_request_state", "agent")

    builder.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "format_response": "format_response",
        },
    )

    builder.add_conditional_edges(
        "tools",
        route_after_tools,
        {
            "agent": "agent",
            "format_response": "format_response",
            "no_matches": "no_matches",
            "search_error": "search_error",
        },
    )

    builder.add_edge("format_response", END)
    builder.add_edge("no_matches", END)
    builder.add_edge("search_error", END)

    return builder.compile(checkpointer=checkpointer)
