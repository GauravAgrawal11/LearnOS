import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.asset import AssetChunk
from app.providers.embedding import get_embedding_provider

logger = get_logger(__name__)


def index_chunks(
    asset_id: uuid.UUID,
    chunks: list[dict[str, Any]],
    db: Session,
    pipeline_version: int = 1,
) -> int:
    """
    Computes vector embeddings for chunks and persists them idempotently into asset_chunks.
    If chunks already exist for this (asset_id, pipeline_version, modality, chunk_index),
    they are updated or retained without duplicate creation.
    """
    if not chunks:
        logger.info("No chunks to index for asset %s", asset_id)
        return 0

    provider = get_embedding_provider()
    texts = [c["content"] for c in chunks]

    embeddings = provider.embed_batch(texts)

    if len(embeddings) != len(texts):
        from app.core.errors import AppError
        raise AppError(
            f"Embedding count mismatch: expected {len(texts)} embeddings, got {len(embeddings)}",
            code="EMBEDDING_COUNT_MISMATCH",
            status_code=500,
        )

    for emb in embeddings:
        if len(emb) != provider.dimension:
            from app.core.errors import AppError
            raise AppError(
                f"Embedding vector width mismatch: expected {provider.dimension}, got {len(emb)}",
                code="EMBEDDING_WIDTH_MISMATCH",
                status_code=500,
            )

    inserted_or_updated = 0

    for chunk_data, emb in zip(chunks, embeddings, strict=True):
        modality = chunk_data["modality"]
        idx = chunk_data["chunk_index"]

        existing = db.execute(
            select(AssetChunk).where(
                AssetChunk.asset_id == asset_id,
                AssetChunk.pipeline_version == pipeline_version,
                AssetChunk.modality == modality,
                AssetChunk.chunk_index == idx,
            )
        ).scalar_one_or_none()

        if existing:
            existing.content = chunk_data["content"]
            existing.embedding = emb
            existing.metadata_json = chunk_data.get("metadata_json", {})
        else:
            new_chunk = AssetChunk(
                asset_id=asset_id,
                pipeline_version=pipeline_version,
                modality=modality,
                chunk_index=idx,
                content=chunk_data["content"],
                embedding=emb,
                metadata_json=chunk_data.get("metadata_json", {}),
            )
            db.add(new_chunk)
        inserted_or_updated += 1

    db.commit()
    logger.info("Successfully indexed %d chunks for asset %s", inserted_or_updated, asset_id)
    return inserted_or_updated
