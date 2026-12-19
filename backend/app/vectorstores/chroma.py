from pathlib import Path


class ChromaNotInitializedError(RuntimeError):
    """The configured directory does not contain an existing Chroma store."""


def check_existing_chroma_store(path: Path) -> None:
    """Validate an existing local store; do not create collections or embeddings."""
    if not path.exists():
        raise ChromaNotInitializedError
    if not path.is_dir():
        raise NotADirectoryError
    if not (path / "chroma.sqlite3").is_file():
        raise ChromaNotInitializedError

    import chromadb
    from chromadb.config import Settings as ClientSettings

    # Validate rather than automatically apply database schema migrations.
    client = chromadb.PersistentClient(
        path=str(path),
        settings=ClientSettings(
            anonymized_telemetry=False,
            allow_reset=False,
            migrations="validate",
        ),
    )
    try:
        client.list_collections(limit=1)
    finally:
        client.close()
