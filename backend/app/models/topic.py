"""
Topic model — V2 Knowledge Modeling.

Topics and entities extracted from Knowledge Objects. A Topic is a labelled node
(kind = 'topic' | 'entity'); the knowledge_topics association links objects to topics,
forming the bipartite object↔topic graph that later (V6) becomes a full knowledge graph.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Text, DateTime, ForeignKey, UniqueConstraint, Table, Column
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


# Many-to-many: Knowledge Object ↔ Topic
knowledge_topics = Table(
    "knowledge_topics",
    Base.metadata,
    Column(
        "knowledge_object_id",
        UUID(as_uuid=True),
        ForeignKey("knowledge_objects.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "topic_id",
        UUID(as_uuid=True),
        ForeignKey("topics.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Topic(Base):
    __tablename__ = "topics"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    kind: Mapped[str] = mapped_column(String, nullable=False, default="topic")  # 'topic' | 'entity'
    # V2.5: a 'topic' node carries a synthesized summary assimilated from its sources.
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("user_id", "name", "kind", name="uq_topic_user_name_kind"),
    )

    knowledge_objects = relationship(
        "KnowledgeObject", secondary=knowledge_topics, back_populates="topics"
    )
