"""
Chat request/response schemas.
"""
from pydantic import BaseModel, Field
from uuid import UUID


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)


class SourceReference(BaseModel):
    knowledge_object_id: UUID
    title: str
    chunk_text: str
    relevance_score: float
    path: str | None = None  # where the file is on this computer; not sent to OpenAI


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceReference]
