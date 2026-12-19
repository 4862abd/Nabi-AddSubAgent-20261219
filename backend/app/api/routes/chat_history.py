import asyncio
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from app.api.schemas.chat_history import (
    AppendChatMessageRequest,
    ChatHistoryResponse,
    ChatSessionListResponse,
)
from app.services.chat_history import (
    ChatHistoryUnavailable,
    get_chat_messages,
    list_chat_sessions,
    save_chat_message,
)


router = APIRouter(prefix="/api/chat", tags=["chat-history"])


@router.get("/sessions", response_model=ChatSessionListResponse)
async def get_chat_sessions(owner_id: UUID = Query()) -> ChatSessionListResponse:
    try:
        sessions = await asyncio.to_thread(list_chat_sessions, owner_id)
    except ChatHistoryUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return ChatSessionListResponse(sessions=sessions)


@router.get("/sessions/{session_id}/messages", response_model=ChatHistoryResponse)
async def get_chat_session_messages(
    session_id: UUID,
    owner_id: UUID = Query(),
) -> ChatHistoryResponse:
    try:
        messages = await asyncio.to_thread(get_chat_messages, owner_id, session_id)
    except ChatHistoryUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    if not messages:
        raise HTTPException(status_code=404, detail="이 브라우저 세션에서 대화를 찾을 수 없습니다.")
    return ChatHistoryResponse(session_id=session_id, messages=messages)


@router.post("/sessions/{session_id}/messages", status_code=204)
async def append_chat_session_message(
    session_id: UUID,
    payload: AppendChatMessageRequest,
) -> None:
    try:
        await asyncio.to_thread(
            save_chat_message,
            payload.owner_id,
            session_id,
            payload.role,
            payload.content,
        )
    except ChatHistoryUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
