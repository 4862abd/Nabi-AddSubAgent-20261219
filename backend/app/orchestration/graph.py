from datetime import date
from typing import Any, TypedDict
from uuid import UUID, uuid4
import asyncio
import json
import logging
import re

from langgraph.graph import END, START, StateGraph
from openai import OpenAI
from pydantic import ValidationError

from app.agents.gmail import MailRequestError, prepare_mail, read_mail, search_mail
from app.agents.integration import integrate_results
from app.agents.leave import leave_window, preferred_duration, recommend_leave
from app.agents.policy import run_policy_task
from app.api.schemas.mail import DraftRequest, ReadRequest, SearchRequest
from app.api.schemas.workflow import TaskView, WorkflowPlan, WorkflowRequest, WorkflowResponse, WorkflowTask
from app.core.config import get_settings
from app.integrations.google_calendar import CalendarUnavailable
from app.orchestration.state import SharedState, get_shared_state
from app.services.reports import generate_report

logger = logging.getLogger(__name__)


MAX_REPLANS = 3
ANNUAL_LEAVE_TEMPLATE = "HG-HR-01_연차휴가신청서.html"


class GraphState(TypedDict, total=False):
    request: WorkflowRequest
    session: SharedState
    plan: list[WorkflowTask]
    cursor: int
    clarification: str
    tasks: list[TaskView]
    issues: list[str]
    status: str
    summary: str
    planning_error: str


def _make_plan(request: WorkflowRequest, pending: str | None, retry_kind: str | None = None) -> WorkflowPlan:
    settings = get_settings()
    if not settings.openai_api_key or not settings.openai_model:
        raise RuntimeError("OPENAI_API_KEY와 OPEN_CHAT_MODEL 설정을 확인해 주세요.")
    prompt = """You route Korean workplace chat. Return a JSON object with a tasks array.
Each task has kind, arguments, depends_on (zero-based indexes of earlier tasks only).
Return all requested steps in execution order, including later steps needing more input.
Allowed kinds and arguments:
leave_recommend: no arguments. For a request to suggest when to take annual leave,
return ONLY this task. The server handles confirmation and the application separately.
policy_search: query (only the policy question, omit personal details).
report_generate: values (object of exact field names and string values given by user,
use {} when missing). Set policy_field only if explicitly requested to put the retrieved
policy excerpt in a specific report field. Never invent a policy, report value or a template.
gmail_search: query (Gmail search expression, use in:inbox for inbox).
gmail_read: position (one-based, only when user selected an item by number).
gmail_draft: to, subject, body, attach_report (boolean). Set true for requests to send
the generated report (including "작성한 보고서 보내줘", "그걸 메일로 보내줘" when a report
was just created), even if the word attachment is omitted. Never invent an artifact ID.
Never invent recipients or content. A send request ends in a single draft last. Never send.
Order a combined request as search, report, draft with dependencies. Use blank strings
for missing information. Use only explicit user facts. Never produce ids or actions outside this list.
If replying to the pending task, return resume=true and only that task with additional arguments;
for a different request use resume=false and a new plan. For a greeting, ambiguous or
unsupported request return tasks=[] and a short Korean clarification about supported work.
Do not answer business questions yourself."""
    payload = {"user_request": request.text, "pending_task": pending,
               "has_generated_pdf": get_shared_state(request.session_id).last_pdf is not None}
    if retry_kind:
        prompt += " Only replan this failed read task, preserving user intent: " + retry_kind
    client = OpenAI(api_key=settings.openai_api_key.get_secret_value(), timeout=30, max_retries=0)
    response = client.chat.completions.create(
        model=settings.openai_model,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
    )
    content = response.choices[0].message.content
    if not content:
        raise ValueError("Router 모델에서 계획을 받지 못했습니다.")
    return WorkflowPlan.model_validate_json(content)


def _view(task: WorkflowTask, status: str, message: str, result=None) -> TaskView:
    return TaskView(task_id=task.task_id, kind=task.kind, status=status, message=message, result=result or {})


