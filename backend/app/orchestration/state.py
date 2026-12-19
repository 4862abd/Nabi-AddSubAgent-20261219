from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from app.api.schemas.mail import DecisionResponse, MailDraft, SearchResponse
from app.api.schemas.workflow import WorkflowTask, TaskView


@dataclass
class SharedState:
    """Session state shared through the Router between business Agents."""

    mail_search: SearchResponse | None = None
    mail_search_account: str | None = None
    mail_draft: MailDraft | None = None
    mail_decision: DecisionResponse | None = None
    request_id: UUID | None = None
    user_request: str = ""
    plan_version: int = 0
    plan: list[WorkflowTask] | None = None
    task_results: dict[UUID, TaskView] | None = None
    policy_results: dict[UUID, Any] | None = None
    report_results: dict[UUID, Any] | None = None
    task_attempts: dict[str, int] | None = None
    replan_count: int = 0
    pending_index: int | None = None
    template_id: str | None = None
    pdf_names: dict[UUID, str] = field(default_factory=dict)
    pending_pdf: UUID | None = None
    last_pdf: UUID | None = None
    last_pdf_template: str | None = None
    draft_context: list[TaskView] | None = None
    busy: bool = False


_session_states: dict[UUID, SharedState] = {}


def get_shared_state(session_id: UUID) -> SharedState:
    state = _session_states.get(session_id)
    if state is None:
        state = SharedState(
            task_results={},
            policy_results={},
            report_results={},
            task_attempts={},
        )
        _session_states[session_id] = state
    return state
