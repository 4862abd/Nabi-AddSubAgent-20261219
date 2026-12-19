from collections.abc import Iterator
from contextlib import contextmanager
import logging

import psycopg
from psycopg import Connection

from app.core.config import get_postgres_settings


logger = logging.getLogger(__name__)


class PostgreSQLConfigurationError(RuntimeError):
    """PostgreSQL connection settings require user input."""


class PostgreSQLConnectionError(RuntimeError):
    """Connection failure with credentials and server details omitted."""


@contextmanager
def postgres_connection(
    *, connect_timeout: int | None = None, statement_timeout_ms: int | None = None
) -> Iterator[Connection]:
    """Open on explicit use and close on exit; run no queries or implicit commits."""
    connection = open_postgres_connection(
        connect_timeout=connect_timeout,
        statement_timeout_ms=statement_timeout_ms,
    )
    try:
        yield connection
    finally:
        # Pending transactions are not committed by this connection-only helper.
        connection.close()


def open_postgres_connection(
    *,
    connect_timeout: int | None = None,
    statement_timeout_ms: int | None = None,
    application_name: str = "nabi-backend",
) -> Connection:
    """Open an explicitly requested connection for a caller-managed lifetime."""
    settings = get_postgres_settings()
    required = {
        "PGHOST": settings.postgres_host,
        "PGDATABASE": settings.postgres_database,
        "PGUSER": settings.postgres_user,
        "PGSSLMODE": settings.postgres_sslmode,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise PostgreSQLConfigurationError(
            "PostgreSQL 설정이 필요합니다: " + ", ".join(missing)
        )

    options: dict[str, str | int | None] = {
        "host": settings.postgres_host,
        "port": settings.postgres_port,
        "dbname": settings.postgres_database,
        "user": settings.postgres_user,
        "sslmode": settings.postgres_sslmode,
        "connect_timeout": min(settings.postgres_connect_timeout, connect_timeout)
        if connect_timeout is not None else settings.postgres_connect_timeout,
        "application_name": application_name,
    }
    if settings.postgres_password is not None:
        options["password"] = settings.postgres_password.get_secret_value()
    if settings.postgres_sslrootcert is not None:
        options["sslrootcert"] = settings.postgres_sslrootcert
    if statement_timeout_ms is not None:
        if statement_timeout_ms < 1:
            raise ValueError("statement_timeout_ms must be positive")
        options["options"] = f"-c statement_timeout={statement_timeout_ms}"
    if connect_timeout is not None and connect_timeout < 1:
        raise ValueError("connect_timeout must be positive")

    try:
        return psycopg.connect(**options)
    except psycopg.Error as error:
        # Keep the useful failure category without logging server, user, DB or password values.
        logger.warning(
            "PostgreSQL connection failed: exception_type=%s sqlstate=%s",
            type(error).__name__,
            error.sqlstate,
        )
        raise PostgreSQLConnectionError(
            "PostgreSQL에 연결하지 못했습니다. 서버 상태와 .env의 주소·인증·SSL 설정을 확인하세요."
        ) from None

