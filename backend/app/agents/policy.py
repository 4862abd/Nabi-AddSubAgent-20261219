from app.rag.retriever import retrieve_policy


def run_policy_task(session_id: str, query: str) -> dict[str, object]:
    if not query.strip():
        return {"message": "규정 질문을 입력해 주세요.", "citations": []}
    results = retrieve_policy(session_id, query)
    citations = [
        {
            "source_name": str(item["source_name"]),
            "title": str(item["title"]),
            "heading": str(item["heading"]),
            "excerpt": str(item["text"]),
        }
        for item in results
    ]
    if not citations:
        return {
            "message": "현재 세션에서 질문과 관련된 규정 근거를 찾지 못했습니다.",
            "citations": [],
        }
    answer = "\n\n".join(f"[{item['heading']}] {item['excerpt']}" for item in citations)
    return {
        "message": "업로드한 규정에서 찾은 근거입니다. 원문 구간을 확인해 주세요.\n\n" + answer,
        "citations": citations,
    }
