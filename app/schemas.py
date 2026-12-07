"""Pydantic request / response models (the API contract)."""
from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    top_k: int | None = Field(default=None, ge=1, le=10)


class Source(BaseModel):
    n: int
    document: str
    page: int
    section: str
    date: str | None
    status: str
    text: str


class Citations(BaseModel):
    cited: list[int]
    invalid: list[int]
    ok: bool


class AskResponse(BaseModel):
    answer: str
    declined: bool
    citations: Citations
    sources: list[Source]


class DocumentInfo(BaseModel):
    id: str
    name: str
    pages: int
    chunks: int
    date: str | None
    status: str


class GeneratedQuestion(BaseModel):
    type: str
    q: str
    expected: str = ""
