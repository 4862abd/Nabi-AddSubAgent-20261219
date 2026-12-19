from fastapi import APIRouter

from app.api.schemas.health import DatabaseCheckResponse, HealthResponse
from app.services.database_health import get_database_status


router = APIRouter(prefix="/api", tags=["environment"])
db_router = APIRouter(prefix="/health", tags=["environment"])


@router.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    """Report process liveness only; no dependency connections are attempted."""
    return HealthResponse()


@db_router.get("/dbcheck", response_model=DatabaseCheckResponse)
async def get_dbcheck() -> DatabaseCheckResponse:
    """Return independent DB statuses without credentials or raw driver errors."""
    return await get_database_status()
