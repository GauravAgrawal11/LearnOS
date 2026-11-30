import json
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.asset import AssetChunk, ContentAsset
from app.models.chat import Citation
from app.models.resource import Resource
from app.models.web_search import WebSearchRun
from app.providers.embedding import get_embedding_provider
from app.services.chat import chat_service


def test_chat_crud_lifecycle(client: TestClient):
    # 1. Create project
    p = client.post("/projects", json={"name": "Chat Project"}).json()
    proj_id = p["id"]

    # 2. Create chat
    create_res = client.post(f"/projects/{proj_id}/chats", json={"title": "Lecture Q&A"})
    assert create_res.status_code == 201
    chat_data = create_res.json()
    chat_id = chat_data["id"]
    assert chat_data["title"] == "Lecture Q&A"
    assert chat_data["message_count"] == 0

    # 3. List chats
    list_res = client.get(f"/projects/{proj_id}/chats")
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1

    # 4. Get chat details
    get_res = client.get(f"/chats/{chat_id}")
    assert get_res.status_code == 200
    assert get_res.json()["id"] == chat_id
    assert get_res.json()["messages"] == []

    # 5. Delete chat
    del_res = client.delete(f"/chats/{chat_id}")
    assert del_res.status_code == 204

    # 6. Verify 404
    assert client.get(f"/chats/{chat_id}").status_code == 404


def test_chat_grounded_answer_and_citations(client: TestClient, db: Session):
    """
    Assistant answers strictly grounded in retrieved chunks,
    creating verified Citation rows in DB.
    """
    from unittest.mock import patch

    from app.providers.llm import MockLLMProvider

    provider = get_embedding_provider()

    # 1. Create project
    p = client.post("/projects", json={"name": "Grounded AI"}).json()
    proj_id = uuid.UUID(p["id"])

    # 2. Add resource and chunk with citation label
    asset = ContentAsset(kind="file", external_key="hash_opt", title="Optimization Book")
    db.add(asset)
    db.commit()

    chunk = AssetChunk(
        asset_id=asset.id,
        modality="text",
        chunk_index=0,
        content="Stochastic Gradient Descent computes gradient estimates on minibatches.",
        embedding=provider.embed_text("Stochastic Gradient Descent computes gradient estimates on minibatches."),
        metadata_json={"page_number": 14, "citation_label": "[p.14]"},
    )
    res = Resource(project_id=proj_id, asset_id=asset.id, title="Optimization PDF", status="ready")
    db.add_all([chunk, res])
    db.commit()

    # 3. Create chat
    chat = chat_service.create_chat(proj_id, "Optimization Chat", db)

    # 4. Post question with deterministic grounded mock response citing [1]
    mock_llm = MockLLMProvider("Stochastic Gradient Descent computes gradient estimates on minibatches [1].")
    with patch("app.services.chat.get_llm_provider", return_value=mock_llm):
        msg_res = client.post(
            f"/chats/{chat.id}/messages",
            json={"content": "How does SGD compute gradients?", "mode": "sources_only"},
        )
    assert msg_res.status_code == 200
    ans_data = msg_res.json()
    assert ans_data["role"] == "assistant"
    assert len(ans_data["citations"]) >= 1
    assert ans_data["citations"][0]["label"] == "[1] [p.14]"
    assert ans_data["citations"][0]["page_number"] == 14

    # Verify DB citations
    citations_in_db = db.query(Citation).filter(Citation.message_id == uuid.UUID(ans_data["id"])).all()
    assert len(citations_in_db) >= 1
    assert citations_in_db[0].chunk_id == chunk.id


def test_chat_web_search_mode_integration(client: TestClient, db: Session):
    """When web search mode is enabled, creates WebSearchRun records."""
    from unittest.mock import patch

    from app.providers.web_search import MockWebSearchProvider

    old_enabled = settings.WEB_SEARCH_ENABLED
    settings.WEB_SEARCH_ENABLED = True
    try:
        p = client.post("/projects", json={"name": "Web Chat Project"}).json()
        proj_id = uuid.UUID(p["id"])

        chat = chat_service.create_chat(proj_id, "Web Query Chat", db)

        with patch("app.services.chat.get_web_search_provider", return_value=MockWebSearchProvider()):
            res = client.post(
                f"/chats/{chat.id}/messages",
                json={"content": "What are transformer models?", "mode": "sources_and_web"},
            )
            assert res.status_code == 200

        # Verify WebSearchRun and WebSearchResult exist in DB
        runs = db.query(WebSearchRun).filter(WebSearchRun.chat_id == chat.id).all()
        assert len(runs) >= 1
        assert runs[0].query == "What are transformer models?"
        assert len(runs[0].results) >= 1
    finally:
        settings.WEB_SEARCH_ENABLED = old_enabled


def test_chat_streaming_ndjson_endpoint(client: TestClient, db: Session):
    """POST /chats/{id}/messages with stream=True returns application/x-ndjson events (A4)."""
    p = client.post("/projects", json={"name": "Streaming Project"}).json()
    proj_id = uuid.UUID(p["id"])
    chat = chat_service.create_chat(proj_id, "Stream Chat", db)

    res = client.post(
        f"/chats/{chat.id}/messages",
        json={"content": "Hello stream test", "stream": True},
    )
    assert res.status_code == 200
    assert "application/x-ndjson" in res.headers["content-type"]
    lines = [json.loads(line) for line in res.text.strip().split("\n") if line.strip()]
    assert any(line.get("event") == "meta" for line in lines)
    assert any(line.get("event") in ("delta", "done") for line in lines)