def _report(task: WorkflowTask, session_id: str, session: SharedState) -> TaskView:
    supplied = task.arguments.get("values")
    values = dict(supplied) if isinstance(supplied, dict) else {}
    target = task.arguments.get("policy_field")
    if isinstance(target, str) and not values.get(target):
        evidence = next((r.result["citations"][0] for r in reversed(list(session.task_results.values()))
                         if r.kind == "policy_search" and r.result.get("citations")), None)
        if evidence:
            values[target] = f"{evidence['source_name']} · {evidence['heading']}\n{evidence['excerpt']}"
    result = generate_report(session_id, values, session.template_id)
    if result["status"] == "ready":
        session.last_pdf = UUID(result["artifact_id"])
        session.last_pdf_template = session.template_id
        session.pdf_names[session.last_pdf] = str(result["filename"])
        return _view(task, "completed", str(result["message"]), result)
    result["template_id"] = session.template_id
    if (session.template_id == ANNUAL_LEAVE_TEMPLATE and result.get("next_field") == "성명"
            and values.get("시작일") and values.get("종료일") and values.get("사용일수")
            and values.get("사용단위") == "연차(1일)"):
        period = values["시작일"]
        if values["종료일"] != period:
            period += f" ~ {values['종료일']}"
        result["message"] = f"{period} · 연차 {values['사용일수']}일을 신청서에 입력했습니다.\n{result['message']}"
    return _view(task, "needs_input", str(result["message"]), result)


def _draft_pdf(task: WorkflowTask, request: WorkflowRequest, session: SharedState) -> UUID | None:
    # Only the UI can select a specific artifact. Never use an ID supplied by the planner.
    if request.mail_pdf_id is not None:
        return request.mail_pdf_id
    if request.revision:
        current = session.mail_draft
        if request.revision.keep_attachment and current and current.attachment:
            return current.attachment.artifact_id
        return None
    if request.answers is not None and "mail_pdf_id" in request.model_fields_set and task.task_id == request.reply_to:
        return None
    if session.pending_pdf is not None:
        return session.pending_pdf

    text = session.user_request
    omit = re.search(
        r"(?:첨부|파일|PDF|보고서)\s*(?:는|를|을)?\s*(?:없이|빼고|제외|하지\s*마|하지\s*말)"
        r"|본문만|메시지만|without\s+(?:an?\s+)?attachment", text, re.I,
    )
    if omit:
        return None
    # A report produced by this plan takes precedence over all older PDFs.
    for step in reversed(list((session.task_results or {}).values())):
        if step.kind == "report_generate" and step.status == "completed":
            return UUID(str(step.result["artifact_id"]))

    explicit = re.search(
        r"(?:보고서|신청서|정산서|PDF|작성한\s*문서|이\s*파일|이걸|그걸).{0,35}(?:첨부|보내|발송|전송)"
        r"|(?:첨부|보내|발송|전송).{0,20}(?:보고서|신청서|정산서|PDF)", text, re.I,
    )
    if str(task.arguments.get("attach_report")).lower() == "true" or explicit:
        if session.last_pdf and (not session.template_id or session.last_pdf_template == session.template_id):
            return session.last_pdf
        raise MailRequestError(409, "첨부할 보고서를 확인할 수 없습니다. 작성한 PDF에서 ‘이 PDF로 메일 작성’을 선택해 주세요.")
    return None


def _draft(task: WorkflowTask, request: WorkflowRequest, session: SharedState) -> TaskView:
    args = task.arguments
    fields = {key: args[key].strip() if isinstance(args.get(key), str) else ""
              for key in ("to", "subject", "body")}
    revision = request.revision
    pdf = _draft_pdf(task, request, session)
    try:
        data = DraftRequest(session_id=request.session_id, **fields, artifact_id=pdf,
                            draft_id=revision.draft_id if revision else None,
                            version=revision.version if revision else None)
    except ValidationError:
        if revision:
            return _view(task, "needs_input", "기존 초안의 수정 버튼으로 수신자, 제목과 본문을 다시 확인해 주세요.")
        session.pending_pdf = pdf
        return _view(task, "needs_input", "수신자 이메일, 제목, 본문을 확인해 주세요.",
                     {**fields, "artifact_id": str(pdf) if pdf else None})
    draft = prepare_mail(data)
    session.pending_pdf = None
    if not revision:
        session.draft_context = list(session.task_results.values())
    notice = "PDF가 첨부되었습니다. 초안과 파일을 확인해 주세요." if draft.attachment else "첨부 파일이 없는 메일입니다. 초안을 확인해 주세요."
    return _view(task, "waiting_approval", notice,
                 draft.model_dump(mode="json"))


