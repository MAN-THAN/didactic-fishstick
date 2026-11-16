import json
import logging
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy.orm import Session

from langchain_core.messages import AIMessageChunk
from uuid_utils.compat import uuid4

from app.database import get_db, SessionLocal
from app.services import ai_service
from app.dependencies.auth_dependency import get_current_user
from app.models.user_model import User
from app.schemas.ai_schema import AIChatRequest

from app.ai.agents.context import TaskAgentContext
from app.ai.agents.agent import task_agent as agent


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai", tags=["AI"])


# =========================================================
# DASHBOARD SUMMARY STREAM
# =========================================================

@router.get(
    "/dashboard_summary",
    response_class=EventSourceResponse,
)
async def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AsyncGenerator[ServerSentEvent, None]:
    """Stream the user's dashboard summary."""

    async for event in ai_service.stream_dashboard_summary(
        current_user,
        db,
    ):
        yield ServerSentEvent(
            event=event["event"],
            data=event["data"],
        )


# =========================================================
# SSE HELPER
# =========================================================

def create_sse_event(
    event_type: str,
    data: dict,
) -> str:
    """Format a payload as a Server-Sent Event."""

    return (
        f"event: {event_type}\n"
        f"data: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"
    )


def extract_chunk_text(message_chunk: AIMessageChunk) -> str:
    """Extract text from a LangChain message chunk."""

    content = getattr(message_chunk, "content", None)

    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts = []

        for block in content:
            if isinstance(block, dict):
                if block.get("type") in {"text", "output_text"}:
                    text = block.get("text")

                    if isinstance(text, str):
                        parts.append(text)

        return "".join(parts)

    # Fallback for integrations exposing a text property.
    text = getattr(message_chunk, "text", None)

    return text if isinstance(text, str) else ""


# =========================================================
# AGENT STREAM
# =========================================================

async def stream_agent_response(
    message: str,
    current_user: User,
    conversation_id: str,
    thread_id: str,
) -> AsyncGenerator[str, None]:
    """
    Execute the LangGraph task agent and stream frontend-friendly
    SSE events.
    """

    try:
        yield create_sse_event(
            "start",
            {"message": "AI assistant started."},
        )
        yield create_sse_event(
            "conversation",
            {"conversation_id": conversation_id},
        )

        context = TaskAgentContext(
            current_user=current_user,
            session_factory=SessionLocal,
        )
        config = {
            "configurable": {
                "thread_id": thread_id,
            },
              "run_name": "task_assistant",
            "tags": [
               "ai-task-manager",
               "development",
             ],
            "metadata": {
                "feature": "task_assistant",
                "environment": "development",
    },
        }

        yield create_sse_event(
            "agent_started",
            {
                "agent": "task_agent",
                "message": "Task agent is processing your request.",
            },
        )

        async for chunk in agent.astream(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": message,
                    }
                ]
            },
            context=context,
            config=config,
            stream_mode=[
                "messages",
                "updates",
                "custom",
            ],
            version="v2",
        ):

            # -------------------------------------------------
            # 1. STREAM LLM TOKENS AND PARTIAL TOOL CALLS
            # -------------------------------------------------

            if chunk["type"] == "messages":
                message_chunk, metadata = chunk["data"]

                # Our LangGraph LLM node is named "agent".
                if metadata.get("langgraph_node") != "agent":
                    continue

                if not isinstance(message_chunk, AIMessageChunk):
                    continue

                token_text = extract_chunk_text(message_chunk)

                if token_text:
                    yield create_sse_event(
                        "token",
                        {
                            "content": token_text,
                            "node": "agent",
                        },
                    )

                # These are partial tool-call chunks. Arguments
                # may be incomplete until the model finishes.
                tool_call_chunks = (
                    getattr(message_chunk, "tool_call_chunks", None)
                    or []
                )

                for tool_call in tool_call_chunks:
                    yield create_sse_event(
                        "tool_call_delta",
                        {
                            "name": tool_call.get("name"),
                            "args": tool_call.get("args"),
                            "id": tool_call.get("id"),
                            "index": tool_call.get("index"),
                        },
                    )

            # -------------------------------------------------
            # 2. COMPLETED NODE UPDATES
            # -------------------------------------------------

            elif chunk["type"] == "updates":
                updates = chunk["data"]

                for source, update in updates.items():
                    if not isinstance(update, dict):
                        continue

                    messages = update.get("messages") or []

                    if not isinstance(messages, (list, tuple)):
                        messages = [messages]

                    if not messages:
                        continue

                    last_message = messages[-1]

                    # Completed LLM tool-call request.
                    if source == "agent":
                        tool_calls = (
                            getattr(last_message, "tool_calls", None)
                            or []
                        )

                        for tool_call in tool_calls:
                            yield create_sse_event(
                                "tool_call",
                                {
                                    "name": tool_call.get("name"),
                                    "args": tool_call.get("args"),
                                    "id": tool_call.get("id"),
                                },
                            )

                    # Completed tool execution.
                    elif source == "tools":
                        yield create_sse_event(
                            "tool_result",
                            {
                                "name": getattr(
                                    last_message,
                                    "name",
                                    None,
                                ),
                                "tool_call_id": getattr(
                                    last_message,
                                    "tool_call_id",
                                    None,
                                ),
                                "content": getattr(
                                    last_message,
                                    "content",
                                    None,
                                ),
                            },
                        )

            # -------------------------------------------------
            # 3. CUSTOM EVENTS FROM get_stream_writer()
            # -------------------------------------------------

            elif chunk["type"] == "custom":
                custom_data = chunk["data"]

                if isinstance(custom_data, dict):
                    yield create_sse_event(
                        "tool_activity",
                        custom_data,
                    )
                else:
                    yield create_sse_event(
                        "tool_activity",
                        {"message": str(custom_data)},
                    )

        # -----------------------------------------------------
        # 4. SUCCESSFULLY COMPLETED
        # -----------------------------------------------------

        yield create_sse_event(
            "done",
            {"message": "AI assistant finished."},
        )

    except Exception:
        # Keep detailed errors in server logs, not in client output.
        logger.exception("Error while streaming task agent response")

        yield create_sse_event(
            "error",
            {
                "message": (
                    "An error occurred while processing your request."
                )
            },
        )


# =========================================================
# AI CHAT ENDPOINT
# =========================================================

@router.post("/task_assistant")
async def ai_chat(
    request: AIChatRequest,
    current_user: User = Depends(get_current_user),
):
    """Stream the AI task assistant response using SSE."""

    # Create a new conversation ID for the first message.
    conversation_id = str(
        request.conversation_id or uuid4()
    )

    # Isolate threads by authenticated user.
    thread_id = (
        f"user:{current_user.id}:conversation:{conversation_id}"
    )

    return StreamingResponse(
        stream_agent_response(
            message=request.message,
            current_user=current_user,
            conversation_id=conversation_id,
            thread_id=thread_id,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )