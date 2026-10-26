import math
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.asset import AssetChunk
from app.models.resource import Resource

logger = get_logger(__name__)


@dataclass
class RetrievedChunk:
    chunk_id: uuid.UUID
    asset_id: uuid.UUID
    resource_id: uuid.UUID | None
    resource_title: str
    modality: str
    content: str
    metadata_json: dict[str, Any]
    citation_label: str
    score: float


def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    """Computes cosine similarity between two unit or non-unit vectors."""
    dot = sum(a * b for a, b in zip(v1, v2, strict=False))
    norm1 = math.sqrt(sum(a * a for a in v1))
    norm2 = math.sqrt(sum(b * b for b in v2))
    if norm1 == 0.0 or norm2 == 0.0:
        return 0.0
    return dot / (norm1 * norm2)


class VectorStore:
    """
    Project-scoped vector store adhering to Section 0.5.
    SQL resolves asset IDs belonging to the project (and selected resources),
    then vector search is restricted strictly to those asset IDs.
    """

    def search(
        self,
        project_id: uuid.UUID,
        query_vector: list[float],
        db: Session,
        top_k: int = 5,
        resource_ids: list[uuid.UUID] | None = None,
        min_score: float = 0.0,
    ) -> list[RetrievedChunk]:
        # 1. Resolve asset IDs strictly belonging to this project (and optional resource filter)
        res_stmt = select(Resource.id, Resource.asset_id, Resource.title).where(
            Resource.project_id == project_id,
            Resource.status == "ready",
        )
        if resource_ids:
            res_stmt = res_stmt.where(Resource.id.in_(resource_ids))

        allowed_resources = db.execute(res_stmt).all()
        if not allowed_resources:
            logger.info("Project %s has 0 ready resources matching search filter", project_id)
            return []

        # Mapping asset_id -> (resource_id, title)
        asset_to_res: dict[uuid.UUID, tuple[uuid.UUID, str]] = {
            row[1]: (row[0], row[2]) for row in allowed_resources
        }
        allowed_asset_ids = list(asset_to_res.keys())

        # 2. Query candidate chunks restricted to allowed asset IDs
        is_postgres = db.bind is not None and db.bind.dialect.name == "postgresql"

        results: list[RetrievedChunk] = []

        if is_postgres:
            try:
                # PostgreSQL with pgvector cosine distance operator (<=>)
                # Cosine similarity = 1 - (embedding <=> query_vector)
                distance_col = AssetChunk.embedding.cosine_distance(query_vector)  # type: ignore[attr-defined]
                stmt = (
                    select(AssetChunk, distance_col.label("distance"))
                    .where(AssetChunk.asset_id.in_(allowed_asset_ids))
                    .order_by("distance")
                    .limit(top_k * 2)
                )
                rows = db.execute(stmt).all()
                for chunk, dist in rows:
                    score = max(0.0, 1.0 - float(dist))
                    if score >= min_score:
                        res_info = asset_to_res.get(chunk.asset_id, (None, ""))
                        meta = chunk.metadata_json or {}
                        citation = meta.get("citation_label", f"[{chunk.modality}]")
                        results.append(
                            RetrievedChunk(
                                chunk_id=chunk.id,
                                asset_id=chunk.asset_id,
                                resource_id=res_info[0],
                                resource_title=res_info[1],
                                modality=chunk.modality,
                                content=chunk.content,
                                metadata_json=meta,
                                citation_label=citation,
                                score=round(score, 4),
                            )
                        )
                return results[:top_k]
            except Exception as e:
                logger.warning("PostgreSQL pgvector query error; falling back to in-memory cosine: %s", e)

        # Fallback for SQLite / tests / in-memory dialect
        stmt = select(AssetChunk).where(AssetChunk.asset_id.in_(allowed_asset_ids))
        chunks = db.execute(stmt).scalars().all()

        scored: list[tuple[float, AssetChunk]] = []
        for chunk in chunks:
            if not chunk.embedding:
                continue
            emb = chunk.embedding if isinstance(chunk.embedding, list) else list(chunk.embedding)
            sim = cosine_similarity(query_vector, emb)
            if sim >= min_score:
                scored.append((sim, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)

        for sim, chunk in scored[:top_k]:
            res_info = asset_to_res.get(chunk.asset_id, (None, ""))
            meta = chunk.metadata_json or {}
            citation = meta.get("citation_label", f"[{chunk.modality}]")
            results.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    asset_id=chunk.asset_id,
                    resource_id=res_info[0],
                    resource_title=res_info[1],
                    modality=chunk.modality,
                    content=chunk.content,
                    metadata_json=meta,
                    citation_label=citation,
                    score=round(sim, 4),
                )
            )

        return results


vector_store = VectorStore()