def _leave_view(task: WorkflowTask) -> TaskView:
    args = task.arguments
    if choice := args.get("choice"):
        return _view(task, "needs_input",
                     f"{choice['label']}\n연차 마지막 날은 {choice['end_date']}입니다. 신청서를 작성할까요?", choice)

    selected = args.get("start")
    suggestions, tips = recommend_leave(args.get("excluded", ()), selected=selected)
    first, last = leave_window()
    bounds = {"min_date": first.isoformat(), "max_date": last.isoformat()}
    if not suggestions:
        if selected:
            return _view(task, "needs_input", f"{selected}에는 휴일이나 기존 휴가, 개인 일정이 있어요. 다른 날짜를 골라 주세요.",
                         {"date": selected, "durations": [], **bounds})
        message = "앞으로 90일 동안 더 추천할 수 있는 연차 날짜가 없습니다."
        if tips:
            message += "\n오전·오후가 표시되지 않은 일정에 대한 제안입니다.\n" + "\n".join(tips)
        return _view(task, "completed", message)

    options = [item.option() for item in suggestions]
    if selected:
        best = preferred_duration(suggestions)
        message = (f"{selected} 시작 · 추천 연차 {best.leave_days}일\n"
                   f"{best.rest_start}부터 {best.rest_end}까지 총 {best.length:g}일 쉴 수 있어요.\n"
                   + (f"{best.existing_leave}\n" if best.existing_leave else "")
                   + "새로 사용할 연차 일수를 골라 주세요.")
        return _view(task, "needs_input", message,
                     {"date": selected, "recommended_days": best.leave_days, "durations": options})

    return _view(task, "needs_input", "휴가 시작일을 골라 주세요. 총 휴식에는 주말·공휴일과 이어지는 기존 휴가가 포함돼요.",
                 {"options": options, "leave_tips": tips, **bounds})


async def _run_task(task: WorkflowTask, request: WorkflowRequest, session: SharedState) -> TaskView:
    args = task.arguments
    try:
        if task.kind == "leave_recommend":
            return await asyncio.to_thread(_leave_view, task)
        if task.kind == "policy_search":
            query = str(args.get("query") or session.user_request)
            result = await asyncio.to_thread(run_policy_task, str(request.session_id), query)
            if not result["citations"]:
                return _view(task, "needs_input", "관련 근거를 찾지 못했습니다. 규정 PDF를 올리거나 질문을 구체화해 주세요.")
            return _view(task, "completed", result["message"], result)
        if task.kind == "report_generate":
            return await asyncio.to_thread(_report, task, str(request.session_id), session)
        if task.kind == "gmail_search":
            result = await search_mail(SearchRequest(session_id=request.session_id, query=args.get("query") or "in:inbox"))
            return _view(task, "completed", f"메일 {len(result.items)}건을 찾았습니다.", result.model_dump(mode="json"))
        if task.kind == "gmail_read":
            search = session.mail_search
            position = args.get("position")
            if request.selection:
                search_id, message_id = request.selection.search_id, request.selection.message_id
            elif search and type(position) is int and 1 <= position <= len(search.items):
                search_id, message_id = search.search_id, search.items[position - 1].message_id
            else:
                return _view(task, "needs_input", "메일을 검색한 뒤 목록에서 읽을 메일을 선택해 주세요.")
            result = await read_mail(ReadRequest(session_id=request.session_id, search_id=search_id, message_id=message_id))
            return _view(task, "completed", "선택한 메일입니다.", result.model_dump(mode="json"))
        if task.kind == "gmail_draft":
            return _draft(task, request, session)
        return _view(task, "failed", "지원하지 않는 작업입니다.")
    except CalendarUnavailable as error:
        return _view(task, "failed", str(error))
    except MailRequestError as error:
        return _view(task, "needs_input", str(error))
    except ValidationError:
        return _view(task, "needs_input", "입력한 항목의 형식과 길이를 확인해 주세요.")
    except Exception:
        logger.exception("Workflow task failed: %s", task.kind)
        return _view(task, "failed", "작업을 완료하지 못했습니다. 백엔드 설정과 로그를 확인해 주세요.")


