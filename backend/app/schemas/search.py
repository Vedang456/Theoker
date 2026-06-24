"""
Search request/response schemas.
"""
from pydantic import BaseModel
from uuid import UUID
from enum import Enum


class SearchMode(str, Enum):
    keyword = "keyword"
    semantic = "semantic"
    hybrid = "hybrid"


class SearchResult(BaseModel):
    knowledge_object_id: UUID
    title: str
    type: str
    chunk_text: str
    score: float
    user_id: UUID


class SearchResponse(BaseModel):
    query: str
    mode: SearchMode
    results: list[SearchResult]
    total: int
