
import json
import logging
from typing import Annotated, Any

from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, StructuredTool
from langgraph.prebuilt import InjectedState
from langgraph.types import Command
from langsmith import traceable

from app.services.review_search_service import ReviewSearchService

logger = logging.getLogger(__name__)

MAX_REVIEW_DISTANCE = 0.70

@traceable
def create_review_search_tool(
    review_search_service: ReviewSearchService,
) -> StructuredTool:
    async def search_product_reviews(
        query: str,
        state: Annotated[dict, InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
        limit: int = 10,
        min_rating: float | None = None,
        max_rating: float | None = None,
    ) -> Command:
        def make_result(status: str, data: dict[str, Any]) -> Command:
            return Command(
                update={
                    "review_search_status": status,
                    "review_search_results": data.get("reviews", []),
                    "messages": [
                        ToolMessage(
                            content=json.dumps(
                                data,
                                ensure_ascii=False,
                                default=str,
                            ),
                            tool_call_id=tool_call_id,
                        )
                    ],
                }
            )

        product_id = state.get("current_product_id")

        if not product_id:
            return make_result(
                "error",
                {
                    "error": (
                        "No active product found. "
                        "Please provide a product URL first."
                    )
                },
            )

        normalized_query = query.strip()
        if not normalized_query:
            return make_result(
                "error",
                {"error": "The review search query cannot be empty."},
            )

        if limit < 1 or limit > 50:
            return make_result(
                "error",
                {"error": "The review search limit must be between 1 and 50."},
            )

        if (
            min_rating is not None
            and max_rating is not None
            and min_rating > max_rating
        ):
            return make_result(
                "error",
                {"error": "min_rating cannot be greater than max_rating."},
            )

        logger.info(
            "Review search | product_id=%s | query=%r | limit=%s",
            product_id,
            normalized_query,
            limit,
        )

        try:
            results = await review_search_service.search_similar_reviews(
                product_id=product_id,
                query=normalized_query,
                limit=limit,
                min_rating=min_rating,
                max_rating=max_rating,
                max_distance=MAX_REVIEW_DISTANCE,
            )

            if not results:
                return make_result(
                    "no_matches",
                    {
                        "status": "no_matches",
                        "message": (
                            "No sufficiently relevant reviews were found "
                            "for this query."
                        ),
                        "reviews": [],
                    },
                )

            reviews = [
                {
                    "review": result.review.model_dump(
                        mode="json",
                        exclude={"embedding"},
                        exclude_none=True,
                    ),
                    "distance": result.score,
                    "match_type": result.match_type,
                }
                for result in results
            ]

            return make_result(
                "success",
                {
                    "status": "success",
                    "reviews": reviews,
                },
            )

        except Exception:
            logger.exception(
                "Review search failed | product_id=%s | query=%r",
                product_id,
                normalized_query,
            )

            return make_result(
                "error",
                {
                    "error": "Unable to search product reviews right now."
                },
            )

    return StructuredTool.from_function(
        coroutine=search_product_reviews,
        name="search_product_reviews",
        description="""
        Search customer reviews stored for the active product.

        Use this tool for questions requiring customer-review evidence,
        including durability, lifespan, reliability, defects, complaints,
        comfort, cushioning, fit, sizing, quality, authenticity, and usability.

        Search again for every new review-related question.
        Do not use previous search results as a substitute for a new search.

        Provide short topic keywords in query.
        Use limit=10 unless the user requests fewer results.
        Only apply rating filters when the user explicitly requests them.

        This tool searches reviews already stored. It does not fetch new reviews.
        """
    )