def _resume(session: SharedState, request: WorkflowRequest, args: dict) -> GraphState:
    cursor = session.pending_index
    plan = list(session.plan)
    task = plan[cursor]
    merged = dict(task.arguments)
    if task.kind == "report_generate":
        previous = merged.get("values")
        values = dict(previous) if isinstance(previous, dict) else {}
        if request.template_id and session.template_id and request.template_id != session.template_id:
            values.clear()
            merged.pop("policy_field", None)
        additions = args.get("values")
        if isinstance(additions, dict):
            values.update(additions)
        merged["values"] = values
    elif task.kind == "gmail_draft":
        for key in ("to", "subject", "body"):
            if args.get(key):
                merged[key] = args[key]
        if args.get("attach_report") is True:
            merged["attach_report"] = True
    else:
        merged.update({k: v for k, v in args.items() if v not in (None, "")})
    plan[cursor] = task.model_copy(update={"arguments": merged})
    if task.kind == "report_generate" or not session.template_id:
        session.template_id = request.template_id or session.template_id
    session.plan = plan
    session.request_id = request.request_id
    session.pending_index = None
    session.task_results.pop(task.task_id, None)
    return {"plan": plan, "cursor": cursor, "tasks": list(session.task_results.values()), "planning_error": ""}


def _leave_reply(text: str) -> str | None:
    answer = re.sub(r"\s+", "", text).rstrip(".!?~")
    if answer in {"네", "예", "응", "좋아요", "좋아", "쓸게요", "그날쓸게요", "신청할게요", "사용할게요",
                  "네쓸게요", "네그날쓸게요", "그날로해줘", "그날로해주세요", "휴가쓸게요", "연차쓸게요"}:
        return "accept"
    if answer in {"다른날짜", "다른날", "다른날짜추천", "다른날짜추천해줘", "다시추천해줘"}:
        return "another"
    if answer in {"아니", "아니요", "취소", "취소해줘", "안쓸게요"}:
        return "cancel"
    return None


