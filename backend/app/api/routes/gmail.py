from fastapi import APIRouter, Depends, HTTPException, Request

from app.agents.gmail import MailRequestError, decide_mail, prepare_mail, read_mail, search_mail
from app.api.schemas.mail import (
    DecisionRequest, DecisionResponse, DraftRequest, MailDetail, MailDraft,
    ReadRequest, SearchRequest, SearchResponse,
)
from app.core.config import get_settings
from app.integrations.oauth import TOKEN_PATH


def check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    allowed = {*get_settings().allowed_origins, "http://127.0.0.1:8000", "http://localhost:8000"}
    if origin is not None and origin not in allowed:
        raise HTTPException(403, "허용된 로컬 화면에서 Gmail 기능을 사용해 주세요.")


router = APIRouter(prefix="/api/gmail", tags=["gmail"], dependencies=[Depends(check_origin)])


@router.get("/status")
def status() -> dict[str, bool]:
    return {"oauth_configured": TOKEN_PATH.is_file()}


@router.post("/search")
async def search(request: SearchRequest) -> SearchResponse:
    try:
        return await search_mail(request)
    except MailRequestError as error:
        raise HTTPException(error.status_code, str(error)) from error


@router.post("/read")
async def read(request: ReadRequest) -> MailDetail:
    try:
        return await read_mail(request)
    except MailRequestError as error:
        raise HTTPException(error.status_code, str(error)) from error


@router.post("/drafts")
async def draft(request: DraftRequest) -> MailDraft:
    try:
        return prepare_mail(request)
    except MailRequestError as error:
        raise HTTPException(error.status_code, str(error)) from error


@router.post("/decision")
async def decision(request: DecisionRequest) -> DecisionResponse:
    try:
        return await decide_mail(request)
    except MailRequestError as error:
        raise HTTPException(error.status_code, str(error)) from error
