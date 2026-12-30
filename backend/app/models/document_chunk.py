"""
DocumentChunk model — stores processed chunks with vector embeddings.
"""
import uuid
from sqlalchemy import Integer, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from app.db.session import Base


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    # Created by migration d3c4e5f6a7b8; declared here so autogenerate doesn't drop it.
    __table_args__ = (
        Index(
            "ix_document_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    knowledge_object_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_objects.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(Vector(1536), nullable=True)  # text-embedding-3-small
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)

    # Relationships
    knowledge_object = relationship("KnowledgeObject", back_populates="chunks")