async def _plan_node(state: GraphState) -> GraphState:
    request, session = state["request"], state["session"]
    if state.get("tasks"):
        # Replan only failed read operations and steps blocked by them.
        plan = session.plan
        cursor = next(i for i, task in enumerate(plan) if session.task_results[task.task_id].status == "failed")
        failed = plan[cursor]
        try:
            original = request.model_copy(update={"text": session.user_request})
            revised = await asyncio.to_thread(_make_plan, original, None, failed.kind)
        except Exception:
            revised = WorkflowPlan()
        if len(revised.tasks) != 1 or revised.tasks[0].kind != failed.kind:
            session.replan_count = MAX_REPLANS
            return {"plan": [], "cursor": 0}
        if failed.kind != "gmail_read":
            failed.arguments = revised.tasks[0].arguments
        for task in plan[cursor:]:
            session.task_results.pop(task.task_id, None)
        session.plan_version += 1
        return {"plan": plan, "cursor": cursor, "tasks": list(session.task_results.values())}

    pending = session.plan[session.pending_index] if session.plan and session.pending_index is not None else None
    template_id = request.template_id
    try:
        if request.reply_to is not None and (not pending or request.reply_to != pending.task_id):
            return {"clarification": "이전 요청이 변경되었습니다. 현재 대화의 안내를 확인해 주세요."}
        if request.leave_action in {"accept", "another", "cancel"} and (
            not pending or pending.kind != "leave_recommend" or request.reply_to != pending.task_id
        ):
            return {"clarification": "현재 추천을 확인할 수 없습니다. 휴가 추천을 다시 요청해 주세요."}
        if pending and pending.kind == "leave_recommend" and not (
            request.report_action or request.selection or request.revision or request.mail_pdf_id
        ):
            previous = session.task_results[pending.task_id]
            decision = request.leave_action or _leave_reply(request.text)
            excluded = pending.arguments.get("excluded", [])
            options = previous.result.get("options")
            if decision == "cancel":
                session.pending_index = None
                session.plan = []
                session.task_results.clear()
                return {"tasks": [_view(pending, "completed", "휴가 추천을 취소했습니다.")]}
            answer = request.text.replace(" ", "").rstrip(".!")
            data = previous.result
            if "min_date" in data and re.fullmatch(r"\d{4}-\d{2}-\d{2}", answer) and not request.leave_action:
                try:
                    chosen = date.fromisoformat(answer)
                except ValueError:
                    return {"tasks": [_view(pending, "needs_input", "올바른 날짜를 선택해 주세요.", data)]}
                first, last = leave_window()
                if not first <= chosen <= last:
                    return {"tasks": [_view(pending, "needs_input", f"{first}부터 {last}까지 선택할 수 있어요.", data)]}
                # A date skipped in automatic suggestions can still be explicitly selected.
                remaining = [day for day in excluded if day != answer]
                plan = WorkflowPlan(tasks=[WorkflowTask(kind="leave_recommend",
                    arguments={"excluded": remaining, "start": answer})])
            elif options:
                choice = next((item for i, item in enumerate(options, 1)
                               if answer in {str(i), f"{i}번", f"{item['days']}일"}), None)
                if not choice or request.leave_action:
                    return {"tasks": [_view(pending, "needs_input",
                        "시작일 버튼을 누르거나 날짜를 YYYY-MM-DD 형식으로 입력해 주세요.", data)]}
                plan = WorkflowPlan(tasks=[WorkflowTask(kind="leave_recommend",
                    arguments={"excluded": excluded, "start": choice["date"]})])
            elif decision in {"another", "recommend"}:
                plan = WorkflowPlan(tasks=[WorkflowTask(kind="leave_recommend",
                    arguments={"excluded": [*excluded, data["date"]]})])
            elif "durations" in data:
                choice = next((item for item in data["durations"] if answer in {
                    str(item["leave_days"]), f"{item['leave_days']}일", f"연차{item['leave_days']}일",
                }), None)
                if not choice or request.leave_action:
                    return {"tasks": [_view(pending, "needs_input",
                        "선택 가능한 연차 일수를 확인해 주세요.\n" + previous.message, data)]}
                plan = WorkflowPlan(tasks=[WorkflowTask(kind="leave_recommend",
                    arguments={"excluded": excluded, "choice": choice})])
            elif decision == "accept":
                try:
                    current, _ = await asyncio.to_thread(recommend_leave, excluded, selected=data["date"])
                except CalendarUnavailable as error:
                    return {"tasks": [_view(pending, "needs_input", str(error), data)]}
                confirmed = next((item for item in current if item.option() == data), None)
                if not confirmed:
                    return {"tasks": [_view(pending, "needs_input",
                        "추천일이 지났거나 일정이 변경되었습니다. 다른 날짜를 선택하거나 취소해 주세요.", data)]}
                template_id = ANNUAL_LEAVE_TEMPLATE
                values = {"시작일": confirmed.day.isoformat(), "종료일": confirmed.end_day.isoformat(),
                          "사용단위": "연차(1일)", "사용일수": str(confirmed.leave_days)}
                plan = WorkflowPlan(tasks=[WorkflowTask(kind="report_generate", arguments={"values": values})])
            else:
                return {"tasks": [_view(pending, "needs_input",
                    f"{data['label']}\n신청서를 작성할까요? 네, 다른 날짜, 취소 중 하나로 답해 주세요.", data)]}
        elif request.leave_action == "recommend" and pending:
            return {"clarification": "진행 중인 입력을 마치거나 취소한 뒤 휴가 추천을 요청해 주세요."}
        elif request.leave_action == "recommend" or (
            not pending and re.fullmatch(r"(?:연차|휴가)\s*(?:날짜\s*)?추천(?:해\s*(?:줘|주세요))?[.!?]?", request.text)
        ):
            plan = WorkflowPlan(tasks=[WorkflowTask(kind="leave_recommend")])
        elif request.report_action:
            if request.report_action == "cancel":
                if not pending or pending.kind != "report_generate" or request.reply_to != pending.task_id:
                    return {"clarification": "현재 작성 중인 보고서가 없습니다."}
                session.pending_index = None
                session.template_id = None
                pending.arguments.clear()
                return {"clarification": "보고서 작성을 취소했습니다. 다른 업무를 요청해 주세요."}
            if pending and pending.kind == "report_generate":
                return _resume(session, request, {})
            plan = WorkflowPlan(tasks=[WorkflowTask(kind="report_generate")])
        elif request.revision:
            plan = WorkflowPlan(tasks=[WorkflowTask(kind="gmail_draft", arguments=request.revision.model_dump(mode="json"))])
        elif request.mail_pdf_id is not None and request.answers is None:
            if pending and pending.kind == "gmail_draft":
                return _resume(session, request, {})
            plan = WorkflowPlan(tasks=[WorkflowTask(kind="gmail_draft")])
        elif request.selection:
            if pending and pending.kind == "gmail_read":
                return _resume(session, request, {})
            plan = WorkflowPlan(tasks=[WorkflowTask(kind="gmail_read")])
        elif pending and pending.kind == "report_generate" and request.answers is None:
            # A plain chat reply belongs to the current field, never to the planner.
            question = session.task_results[pending.task_id].result
            field = question.get("next_field")
            if request.template_id and request.template_id != session.template_id:
                return _resume(session, request, {})
            if field:
                return _resume(session, request, {"values": {field: request.text}})
            return _resume(session, request, {})
        elif request.answers is not None:
            if not pending or request.reply_to != pending.task_id:
                return {"clarification": "보완할 요청을 찾지 못했습니다. 업무를 다시 요청해 주세요."}
            answers = request.answers
            if pending.kind == "gmail_draft":
                answers = {key: answers[key] for key in ("to", "subject", "body") if key in answers}
            elif pending.kind == "report_generate":
                current = session.task_results[pending.task_id].result.get("next_field")
                if current and current not in answers:
                    return _resume(session, request, {})
                answers = {"values": answers}
            else:
                answers = {}
            return _resume(session, request, answers)
        else:
            plan = await asyncio.to_thread(_make_plan, request, pending.kind if pending else None)
            if any(step.kind == "leave_recommend" for step in plan.tasks):
                # Only the router can decide which dates were already declined.
                plan = WorkflowPlan(tasks=[WorkflowTask(kind="leave_recommend")])
            if plan.resume and pending and plan.tasks and plan.tasks[0].kind == pending.kind:
                return _resume(session, request, plan.tasks[0].arguments)
        if not plan.tasks:
            return {"clarification": plan.clarification or "규정 검색, 휴가 추천, 보고서 작성 또는 Gmail 업무를 알려 주세요."}
        for index, task in enumerate(plan.tasks):
            task.task_id = uuid4()
            if any(dep < 0 or dep >= index for dep in task.depends_on):
                raise ValueError("invalid dependency")
            if task.kind == "gmail_draft" and index != len(plan.tasks) - 1:
                return {"clarification": "메일 초안은 마지막에 한 건씩 요청해 주세요."}
        session.plan_version += 1
        session.plan = plan.tasks
        session.request_id = request.request_id
        session.user_request = request.text
        session.template_id = template_id
        session.task_results = {}
        session.policy_results = {}
        session.report_results = {}
        session.pending_index = None
        session.replan_count = 0
        session.pending_pdf = None
        return {"plan": plan.tasks, "cursor": 0, "planning_error": ""}
    except Exception:
        logger.warning("Unable to plan chat request %s", request.request_id)
        return {"plan": [], "cursor": 0, "planning_error": "업무 계획을 만들지 못했습니다. 요청 내용과 OpenAI 모델 설정을 확인해 주세요."}


