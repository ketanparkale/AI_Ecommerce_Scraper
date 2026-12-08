
import json
import logging
import re

from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.output_parsers import PydanticOutputParser

from app.agents.graph_state import AgentState
from app.models.agent_response import ReviewSummary
from app.prompts.product_prompt import product_assistant_prompt
from app.models.api_models import AnswerSection
from app.agents.agent_context import AgentContext

logger = logging.getLogger(__name__)

THINK_PATTERN = re.compile(r"<think>.*?</think>", re.DOTALL)


def _turn_messages(state: AgentState) -> list:
    """
    Return the latest user message and all messages generated
    during the current conversation turn.
    """

    messages = state.get("messages", [])

    last_human_index = next(
        (
            index
            for index in range(len(messages) - 1, -1, -1)
            if isinstance(messages[index], HumanMessage)
        ),
        -1,
    )

    if last_human_index == -1:
        return []

    return messages[last_human_index:]


def _last_ai_text(state: AgentState) -> str:
    """Get the latest assistant response for the current turn."""

    for message in reversed(_turn_messages(state)):

        if (
            isinstance(message, AIMessage)
            and not message.tool_calls
            and message.content
        ):
            return str(message.content).strip()

    return ""

def _build_review_evidence(
    review_search_results: list[dict],
) -> str:
    """
    Build structured review evidence for the final-answer LLM.

    Keeps the original review fields and excludes no evidence
    returned by the search service.
    """

    evidence = []

    for item in review_search_results:
        review = item.get("review", {})

        evidence.append({
            "title": review.get("title"),
            "text": review.get("text"),
            "rating": review.get("rating"),
            "author": review.get("author"),
            "date": review.get("date"),
            "match_type": item.get("match_type"),
            "distance": item.get("distance"),
        })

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

    MAX_REVIEW_SEARCH_ATTEMPTS = 2
    # Bind tools to the LLM.
    llm_with_tools = llm.bind_tools(tools)

    builder = StateGraph(
        AgentState,
        context_schema=AgentContext
    )


    async def reset_request_state(state: AgentState):

        return {
            "review_search_status": None,
            "review_search_results": [],
            "answer": None,
        }


    async def agent_node(state: AgentState):

        prompt_value = product_assistant_prompt.invoke({
            "messages": state["messages"]
        })

        response = await llm_with_tools.ainvoke(prompt_value)

        # Clean reasoning tags before storing a direct response
        # in graph state and Redis checkpoints.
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

        return {
            "messages": [response]
        }


    async def format_response_node(state: AgentState):
        review_search_results = state.get("review_search_results", [])

        # No review search results are available.
        # This can happen when the agent answers a normal product question
        # without invoking review-search tools.
        if not review_search_results:
            draft = _strip_think(_last_ai_text(state))

            return {
                "answer": ReviewSummary(
                    summary=(
                        draft
                        or "No relevant customer reviews were retrieved."
                    ),
                    sections=[],
                    reviews=[],
                )
            }

        parser = PydanticOutputParser(
            pydantic_object=ReviewSummary
        )

        # Extract the latest user question.
        user_message = ""

        for message in reversed(_turn_messages(state)):
            if isinstance(message, HumanMessage):
                user_message = str(message.content)
                break

        if not user_message:
            logger.warning("Could not find the current user question.")

        # Prepare review evidence.
        review_evidence = _build_review_evidence(
            review_search_results
        )

        format_instructions = parser.get_format_instructions()

        prompt = f"""
            You are an ecommerce customer-review analysis assistant.

            Your task is to answer the user's question using only the
            retrieved customer reviews.

            USER QUESTION:
            {user_message}

            RETRIEVED REVIEW EVIDENCE:
            {review_evidence}

            HOW TO ANALYSE THE EVIDENCE:

            1. Each item represents one retrieved customer review.
            2. Read the review title and text carefully.
            3. Use the rating and author only when present.
            4. match_type identifies whether the result is a semantic or keyword match.
            5. distance is a similarity distance. Lower values indicate greater similarity.
            6. Do not use similarity scores as proof that a review supports a claim.

            ANSWER REQUIREMENTS:

            1. Answer the user's exact question first.
            2. Use only the supplied review evidence.
            3. Distinguish direct matches from related observations.
            4. Do not treat a high rating as evidence of a specific product feature.
            5. Do not invent customer experiences, names, ratings, dates or quotations.
            6. Quote review text accurately.
            7. If no review directly answers the question, say so.
            8. Mention how many reviews were retrieved.
            9. Do not claim that all customer reviews were searched.
            10. If reviews conflict, present both sides.
            11. Do not calculate percentages or claim majority opinion unless supported
                by the retrieved data.

            OUTPUT FORMAT:

            {format_instructions}

            Return only the structured output. Do not include Markdown code fences.
            """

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
                    "Could not generate or parse formatted answer (attempt %s)",
                    attempt + 1,
                )

        if answer is None:
            answer = ReviewSummary(
                summary=(
                    f"I retrieved {len(review_search_results)} reviews, "
                    "but could not summarise them reliably. "
                    "Please try again."
                ),
                sections=[],
                reviews=[],
            )

        return {
            "answer": answer,
            "messages": [
                AIMessage(content=answer.summary)
            ],
        }

    # Handle empty search results

    async def no_matches_node(state: AgentState):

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
                        "relevant matches after two search attempts."
                    ),
                )
            ],
            reviews=[],
        )

        return {
            "answer": answer,
            "messages": [
                AIMessage(content=answer.summary)
            ],
        }

    # Handle search errors

    async def search_error_node(state: AgentState):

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
            "messages": [
                AIMessage(content=answer.summary)
            ],
        }
 

    def route_after_agent(state: AgentState) -> str:

        last_message = state["messages"][-1]

        # The LLM requested one or more tools.
        if (
            isinstance(last_message, AIMessage)
            and last_message.tool_calls
        ):
            return "tools"

        # The LLM answered directly.
        return "format_response"



    def route_after_tools(state: AgentState) -> str:
        """
        Route after tool execution.

        Successful searches go to formatting.
        A first no-match result gets one retry through the agent.
        A second no-match result goes to the no-matches response.
        Errors go directly to the error response.
        """

        status = state.get("review_search_status")

        if status == "success":
            return "format_response"

        if status == "no_matches":
            messages = _turn_messages(state)

            search_attempts = sum(
                1
                for message in messages
                if isinstance(message, AIMessage)
                for tool_call in message.tool_calls
                if tool_call.get("name") == "search_product_reviews"
            )

            logger.info(
                "Review search returned no matches | attempts=%s",
                search_attempts,
            )

            if search_attempts < MAX_REVIEW_SEARCH_ATTEMPTS:
                logger.info("Retrying review search with different keywords.")
                return "agent"

            logger.info("Review search attempts exhausted.")
            return "no_matches"

        if status == "error":
            return "search_error"

        # Other tools, such as product or monitoring tools,
        # should return control to the agent.
        return "agent"


    # Graph wiring

    builder.add_node(
        "reset_request_state",
        reset_request_state,
    )

    builder.add_node(
        "agent",
        agent_node,
    )

    builder.add_node(
        "tools",
        ToolNode(tools),
    )

    builder.add_node(
        "format_response",
        format_response_node,
    )

    builder.add_node(
        "no_matches",
        no_matches_node,
    )

    builder.add_node(
        "search_error",
        search_error_node,
    )

    builder.add_edge(
        START,
        "reset_request_state",
    )

    builder.add_edge(
        "reset_request_state",
        "agent",
    )

    builder.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "format_response": "format_response",
        }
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

    builder.add_edge(
        "format_response",
        END,
    )

    builder.add_edge(
        "no_matches",
        END,
    )

    builder.add_edge(
        "search_error",
        END,
    )

    return builder.compile(
        checkpointer=checkpointer
    )
