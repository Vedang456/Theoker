"""
Knowledge Object request/response schemas.
"""
from pydantic import BaseModel
from uuid import UUID
from datetime import datetime


class KnowledgeCreate(BaseModel):
    title: str
    content: str
    type: str = "note"


class KnowledgePatch(BaseModel):
    title: str | None = None
    content: str | None = None


class TopicOut(BaseModel):
    id: UUID
    name: str
    kind: str  # 'topic' | 'entity'

    model_config = {"from_attributes": True}


class KnowledgeResponse(BaseModel):
    id: UUID
    user_id: UUID
    title: str
    type: str
    content: str | None
    summary: str | None
    source_path: str | None
    metadata_: dict | None = None
    created_at: datetime
    updated_at: datetime
    status: str = "ready"  # processing | ready | failed
    topics: list[TopicOut] = []  # V2: extracted topics & entities

    model_config = {"from_attributes": True}


class TopicWithCount(BaseModel):
    id: UUID
    name: str
    kind: str
    count: int  # number of knowledge objects tagged with this topic

    model_config = {"from_attributes": True}


# ── V2.5: category-centric Knowledge Nodes (the user-facing "objects") ──

class SourceBrief(BaseModel):
    """A source (uploaded file / note) nested under a Knowledge Node."""
    id: UUID
    title: str
    type: str
    summary: str | None = None
    status: str = "ready"
    path: str | None = None  # where the file is, if read from this computer

    model_config = {"from_attributes": True}


class NodeOut(BaseModel):
    """A category node as shown in the inbox list."""
    id: UUID
    name: str
    summary: str | None = None
    source_count: int
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class NodeDetail(BaseModel):
    """A category node with its assimilated sources."""
    id: UUID
    name: str
    summary: str | None = None
    updated_at: datetime | None = None
    sources: list[SourceBrief] = []

    model_config = {"from_attributes": True}


class GraphEdge(BaseModel):
    """An undirected link between two nodes that share one or more sources."""
    source: UUID
    target: UUID
    weight: int  # number of shared sources


class KnowledgeGraphOut(BaseModel):
    """The knowledge graph: category nodes + their co-occurrence edges."""
    nodes: list[NodeOut]
    edges: list[GraphEdge]


class SourceNode(BaseModel):
    """A source rendered as a node inside a category's sub-graph."""
    id: UUID
    title: str
    type: str
    summary: str | None = None
    entity_count: int = 0  # drives the node radius in the sub-graph

    model_config = {"from_attributes": True}


class NodeSubGraphOut(BaseModel):
    """The 'graph inside a graph': one category's sources + their shared-entity edges."""
    id: UUID
    name: str
    summary: str | None = None
    sources: list[SourceNode]
    edges: list[GraphEdge]  # weight = number of entities the two sources share


class UploadStatusResponse(BaseModel):
    id: UUID
    title: str
    type: str
    status: str  # processing | ready | failed
    created_at: datetime

    model_config = {"from_attributes": True}
