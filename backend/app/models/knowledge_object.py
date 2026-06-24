"""
KnowledgeObject model — primary system entity.
Documents are sources. Knowledge Objects are assets.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class KnowledgeObject(Base):
    __tablename__ = "knowledge_objects"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String, nullable=False)
    # Free-form type label derived from the source (note, pdf, docx, odt, md, code, …).
    # Not constrained — Forge maps many extensions to a normalized label.
    type: Mapped[str] = mapped_column(
        String, nullable=False
    )
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_path: Mapped[str | None] = mapped_column(String, nullable=True)
    metadata_: Mapped[dict] = mapped_column("metadata", JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    user = relationship("User", back_populates="knowledge_objects")
    chunks = relationship(
        "DocumentChunk", back_populates="knowledge_object", cascade="all, delete-orphan"
    )
    # V2: extracted topics & entities (eager-loaded so responses include them)
    topics = relationship(
        "Topic", secondary="knowledge_topics", back_populates="knowledge_objects", lazy="selectin"
    )
