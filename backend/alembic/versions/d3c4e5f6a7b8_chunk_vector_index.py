"""HNSW vector index on document_chunks.embedding (Orion search optimization)

Why: semantic search ranks chunks by `embedding <=> query` (cosine distance). Without
an index, pgvector does a sequential scan — O(N) distance computations + a full sort per
query. An HNSW (Hierarchical Navigable Small World) index turns this into an approximate
nearest-neighbour lookup that stays fast (≈ sub-linear, O(log N)-ish) as the knowledge
base grows from dozens to hundreds of thousands of chunks.

- `vector_cosine_ops` matches the cosine_distance operator used in Orion.
- HNSW (vs IVFFlat) needs no training pass and gives better recall on a growing dataset;
  the trade-off is more index memory/build time, acceptable for this workload.

Revision ID: d3c4e5f6a7b8
Revises: c2b3d4e5f6a7
"""
from typing import Sequence, Union

from alembic import op


revision: str = "d3c4e5f6a7b8"
down_revision: Union[str, None] = "c2b3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # CONCURRENTLY is not used: Alembic runs inside a transaction and the initial dataset
    # is small, so a plain CREATE INDEX is fine. m/ef_construction are pgvector defaults.
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding_hnsw "
        "ON document_chunks USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_embedding_hnsw")
