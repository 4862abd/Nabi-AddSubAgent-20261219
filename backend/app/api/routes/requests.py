from fastapi import APIRouter, HTTPException

from app.agents.gmail import MailRequestError, decide_mail
from app.api.schemas.mail import DecisionRequest
from app.api.schemas.workflow import TaskView, WorkflowApprovalResponse, WorkflowRequest, WorkflowResponse
from app.agents.integration import integrate_results
from app.orchestration.state import get_shared_state
from app.orchestration.graph import run_workflow


router = APIRouter(prefix="/api/workflow", tags=["workflow"])


@router.post("/requests", response_model=WorkflowResponse)
async def submit_workflow_request(request: WorkflowRequest) -> WorkflowResponse:
    session = get_shared_state(request.session_id)
    if session.busy:
        raise HTTPException(409, "처리 중인 업무가 끝난 후 다시 요청해 주세요.")
    session.busy = True
    try:
        return await run_workflow(request)
    except Exception as error:
        raise HTTPException(status_code=503, detail="Router workflow를 처리하지 못했습니다. OpenAI 설정과 백엔드 로그를 확인하세요.") from error
    finally:
        session.busy = False


@router.post("/approvals", response_model=WorkflowApprovalResponse)
async def approve_workflow_mail(request: DecisionRequest) -> WorkflowApprovalResponse:
    state = get_shared_state(request.session_id)
    if state.busy:
        raise HTTPException(409, "진행 중인 업무가 끝난 후 초안을 확인해 주세요.")
    try:
        result = await decide_mail(request)
    except MailRequestError as error:
        raise HTTPException(error.status_code, str(error)) from error
    tasks = list(state.draft_context or [])
    tasks.append(TaskView(
        task_id=request.draft_id,
        kind="gmail_send",
        status="completed" if result.status == "sent" else "cancelled" if result.status == "cancelled" else "failed",
        result=result.model_dump(mode="json"),
        message=result.message,
    ))
    integrated = integrate_results(state.user_request, tasks)
    status = "completed" if result.status == "sent" and not integrated["issues"] else (
        "cancelled" if result.status == "cancelled" else "unknown" if result.status == "unknown" else "partial"
    )
    return WorkflowApprovalResponse(
        decision=result,
        summary=str(integrated["summary"]),
        status=status,
        issues=integrated["issues"],
    )
