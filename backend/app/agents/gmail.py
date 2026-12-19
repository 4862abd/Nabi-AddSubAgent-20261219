from base64 import b64encode
from hashlib import sha256
from uuid import UUID, uuid4

from pydantic import TypeAdapter, ValidationError

from app.api.schemas.mail import (
    Attachment, DecisionRequest, DecisionResponse, DraftRequest, MailDetail,
    MailDraft, MailSummary, ReadRequest, SearchRequest, SearchResponse,
)
from app.integrations.gmail_mcp import GmailMcpError, call_gmail_tool
from app.integrations.oauth import registered_account
from app.orchestration.state import SharedState, get_shared_state
from app.services.reports import report_file


MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
_mail_summaries = TypeAdapter(list[MailSummary])


class MailRequestError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


def _require_oauth() -> str:
    try:
        return registered_account()
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise MailRequestError(503, "Google OAuth 연결을 먼저 완료해 주세요.") from error


async def search_mail(request: SearchRequest) -> SearchResponse:
    account = _require_oauth()
    state = get_shared_state(request.session_id)
    pending = SearchResponse(search_id=uuid4(), items=[])
    state.mail_search = pending
    state.mail_search_account = account
    try:
        result = await call_gmail_tool("search_mail", {"query": request.query, "expected_account": account})
        items = _mail_summaries.validate_python(result["items"])
    except (GmailMcpError, KeyError, ValidationError) as error:
        raise MailRequestError(502, "Gmail 검색에 실패했습니다. Google OAuth 승인과 Gmail API 설정을 확인해 주세요.") from error
    if state.mail_search is not pending:
        raise MailRequestError(409, "더 최근의 검색이 시작되었습니다.")
    state.mail_search = SearchResponse(search_id=pending.search_id, items=items)
    return state.mail_search


async def read_mail(request: ReadRequest) -> MailDetail:
    account = _require_oauth()
    state = get_shared_state(request.session_id)
    search = state.mail_search if state else None
    if state is None or state.mail_search_account != account or search is None or search.search_id != request.search_id or not any(
        item.message_id == request.message_id for item in search.items
    ):
        raise MailRequestError(404, "현재 검색 결과에서 선택한 메일을 찾을 수 없습니다.")
    try:
        result = await call_gmail_tool("read_mail", {"message_id": request.message_id, "expected_account": account})
        detail = MailDetail.model_validate(result)
        if detail.message_id != request.message_id:
            raise ValueError("Unexpected message ID")
    except (GmailMcpError, ValueError) as error:
        raise MailRequestError(502, "Gmail 본문 조회에 실패했습니다. Google OAuth 승인과 Gmail API 설정을 확인해 주세요.") from error
    if state.mail_search is not search:
        raise MailRequestError(409, "검색 결과가 바뀌었습니다. 현재 목록에서 다시 선택해 주세요.")
    return detail


def _read_pdf(session_id: UUID, artifact_id: UUID) -> bytes:
    path = report_file(str(session_id), str(artifact_id))
    if path is None:
        raise MailRequestError(404, "현재 세션에서 첨부할 보고서 PDF를 찾을 수 없습니다.")
    try:
        with path.open("rb") as source:
            data = source.read(MAX_ATTACHMENT_BYTES + 1)
    except OSError as error:
        raise MailRequestError(409, "첨부 PDF를 읽지 못했습니다. 보고서를 다시 만들어 주세요.") from error
    if len(data) > MAX_ATTACHMENT_BYTES or not data.startswith(b"%PDF-"):
        raise MailRequestError(422, "첨부는 10MB 이하의 보고서 PDF여야 합니다.")
    return data


