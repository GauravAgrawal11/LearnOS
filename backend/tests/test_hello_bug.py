import json
import uuid
from unittest.mock import patch, MagicMock
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.chat import chat_service
from app.providers.web_search import SearchResultItem


@pytest.mark.parametrize("greeting", [
    "hello",
    "hi",
    "hey",
    "thanks",
    "namaste",
    "ok",
])
@pytest.mark.parametrize("mode", [
    "sources_only",
    "auto",
    "sources_and_web",
    "web_only",
])
def test_greeting_routing_zero_search_and_no_evidence_chips(
    client: TestClient, db: Session, greeting: str, mode: str
):
    """
    A6 Requirement:
    'hello', 'hi', 'hey', 'thanks', 'namaste', 'ok' make zero search calls
    (vector, keyword or web) and return no evidence chips, in every mode including Sources + Web.
    """
    p = client.post("/projects", json={"name": f"Greet-{greeting}-{mode}"}).json()
    proj_id = uuid.UUID(p["id"])
    chat = chat_service.create_chat(proj_id, f"Chat-{greeting}", db)

    with patch("app.services.chat.get_web_search_provider") as mock_get_web, \
         patch("app.services.retrieval.retrieval_service.retrieve") as mock_retrieve:
        mock_provider = MagicMock()
        mock_get_web.return_value = mock_provider
        mock_retrieve.return_value = []

        events = list(chat_service.stream_chat_ndjson(
            chat_id=chat.id,
            user_content=greeting,
            mode=mode,
            resource_ids=None,
            db=db,
        ))

        meta_event = json.loads(events[0])
        assert meta_event["event"] == "meta"
        assert meta_event["data"]["grounded"] is False
        assert len(meta_event["data"]["citations"]) == 0

        # Zero web search calls
        mock_provider.search.assert_not_called()
        # Zero vector/retrieval calls
        mock_retrieve.assert_not_called()