async def _execute_node(state: GraphState) -> GraphState:
    plan, cursor = state.get("plan", []), state.get("cursor", 0)
    if cursor >= len(plan):
        return {"cursor": cursor}
    task = plan[cursor]
    prior_tasks = state.get("tasks", [])
    missing_dependencies = [
        dependency for dependency in task.depends_on
        if dependency < 0 or dependency >= cursor or dependency >= len(prior_tasks)
        or prior_tasks[dependency].status != "completed"
    ]
    if missing_dependencies:
        result = TaskView(task_id=task.task_id, kind=task.kind, status="blocked",
                          message="선행 작업이 완료되지 않아 실행을 건너뛰었습니다.")
    else:
        result = await _run_task(task, state["request"], state["session"])
    session = state["session"]
    if session.task_results is None:
        session.task_results = {}
    session.task_results[task.task_id] = result
    if result.status == "needs_input":
        session.pending_index = cursor
    if task.kind == "policy_search":
        if session.policy_results is None:
            session.policy_results = {}
        session.policy_results[task.task_id] = result.result
    if task.kind == "report_generate":
        if session.report_results is None:
            session.report_results = {}
        session.report_results[task.task_id] = result.result
    tasks = [*state.get("tasks", []), result]
    return {"tasks": tasks, "cursor": cursor + 1}


