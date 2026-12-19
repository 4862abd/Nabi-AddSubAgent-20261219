from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, StringConstraints, UUID4


QueryText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Subject = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Body = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
DecisionStatus = Literal["sending", "sent", "cancelled", "failed", "unknown"]


class SearchRequest(BaseModel):
    session_id: UUID4
    query: QueryText


class MailSummary(BaseModel):
    message_id: str
    subject: str
    sender: str
    received_at: str
    snippet: str


class SearchResponse(BaseModel):
    search_id: UUID
    items: list[MailSummary]


class ReadRequest(BaseModel):
    session_id: UUID4
    search_id: UUID
    message_id: str = Field(min_length=1, max_length=200)


class MailDetail(MailSummary):
    body: str
    attachment_names: list[str] = Field(default_factory=list)


class DraftRequest(BaseModel):
    session_id: UUID4
    to: EmailStr
    subject: Subject
    body: Body
    artifact_id: UUID4 | None = None
    draft_id: UUID4 | None = None
    version: int | None = Field(default=None, ge=1)


class Attachment(BaseModel):
    artifact_id: UUID4
    filename: str
    size_bytes: int
    sha256: str


class MailDraft(BaseModel):
    draft_id: UUID4
    version: int
    sender: EmailStr
    to: EmailStr
    subject: Subject
    body: Body
    attachment: Attachment | None = None


class DecisionRequest(BaseModel):
    expected_artifact_id: UUID4 | None = None
    session_id: UUID4
    draft_id: UUID4
    version: int = Field(ge=1)
    decision: Literal["send", "cancel"]


class DecisionResponse(BaseModel):
    status: DecisionStatus
    message: str
    message_id: str | None = None
