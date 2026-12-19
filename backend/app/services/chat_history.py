import logging
from threading import RLock
from uuid import UUID, uuid4

import psycopg

from app.db.postgres import (
    PostgreSQLConfigurationError,
    PostgreSQLConnectionError,
    open_postgres_connection,
)


logger = logging.getLogger(__name__)


class ChatHistoryUnavailable(RuntimeError):
    """The ephemeral PostgreSQL conversation store is unavailable."""


class ChatHistoryStore:
    """Text-only chat history held in a PostgreSQL temporary table per backend process."""

    def __init__(self) -> None:
        self._connection: psycopg.Connection | None = None
        self._lock = RLock()

    def _get_connection(self) -> psycopg.Connection:
        if self._connection is None or self._connection.closed:
            try:
                self._connection = open_postgres_connection(application_name="nabi-chat-history")
            except (PostgreSQLConfigurationError, PostgreSQLConnectionError) as error:
                raise ChatHistoryUnavailable(str(error)) from None
            try:
                with self._connection.cursor() as cursor:
                    cursor.execute(
                        """
                        CREATE TEMP TABLE IF NOT EXISTS nabi_chat_messages (
                            message_id UUID PRIMARY KEY,
                            owner_id UUID NOT NULL,
                            session_id UUID NOT NULL,
                            role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
                            content TEXT NOT NULL,
                            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
                        ) ON COMMIT PRESERVE ROWS
                        """
                    )
                    cursor.execute(
                        "CREATE INDEX IF NOT EXISTS nabi_chat_messages_owner_session_idx "
                        "ON nabi_chat_messages (owner_id, session_id, created_at)"
                    )
                self._connection.commit()
            except psycopg.Error as error:
                self._connection.close()
                self._connection = None
                self._raise_unavailable(error)
        return self._connection

    @staticmethod
    def _raise_unavailable(error: psycopg.Error) -> None:
        logger.warning(
            "Chat history database operation failed: exception_type=%s sqlstate=%s",
            type(error).__name__,
            error.sqlstate,
        )
        raise ChatHistoryUnavailable(
            "대화 기록 저장소에 연결할 수 없습니다. PostgreSQL 설정과 연결 상태를 확인하세요."
        ) from None

    def append(self, owner_id: UUID, session_id: UUID, role: str, content: str) -> UUID:
        message_id = uuid4()
        with self._lock:
            connection = self._get_connection()
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO nabi_chat_messages "
                        "(message_id, owner_id, session_id, role, content) "
                        "VALUES (%s, %s, %s, %s, %s)",
                        (message_id, owner_id, session_id, role, content),
                    )
                connection.commit()
            except psycopg.Error as error:
                connection.rollback()
                self._raise_unavailable(error)
        return message_id

    def list_sessions(self, owner_id: UUID) -> list[dict[str, object]]:
        with self._lock:
            connection = self._get_connection()
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT session_id,
                               (array_agg(content ORDER BY created_at, message_id)
                                FILTER (WHERE role = 'user'))[1] AS title,
                               min(created_at) AS created_at,
                               max(created_at) AS updated_at,
                               count(*) AS message_count
                        FROM nabi_chat_messages
                        WHERE owner_id = %s
                        GROUP BY session_id
                        ORDER BY max(created_at) DESC
                        """,
                        (owner_id,),
                    )
                    rows = cursor.fetchall()
                connection.commit()
            except psycopg.Error as error:
                connection.rollback()
                self._raise_unavailable(error)
        return [
            {
                "session_id": row[0],
                "title": str(row[1] or "새 대화")[:80],
                "created_at": row[2],
                "updated_at": row[3],
                "message_count": row[4],
            }
            for row in rows
        ]

    def get_messages(self, owner_id: UUID, session_id: UUID) -> list[dict[str, object]]:
        with self._lock:
            connection = self._get_connection()
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT message_id, role, content, created_at "
                        "FROM nabi_chat_messages "
                        "WHERE owner_id = %s AND session_id = %s "
                        "ORDER BY created_at, message_id",
                        (owner_id, session_id),
                    )
                    rows = cursor.fetchall()
                connection.commit()
            except psycopg.Error as error:
                connection.rollback()
                self._raise_unavailable(error)
        return [
            {"message_id": row[0], "role": row[1], "content": row[2], "created_at": row[3]}
            for row in rows
        ]

    def close(self) -> None:
        with self._lock:
            if self._connection is not None:
                self._connection.close()
                self._connection = None


chat_history = ChatHistoryStore()


def save_chat_message(owner_id: UUID, session_id: UUID, role: str, content: str) -> UUID:
    return chat_history.append(owner_id, session_id, role, content)


def list_chat_sessions(owner_id: UUID) -> list[dict[str, object]]:
    return chat_history.list_sessions(owner_id)


def get_chat_messages(owner_id: UUID, session_id: UUID) -> list[dict[str, object]]:
    return chat_history.get_messages(owner_id, session_id)


def close_chat_history() -> None:
    chat_history.close()
