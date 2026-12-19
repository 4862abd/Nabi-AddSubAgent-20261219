from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import ConfigDict, Field

from app.api.schemas.workflow import WorkflowRequest, WorkflowResponse


class ChatMessageRequest(WorkflowRequest):
    model_config = ConfigDict(str_strip_whitespace=True)
    session_id: UUID = Field(default_factory=uuid4)
    history_owner_id: UUID | None = None
    text: str = Field(alias="message", min_length=1, max_length=4000)


class ChatMessageResponse(WorkflowResponse):
    message_id: UUID = Field(default_factory=uuid4)
    role: Literal["assistant"] = "assistant"
    content: str
    created_at: datetime
    stage: Literal["workflow"] = "workflow"
    citations: list[dict[str, str]] = Field(default_factory=list)
    history_saved: bool | None = None
