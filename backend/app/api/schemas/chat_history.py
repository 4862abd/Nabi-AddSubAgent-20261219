from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ChatSessionSummary(BaseModel):
    session_id: UUID
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = Field(ge=1)


class ChatSessionListResponse(BaseModel):
    sessions: list[ChatSessionSummary]


class ChatHistoryMessage(BaseModel):
    message_id: UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime


class ChatHistoryResponse(BaseModel):
    session_id: UUID
    messages: list[ChatHistoryMessage]


class AppendChatMessageRequest(BaseModel):
    owner_id: UUID
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)