def prepare_mail(request: DraftRequest) -> MailDraft:
    sender = _require_oauth()
    if "\n" in request.subject or "\r" in request.subject:
        raise MailRequestError(422, "메일 제목은 한 줄로 입력해 주세요.")
    state = get_shared_state(request.session_id)
    current, outcome = state.mail_draft, state.mail_decision
    if outcome and outcome.status == "sending":
        raise MailRequestError(409, "메일 발송 처리가 끝난 뒤 다시 시도해 주세요.")
    if request.draft_id is not None or request.version is not None:
        if not current or outcome or request.draft_id != current.draft_id or request.version != current.version:
            raise MailRequestError(409, "초안이 변경되었습니다. 현재 초안을 다시 확인해 주세요.")
        draft_id, version = current.draft_id, current.version + 1
    else:
        if current and not outcome:
            raise MailRequestError(409, "현재 초안을 수정하거나 취소한 뒤 새 초안을 만들어 주세요.")
        draft_id, version = uuid4(), 1

    attachment = None
    if request.artifact_id is not None:
        data = _read_pdf(request.session_id, request.artifact_id)
        attachment = Attachment(
            artifact_id=request.artifact_id, filename=state.pdf_names.get(request.artifact_id, "report.pdf"),
            size_bytes=len(data), sha256=sha256(data).hexdigest(),
        )
    draft = MailDraft(
        draft_id=draft_id, version=version, sender=sender, to=request.to,
        subject=request.subject, body=request.body, attachment=attachment,
    )
    state.mail_draft, state.mail_decision = draft, None
    return draft


async def decide_mail(request: DecisionRequest) -> DecisionResponse:
    state = get_shared_state(request.session_id)
    draft = state.mail_draft if state else None
    if state is None or draft is None or draft.draft_id != request.draft_id or draft.version != request.version:
        raise MailRequestError(409, "현재 초안 버전이 아닙니다. 초안을 다시 확인해 주세요.")
    if state.mail_decision is not None:
        return state.mail_decision
    if request.decision == "cancel":
        state.mail_decision = DecisionResponse(status="cancelled", message="메일 발송을 취소했습니다.")
        return state.mail_decision

    approved_pdf = draft.attachment.artifact_id if draft.attachment else None
    if "expected_artifact_id" in request.model_fields_set and request.expected_artifact_id != approved_pdf:
        raise MailRequestError(409, "화면에서 확인한 PDF와 초안의 첨부가 다릅니다. 초안을 다시 확인해 주세요.")
    if _require_oauth().casefold() != draft.sender.casefold():
        raise MailRequestError(409, "OAuth 계정이 바뀌었습니다. 초안을 수정하고 발신자를 다시 확인해 주세요.")
    arguments: dict[str, object] = {
        "to": draft.to, "subject": draft.subject, "body": draft.body, "expected_account": draft.sender,
    }
    if draft.attachment:
        try:
            data = _read_pdf(request.session_id, draft.attachment.artifact_id)
        except MailRequestError as error:
            raise MailRequestError(409, "승인할 첨부 PDF를 확인할 수 없습니다. 초안을 수정해 주세요.") from error
        if sha256(data).hexdigest() != draft.attachment.sha256:
            raise MailRequestError(409, "첨부 PDF가 변경되었습니다. 초안을 다시 확인해 주세요.")
        arguments["attachment"] = {
            **draft.attachment.model_dump(exclude={"artifact_id"}),
            "data_base64": b64encode(data).decode("ascii"),
        }

    outcome = DecisionResponse(status="unknown", message="발송 결과를 확인할 수 없습니다. Gmail 보낸편지함을 먼저 확인해 주세요.")
    state.mail_decision = DecisionResponse(status="sending", message="Gmail 발송을 처리하고 있습니다.")
    try:
        result = await call_gmail_tool("send_mail", arguments)
        message_id = result.get("message_id")
        if result.get("status") == "sent" and isinstance(message_id, str) and message_id.strip():
            message = "보고서 PDF를 첨부해 Gmail로 발송했습니다." if draft.attachment else "첨부 없이 Gmail로 발송했습니다."
            outcome = DecisionResponse(status="sent", message=message, message_id=message_id)
        elif result.get("status") in {"rejected", "unavailable"}:
            outcome = DecisionResponse(status="failed", message="Gmail이 발송을 완료하지 못했습니다. OAuth 권한과 수신 주소를 확인해 주세요.")
    except GmailMcpError as error:
        if not error.dispatched:
            outcome = DecisionResponse(status="failed", message="Gmail MCP 서버를 시작하지 못했습니다. 백엔드 의존성과 OAuth 설정을 확인해 주세요.")
    finally:
        state.mail_decision = outcome
    return outcome
