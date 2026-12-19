from datetime import datetime, timezone
import asyncio
import logging

from fastapi import APIRouter

from app.api.routes.requests import submit_workflow_request
from app.api.schemas.chat import ChatMessageRequest, ChatMessageResponse
from app.services.chat_history import ChatHistoryUnavailable, save_chat_message


router = APIRouter(prefix="/api/chat", tags=["chat"])
logger = logging.getLogger(__name__)


@router.post("/messages", response_model=ChatMessageResponse)
async def send_chat_message(payload: ChatMessageRequest) -> ChatMessageResponse:
    history_saved: bool | None = None
    if payload.history_owner_id is not None:
        history_saved = True
        try:
            await asyncio.to_thread(
                save_chat_message,
                payload.history_owner_id,
                payload.session_id,
                "user",
                payload.text,
            )
        except ChatHistoryUnavailable as error:
            history_saved = False
            logger.warning("Chat transcript was not stored: %s", error)
    workflow = await submit_workflow_request(payload)
    citations = [
        citation
        for task in workflow.tasks if task.kind == "policy_search"
        for citation in task.result.get("citations", [])
    ]
    response = ChatMessageResponse(
        **workflow.model_dump(),
        content=workflow.summary,
        created_at=datetime.now(timezone.utc),
        citations=citations,
    )
    if payload.history_owner_id is not None and history_saved:
        try:
            await asyncio.to_thread(
                save_chat_message,
                payload.history_owner_id,
                payload.session_id,
                "assistant",
                response.content,
            )
        except ChatHistoryUnavailable:
            history_saved = False
    response.history_saved = history_saved
    return response
