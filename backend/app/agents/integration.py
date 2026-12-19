from app.api.schemas.workflow import TaskView


def integrate_results(user_request: str, tasks: list[TaskView]) -> dict[str, object]:
    summaries = []
    issues = []
    for task in tasks:
        if task.status in {"failed", "blocked", "needs_input", "cancelled"}:
            issues.append(task.message)
        if task.kind == "policy_search" and task.result.get("citations"):
            summaries.append("업로드한 규정에서 관련 구간을 찾았습니다.")
        elif task.message:
            summaries.append(task.message)
    if not tasks:
        issues.append("처리할 업무를 구체적으로 알려 주세요.")
    return {"summary": "\n".join(summaries or issues), "issues": issues}
