import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import get_chroma_settings, get_settings
from app.rag.embeddings import embed_texts
from app.rag.indexer import _collection_name


def retrieve_policy(session_id: str, query: str, limit: int = 5) -> list[dict[str, object]]:
    settings = get_chroma_settings()
    if not (settings.chroma_dir / "chroma.sqlite3").is_file():
        return []
    client = chromadb.PersistentClient(
        path=str(settings.chroma_dir),
        settings=ChromaSettings(anonymized_telemetry=False, allow_reset=False),
    )
    try:
        try:
            collection = client.get_collection(_collection_name(session_id))
        except Exception:
            return []
        if (collection.metadata or {}).get("embedding_model") != get_settings().openai_embedding_mode:
            raise RuntimeError("저장된 문서의 임베딩 모델과 현재 OPENAI_EMBEDDING_MODE가 다릅니다. 규정 PDF를 다시 업로드하세요.")
        vector = embed_texts([query])[0]
        result = collection.query(query_embeddings=[vector], n_results=limit, include=["documents", "metadatas", "distances"])
        docs = result.get("documents", [[]])[0]
        metas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        return [
            {"text": doc, "source_name": meta.get("source_name", "알 수 없는 문서"),
             "title": meta.get("title", "규정 문서"), "heading": meta.get("heading", "본문"),
             "distance": distance}
            for doc, meta, distance in zip(docs, metas, distances)
        ]
    finally:
        client.close()
