"""Switch embeddings to OpenAI: vector(768) -> vector(1536)

Vectors from different models can't be compared, so old ones are cleared. The chunk
text is kept; run `python -m scripts.reembed` to fill the vectors again.

Revision ID: f5e6a7b8c9d0
Revises: e4d5f6a7b8c9
"""
from typing import Sequence, Union

from alembic import op


revision: str = "f5e6a7b8c9d0"
down_revision: Union[str, None] = "e4d5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _resize(dimensions: int) -> None:
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_embedding_hnsw")
    op.execute(
        f"ALTER TABLE document_chunks ALTER COLUMN embedding TYPE vector({dimensions}) USING NULL"
    )
    op.execute(
        "CREATE INDEX ix_document_chunks_embedding_hnsw "
        "ON document_chunks USING hnsw (embedding vector_cosine_ops)"
    )


def upgrade() -> None:
    _resize(1536)


def downgrade() -> None:
    _resize(768)
