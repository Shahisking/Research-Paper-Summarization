from typing import List

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    detail: str


class UploadResponse(BaseModel):
    title: str
    keywords: List[str]
    summary: str
    key_findings: List[str]
    page_count: int
    file_name: str
