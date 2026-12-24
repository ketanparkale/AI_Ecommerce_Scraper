from pydantic import BaseModel, Field


class RetrievalAssessment(BaseModel):
    is_relevant: bool = Field(
        description=(
            "Whether the retrieved reviews contain sufficient "
            "evidence to answer the user's question."
        )
    )

    reason: str = Field(
        description="Brief explanation of the relevance decision."
    )

    rewritten_query: str | None = Field(
        default=None,
        description=(
            "A better search query if the retrieved reviews "
            "are insufficient or irrelevant."
        )
    )