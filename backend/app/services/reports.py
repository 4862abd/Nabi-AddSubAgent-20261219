from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

from app.agents.report import fill_report_template, next_question, resolve_values, template_fields
from app.core.config import get_settings
from app.reporting.pdf import render_html_template_pdf
from app.reporting.templates import FORM_FIELDS, find_report_template


def session_key(session_id: str) -> str:
    return sha256(session_id.encode("utf-8")).hexdigest()[:32]


def list_templates() -> list[dict[str, object]]:
    items = []
    for stem in FORM_FIELDS:
        template = find_report_template(f"{stem}.html")
        if template:
            items.append({
                "template_id": template.path.name, "filename": template.path.name, "title": template.title,
                "fields": template.fields, "required_fields": template.required({}),
            })
    return items


def generate_report(
    session_id: str, values: dict[str, str], template_id: str | None = None,
) -> dict[str, object]:
    template = find_report_template(template_id)
    if not template:
        return {"status": "not_ready", "message": "채팅창 아래 ‘보고서 양식 선택’에서 작성할 서식을 골라 주세요.",
                "missing_fields": []}
    resolved = resolve_values(template_fields(template), values)
    resolved = {key: value.strip() for key, value in resolved.items()}
    question = next_question(template, resolved)
    if question:
        return question
    rendered = fill_report_template(template, resolved)
    pdf = render_html_template_pdf(rendered)
    artifact_id = str(uuid4())
    output_directory = get_settings().reports_dir / session_key(session_id) / "artifacts"
    output_directory.mkdir(parents=True, exist_ok=True)
    (output_directory / f"{artifact_id}.pdf").write_bytes(pdf)
    return {
        "status": "ready", "message": f"{template.title} PDF를 작성했습니다.",
        "missing_fields": [], "artifact_id": artifact_id,
        "filename": template.path.with_suffix(".pdf").name,
        "download_url": f"/api/reports/{session_id}/artifacts/{artifact_id}",
    }


def report_file(session_id: str, artifact_id: str) -> Path | None:
    try:
        normalized_id = str(UUID(artifact_id))
    except ValueError:
        return None
    path = get_settings().reports_dir / session_key(session_id) / "artifacts" / f"{normalized_id}.pdf"
    return path if path.is_file() else None
