from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "nabi-backend"
    stage: Literal[1] = 1


class DatabaseStatus(BaseModel):
    status: Literal[
        "connected", "not_configured", "configuration_error",
        "not_initialized", "unavailable",
    ]
    message: str


class DatabaseCheckResponse(BaseModel):
    status: Literal["ok", "degraded"]
    postgresql: DatabaseStatus
    chromadb: DatabaseStatus