async def _integration_node(state: GraphState) -> GraphState:
    if state.get("clarification"):
        return {"issues": [], "summary": state["clarification"], "status": "needs_input"}
    if state.get("planning_error"):
        return {"issues": [state["planning_error"]], "summary": state["planning_error"], "status": "failed"}
    tasks = state.get("tasks", [])
    if tasks and tasks[-1].kind == "leave_recommend":
        leave = tasks[-1]
        issues = [leave.message] if leave.status == "failed" else []
        return {"issues": issues, "summary": leave.message, "status": leave.status}
    if tasks and tasks[-1].kind == "report_generate" and tasks[-1].status == "needs_input":
        question = tasks[-1].message
        return {"issues": [question], "summary": question, "status": "needs_input"}
    result = integrate_results(state["request"].text, tasks)
    issues = result["issues"]
    statuses = [task.status for task in state.get("tasks", [])]
    if any(status == "waiting_approval" for status in statuses):
        status = "waiting_approval"
    elif any(status == "needs_input" for status in statuses):
        status = "needs_input"
    elif issues:
        status = "partial"
    else:
        status = "completed"
    return {"issues": issues, "summary": result["summary"], "status": status}


def _after_execute(state: GraphState) -> str:
    tasks = state.get("tasks", [])
    if tasks and tasks[-1].status in {"needs_input", "waiting_approval", "failed", "blocked"}:
        return "integrate"
    if state.get("cursor", 0) < len(state.get("plan", [])):
        return "execute"
    return "integrate"


def _after_integration(state: GraphState) -> str:
    session = state["session"]
    if state.get("status") != "partial" or session.replan_count >= MAX_REPLANS:
        return END
    if state["tasks"][-1].kind not in {"policy_search", "gmail_search", "gmail_read"} or state["tasks"][-1].status != "failed":
        return END
    session.replan_count += 1
    return "replan"


def build_workflow_graph():
    graph = StateGraph(GraphState)
    graph.add_node("router", _plan_node)
    graph.add_node("execute", _execute_node)
    graph.add_node("integrate", _integration_node)
    graph.add_edge(START, "router")
    graph.add_conditional_edges("router", lambda state: "integrate" if not state.get("plan") else "execute",
                                {"execute": "execute", "integrate": "integrate"})
    graph.add_conditional_edges("execute", _after_execute, {"execute": "execute", "integrate": "integrate"})
    graph.add_conditional_edges("integrate", _after_integration, {"replan": "router", END: END})
    return graph.compile()


_workflow = build_workflow_graph()


async def run_workflow(request: WorkflowRequest) -> WorkflowResponse:
    session = get_shared_state(request.session_id)
    initial: GraphState = {
        "request": request, "session": session, "plan": [], "cursor": 0,
        "tasks": [], "issues": [], "status": "failed", "summary": "",
    }
    final = await _workflow.ainvoke(initial, {"recursion_limit": 48})
    return WorkflowResponse(
        session_id=request.session_id,
        request_id=request.request_id,
        status=final.get("status", "failed"),
        # Answers stay in the server-side plan and need not be echoed at every turn.
        plan=[task.model_copy(update={"arguments": {}}) if task.kind in {"report_generate", "leave_recommend"} else task
              for task in final.get("plan", [])],
        tasks=final.get("tasks", []),
        summary=final.get("summary", "요청 처리를 완료하지 못했습니다."),
        issues=final.get("issues", []),
    )
