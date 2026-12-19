from typing import Literal

from pydantic import BaseModel, Field


class ReportTemplateItem(BaseModel):
    template_id: str
    filename: str
    title: str
    fields: list[str]
    required_fields: list[str]


class ReportTemplateListResponse(BaseModel):
    session_id: str
    templates: list[ReportTemplateItem]


class GenerateReportRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    template_id: str | None = Field(default=None, min_length=1, max_length=255)
    values: dict[str, str]


class GenerateReportResponse(BaseModel):
    status: Literal["ready", "not_ready", "needs_input"]
    message: str
    missing_fields: list[str] = Field(default_factory=list)
    choices: list[str] = Field(default_factory=list)
    next_field: str | None = None
    filename: str | None = None
    artifact_id: str | None = None
    download_url: str | None = None
