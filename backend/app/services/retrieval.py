import uuid

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.providers.embedding import get_embedding_provider
from app.repositories.vector_store import RetrievedChunk, vector_store

logger = get_logger(__name__)


class RetrievalService:
    """Service providing grounded semantic search scoped to project resources."""

    def retrieve(
        self,
        project_id: uuid.UUID,
        query: str,
        db: Session,
        top_k: int = 5,
        resource_ids: list[uuid.UUID] | None = None,
        min_score: float = 0.0,
    ) -> list[RetrievedChunk]:
        clean_query = query.strip()
        if not clean_query:
            return []

        # 1. Embed query text using active embedding provider
        provider = get_embedding_provider()
        query_vector = provider.embed_text(clean_query)

        # 2. Query scoped vector store
        chunks = vector_store.search(
            project_id=project_id,
            query_vector=query_vector,
            db=db,
            top_k=top_k,
            resource_ids=resource_ids,
            min_score=min_score,
        )

        logger.info(
            "Retrieved %d chunks for query '%s' in project %s",
            len(chunks),
            clean_query[:50],
            project_id,
        )
        return chunks


retrieval_service = RetrievalService()
