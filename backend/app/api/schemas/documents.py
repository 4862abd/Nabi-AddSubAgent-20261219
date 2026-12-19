from pydantic import BaseModel


class PolicyDocumentResponse(BaseModel):
    session_id: str
    document_id: str
    title: str
    chunk_count: int
    page_count: int


class PolicyCitation(BaseModel):
    source_name: str
    title: str
    heading: str
    excerpt: str


class PolicyAnswerResponse(BaseModel):
    answer: str
    citations: list[PolicyCitation]
