import re
import uuid

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.providers.embedding import get_embedding_provider
from app.repositories.vector_store import RetrievedChunk, vector_store

logger = get_logger(__name__)


def compute_keyword_overlap(query: str, content: str) -> float:
    """Computes lexical term overlap ratio between query and chunk content."""
    q_tokens = set(re.findall(r"\b\w{3,}\b", query.lower()))
    if not q_tokens:
        return 0.0
    c_tokens = set(re.findall(r"\b\w{3,}\b", content.lower()))
    common = q_tokens.intersection(c_tokens)
    return len(common) / len(q_tokens)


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
        hybrid: bool = False,
    ) -> list[RetrievedChunk]:
        clean_query = query.strip()
        if not clean_query:
            return []

        # 1. Embed query text using active embedding provider
        provider = get_embedding_provider()
        query_vector = provider.embed_text(clean_query)

        # 2. Query scoped vector store (fetch 2x candidates if hybrid reranking)
        fetch_k = top_k * 2 if hybrid else top_k
        chunks = vector_store.search(
            project_id=project_id,
            query_vector=query_vector,
            db=db,
            top_k=fetch_k,
            resource_ids=resource_ids,
            min_score=min_score,
        )

        # 3. Hybrid fusion if enabled
        if hybrid and chunks:
            for c in chunks:
                dense_score = c.score
                lex_score = compute_keyword_overlap(clean_query, c.content)
                # Weighted fusion (65% dense vector, 35% lexical keyword)
                c.score = round(0.65 * dense_score + 0.35 * lex_score, 4)

            chunks.sort(key=lambda c: c.score, reverse=True)
            chunks = chunks[:top_k]

        logger.info(
            "Retrieved %d chunks (hybrid=%s) for query '%s' in project %s",
            len(chunks),
            hybrid,
            clean_query[:50],
            project_id,
        )
        return chunks


retrieval_service = RetrievalService()
