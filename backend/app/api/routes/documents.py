import logging

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.api.schemas.documents import PolicyDocumentResponse
from app.rag.indexer import index_policy_pdf


router = APIRouter(prefix="/api/policies", tags=["policy-rag"])
logger = logging.getLogger(__name__)
MAX_PDF_BYTES = 5 * 1024 * 1024


@router.post("/documents", response_model=PolicyDocumentResponse)
async def upload_policy_document(
    session_id: str = Form(min_length=1, max_length=100),
    file: UploadFile = File(...),
) -> PolicyDocumentResponse:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail="PDF 파일(.pdf)만 업로드할 수 있습니다.")
    content = await file.read(MAX_PDF_BYTES + 1)
    if len(content) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF 파일은 5MB 이하여야 합니다.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="올바른 PDF 파일을 선택하세요.")
    try:
        indexed = index_policy_pdf(session_id, file.filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        # Keep the client response free of provider details and secrets, while
        # retaining the traceback in the backend console for diagnosis.
        logger.exception("Policy PDF indexing failed")
        raise HTTPException(
            status_code=503,
            detail="규정 PDF 색인 중 OpenAI 임베딩 또는 ChromaDB 처리에 실패했습니다. 백엔드 터미널의 오류 로그를 확인하세요.",
        ) from exc
    return PolicyDocumentResponse(session_id=session_id, **indexed)
