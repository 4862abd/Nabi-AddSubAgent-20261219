import asyncio
from collections.abc import Callable

import psycopg
from pydantic import ValidationError

from app.api.schemas.health import DatabaseCheckResponse, DatabaseStatus
from app.core.config import get_chroma_settings
from app.db.postgres import (
    PostgreSQLConfigurationError,
    PostgreSQLConnectionError,
    postgres_connection,
)
from app.vectorstores.chroma import (
    ChromaNotInitializedError,
    check_existing_chroma_store,
)


def _postgres_status() -> DatabaseStatus:
    try:
        with postgres_connection(connect_timeout=3, statement_timeout_ms=3000) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                if cursor.fetchone() != (1,):
                    return DatabaseStatus(status="unavailable", message="PostgreSQL 응답을 확인하지 못했습니다.")
    except ValidationError as error:
        names = {
            str(item["loc"][0])
            for item in error.errors(include_input=False, include_context=False)
            if item["loc"]
        }
        if "PGSSLMODE" in names:
            message = "PGSSLMODE를 disable, allow, prefer, require, verify-ca, verify-full 중 서버에 맞는 값으로 지정하세요."
        else:
            message = "PostgreSQL의 포트·연결 시간 등 .env 설정 형식을 확인하세요."
        return DatabaseStatus(status="configuration_error", message=message)
    except PostgreSQLConfigurationError as error:
        # This application exception contains variable names only, never values.
        return DatabaseStatus(status="not_configured", message=str(error))
    except (PostgreSQLConnectionError, psycopg.Error, OSError):
        return DatabaseStatus(
            status="unavailable",
            message="PostgreSQL에 연결하지 못했습니다. 서버·주소·인증·SSL 설정을 확인하세요.",
        )
    return DatabaseStatus(status="connected", message="PostgreSQL 연결과 기본 응답을 확인했습니다.")


def _chroma_status() -> DatabaseStatus:
    try:
        settings = get_chroma_settings()
    except (ValidationError, ValueError, OSError):
        return DatabaseStatus(
            status="configuration_error", message="CHROMA_DB_PATH에 올바른 저장 폴더를 지정하세요."
        )

    try:
        check_existing_chroma_store(settings.chroma_dir)
    except ChromaNotInitializedError:
        return DatabaseStatus(
            status="not_initialized",
            message="설정 경로에 초기화된 ChromaDB가 없습니다. 상태 확인에서는 새 DB를 생성하지 않습니다.",
        )
    except NotADirectoryError:
        return DatabaseStatus(status="configuration_error", message="CHROMA_DB_PATH는 파일이 아닌 폴더여야 합니다.")
    except Exception:
        # Dependency initialization/storage errors must not expose paths or internals.
        return DatabaseStatus(
            status="unavailable", message="ChromaDB에 접근하지 못했습니다. 권한·DB 형식·드라이버 호환성을 확인하세요."
        )
    return DatabaseStatus(status="connected", message="기존 ChromaDB와 컬렉션 메타정보에 접근했습니다.")


async def _bounded_status(probe: Callable[[], DatabaseStatus]) -> DatabaseStatus:
    try:
        return await asyncio.wait_for(asyncio.to_thread(probe), timeout=8)
    except TimeoutError:
        return DatabaseStatus(status="unavailable", message="DB 연결 상태 확인 시간이 초과되었습니다.")


async def get_database_status() -> DatabaseCheckResponse:
    postgresql, chromadb = await asyncio.gather(
        _bounded_status(_postgres_status), _bounded_status(_chroma_status)
    )
    return DatabaseCheckResponse(
        status="ok" if postgresql.status == chromadb.status == "connected" else "degraded",
        postgresql=postgresql,
        chromadb=chromadb,
    )
