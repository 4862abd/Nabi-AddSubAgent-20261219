from functools import lru_cache

from openai import OpenAI

from app.core.config import get_settings


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    settings = get_settings()
    if settings.openai_api_key is None:
        raise RuntimeError(".env에 OPENAI_API_KEY를 설정하세요.")
    if not settings.openai_embedding_mode:
        raise RuntimeError(".env에 OPENAI_EMBEDDING_MODE에 임베딩 모델명을 설정하세요.")
    return OpenAI(api_key=settings.openai_api_key.get_secret_value(), timeout=60.0, max_retries=2)


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    settings = get_settings()
    if not settings.openai_embedding_mode:
        raise RuntimeError(".env에 OPENAI_EMBEDDING_MODE에 임베딩 모델명을 설정하세요.")
    client = _client()
    vectors: list[list[float]] = []
    for start in range(0, len(texts), 32):
        batch = texts[start:start + 32]
        response = client.embeddings.create(
            model=settings.openai_embedding_mode,
            input=batch,
            encoding_format="float",
        )
        ordered = sorted(response.data, key=lambda item: item.index)
        vectors.extend(item.embedding for item in ordered)
    return vectors
