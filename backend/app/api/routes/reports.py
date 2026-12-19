import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.api.schemas.reports import (
    GenerateReportRequest,
    GenerateReportResponse,
    ReportTemplateListResponse,
)
from app.services.reports import generate_report, list_templates, report_file


router = APIRouter(prefix="/api/reports", tags=["reports"])
logger = logging.getLogger(__name__)


@router.get("/templates", response_model=ReportTemplateListResponse)
def get_report_templates(session_id: str = "") -> ReportTemplateListResponse:
    return ReportTemplateListResponse(session_id=session_id, templates=list_templates())


@router.post("/generate", response_model=GenerateReportResponse)
def create_report(request: GenerateReportRequest) -> GenerateReportResponse:
    try:
        return GenerateReportResponse(**generate_report(
            request.session_id, request.values, request.template_id,
        ))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Report PDF generation failed")
        raise HTTPException(
            status_code=500,
            detail="PDF 생성 중 오류가 발생했습니다. 백엔드 터미널의 오류 로그를 확인하세요.",
        ) from exc


@router.get("/{session_id}/artifacts/{artifact_id}")
def download_report(session_id: str, artifact_id: str) -> FileResponse:
    path = report_file(session_id, artifact_id)
    if path is None:
        raise HTTPException(status_code=404, detail="현재 세션에서 보고서를 찾을 수 없습니다.")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename="report.pdf",
        content_disposition_type="inline",
    )
