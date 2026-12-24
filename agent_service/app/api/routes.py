
import logging
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.errors import GraphRecursionError
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.rag.redis_review_store import ensure_review_index
from app.database.redis_client import connect_redis, close_redis, get_redis
from fastapi.middleware.cors import CORSMiddleware
from app.models.api_models import (
    AgentRequest,
    AgentResponse,
    AgentAnswer,
)
from app import dependencies


logger = logging.getLogger(__name__)

security = HTTPBearer(
    scheme_name="Bearer Authentication",
    auto_error=False,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_redis()

    try:
        await ensure_review_index()
        await dependencies.initialize_agent_graph()
        yield
    finally:
        await close_redis()


app = FastAPI(
    title="Ecommerce AI Agent API",
    description="AI-powered ecommerce assistant",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_agent_graph() -> CompiledStateGraph:
    return dependencies.get_agent_graph()



@app.post("/agent/chat", response_model=AgentResponse)
async def chat(
    request: AgentRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    graph: CompiledStateGraph = Depends(get_agent_graph),
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authorization header is required.",
        )

    if credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Bearer authentication is required.",
        )

    access_token = credentials.credentials

    try:
        conversation_id = request.conversation_id or uuid4()

        config = {
            "configurable": {
                "thread_id": str(conversation_id)
            },
            "recursion_limit": 15,

            # LangSmith tracing information
            "run_name": "ShopPilot Agent Chat",

            "tags": [
                "shoppilot",
                "agent-chat",
                "development",
            ],

            "metadata": {
                "environment": "development",
                "application": "shoppilot",
                "endpoint": "/agent/chat",
            },
        }

        logger.info(
            "Processing conversation: %s",
            conversation_id,
        )

        try:
            result = await graph.ainvoke(
                {
                    "messages": [
                        HumanMessage(content=request.message)
                    ]
                },
                config=config,
                context={
                    "access_token": access_token,
                },
            )

        except GraphRecursionError:
            logger.warning(
                "Agent recursion limit reached for conversation: %s",
                conversation_id,
            )

            return AgentResponse(
                conversation_id=conversation_id,
                answer=AgentAnswer(
                    summary=(
                        "I reached the maximum processing steps "
                        "for this request. Please try a more specific question."
                    )
                ),
                tool_results=[],
                iteration_limit_reached=True,
            )

        structured_answer = result.get("answer")

        if structured_answer is None:
            answer = AgentAnswer(
                summary="I couldn't generate an answer. Please try again."
            )
        else:
            if hasattr(structured_answer, "model_dump"):
                structured_answer = structured_answer.model_dump()

            answer = AgentAnswer.model_validate(structured_answer)

        messages = result.get("messages", [])

        last_human_index = max(
            (
                index
                for index, message in enumerate(messages)
                if isinstance(message, HumanMessage)
            ),
            default=-1,
        )

        current_turn_messages = messages[last_human_index + 1:]

        tool_results = [
            {
                "tool": message.name,
                "result": message.content,
                "error": message.status == "error",
            }
            for message in current_turn_messages
            if isinstance(message, ToolMessage)
        ]

        return AgentResponse(
            conversation_id=conversation_id,
            answer=answer,
            tool_results=tool_results,
            iteration_limit_reached=False,
        )

    except Exception:
        logger.exception("Unexpected agent error")

        raise HTTPException(
            status_code=500,
            detail="Unable to process request.",
        )


@app.get("/redis-health", tags=["Health"])
async def redis_health():
    try:
        client = get_redis()
        await client.ping()

        return {"redis": "connected"}

    except Exception:
        logger.exception("Redis health check failed")

        raise HTTPException(
            status_code=503,
            detail="Redis is unavailable",
        )
