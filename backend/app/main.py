import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.chat import router as chat_router
from app.api.routes.chat_history import router as chat_history_router
from app.api.routes.health import db_router, router as health_router
from app.api.routes.documents import router as policies_router
from app.api.routes.gmail import router as gmail_router
from app.api.routes.reports import router as reports_router
from app.api.routes.requests import router as workflow_router
from app.core.config import get_settings
from app.services.chat_history import close_chat_history


settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await asyncio.to_thread(close_chat_history)


app = FastAPI(
    title=settings.app_name,
    description="나비 업무 채팅 · 사내규정 검색, 보고서 작성, Gmail 업무 처리",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Accept", "Content-Type"],
)
app.include_router(health_router)
app.include_router(db_router)
app.include_router(chat_router)
app.include_router(chat_history_router)
app.include_router(policies_router)
app.include_router(reports_router)
app.include_router(gmail_router)
app.include_router(workflow_router)
