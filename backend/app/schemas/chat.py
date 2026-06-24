"""
Chat request/response schemas.
"""
from pydantic import BaseModel
from uuid import UUID


class ChatRequest(BaseModel):
    message: str


class SourceReference(BaseModel):
    knowledge_object_id: UUID
    title: str
    chunk_text: str
    relevance_score: float


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceReference]
