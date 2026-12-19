from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated
from app.api.schemas.mail import DecisionResponse


class MailSelection(BaseModel):
    search_id: UUID
    message_id: str = Field(min_length=1, max_length=200)


class DraftRevision(BaseModel):
    draft_id: UUID
    version: int = Field(ge=1)
    to: str
    subject: str
    body: str
    keep_attachment: bool


class WorkflowRequest(BaseModel):
    mail_pdf_id: UUID | None = None
    revision: DraftRevision | None = None
    reply_to: UUID | None = None
    answers: dict[str, str] | None = None
    selection: MailSelection | None = None
    session_id: UUID
    report_action: Literal["select", "cancel"] | None = None
    leave_action: Literal["recommend", "accept", "another", "cancel"] | None = None
    template_id: str | None = Field(default=None, min_length=1, max_length=255)
    request_id: UUID = Field(default_factory=uuid4)
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class WorkflowTask(BaseModel):
    task_id: UUID = Field(default_factory=uuid4)
    kind: Literal["policy_search", "report_generate", "gmail_search", "gmail_read", "gmail_draft", "leave_recommend"]
    arguments: dict[str, Any] = Field(default_factory=dict)
    # Zero-based indexes into this plan. The Router must reference earlier tasks only.
    depends_on: list[int] = Field(default_factory=list)


class WorkflowPlan(BaseModel):
    resume: bool = False
    tasks: list[WorkflowTask] = Field(default_factory=list, max_length=8)
    clarification: str = Field(default="", max_length=500)


class TaskView(BaseModel):
    task_id: UUID
    kind: str
    status: Literal["completed", "needs_input", "waiting_approval", "failed", "blocked", "cancelled"]
    result: dict[str, Any] = Field(default_factory=dict)
    message: str = ""


class WorkflowResponse(BaseModel):
    session_id: UUID
    request_id: UUID
    status: Literal["completed", "partial", "needs_input", "waiting_approval", "failed"]
    plan: list[WorkflowTask]
    tasks: list[TaskView]
    summary: str
    issues: list[str] = Field(default_factory=list)


class WorkflowApprovalResponse(BaseModel):
    decision: DecisionResponse
    summary: str
    status: Literal["completed", "partial", "cancelled", "unknown"]
    issues: list[str] = Field(default_factory=list)
