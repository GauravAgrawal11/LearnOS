import json
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.prompts import (
    MissingPromptError,
    UnsupportedLanguageError,
    get_prompt,
)
from app.models.asset import AssetChunk, ContentAsset
from app.models.job import Job
from app.models.project import Project
from app.models.resource import Resource
from app.pipelines.chunker import chunk_spreadsheet_rows, clean_and_normalize_text
from app.pipelines.spreadsheet import parse_csv_bytes
from app.services.chat import chat_service
from app.services.deletion import deletion_engine


def test_a1_spreadsheet_parsing_and_chunking():
    # Test CSV with semicolon and BOM
    csv_bytes = "\ufeffName;Age;Role\nAda;36;Analyst\nCharles;45;Engineer\n".encode("utf-8")
    sheets = parse_csv_bytes(csv_bytes, "team.csv")
    assert len(sheets) == 1
    sheet = sheets[0]
    assert len(sheet["rows"]) == 2
    assert sheet["headers"] == ["Name", "Age", "Role"]

    chunks = chunk_spreadsheet_rows(sheet["sheet_name"], sheet["headers"], sheet["rows"])
    assert len(chunks) == 2
    assert "Ada" in chunks[0]["content"]
    assert chunks[0]["metadata_json"]["citation_label"] == "[team · row 2]"
    assert chunks[1]["metadata_json"]["citation_label"] == "[team · row 3]"


def test_a2_chunk_hygiene_and_normalization():
    dirty_text = "Hello\x00World! \uFB01nancial \u202Atest\u202C"
    cleaned = clean_and_normalize_text(dirty_text)
    assert "\x00" not in cleaned
    assert "financial" in cleaned  # NFKC decomposes ligature \uFB01 to 'fi'
    assert "\u202A" not in cleaned


def test_a3_precise_pdf_citations_locate(client: TestClient, db: Session):
    p = client.post("/projects", json={"name": "Locate Test"}).json()
    proj_id = uuid.UUID(p["id"])

    asset = ContentAsset(kind="file", external_key="hash_locate", title="paper.pdf")
    db.add(asset)
    db.commit()

    res = Resource(project_id=proj_id, asset_id=asset.id, title="paper.pdf", status="ready")
    db.add(res)
    db.commit()

    chunk = AssetChunk(
        asset_id=asset.id,
        chunk_index=0,
        modality="text",
        content="Passage on page 3",
        metadata_json={
            "page_number": 3,
            "layout_boxes": [{"x0": 50.0, "y0": 100.0, "x1": 250.0, "y1": 120.0}],
            "approximate": False,
            "citation_label": "[p.3]",
        },
    )
    db.add(chunk)
    db.commit()

    resp = client.get(f"/projects/{proj_id}/resources/{res.id}/chunks/0/locate")
    assert resp.status_code == 200
    data = resp.json()
    assert data["page"] == 3
    assert data["approximate"] is False
    assert len(data["boxes"]) == 1
    assert data["boxes"][0]["x0"] == 50.0


def test_a4_streaming_ndjson_protocol(client: TestClient, db: Session):
    p = client.post("/projects", json={"name": "Stream Test"}).json()
    proj_id = uuid.UUID(p["id"])
    chat = chat_service.create_chat(proj_id, "Stream Protocol Chat", db)

    resp = client.post(
        f"/chats/{chat.id}/messages",
        json={"content": "What is convex optimization?", "stream": True},
    )
    assert resp.status_code == 200
    assert "application/x-ndjson" in resp.headers["content-type"]

    events = [json.loads(line) for line in resp.text.strip().split("\n") if line.strip()]
    assert events[0]["event"] == "meta"
    assert "citations" in events[0]["data"]
    assert any(e["event"] in ("delta", "thinking") for e in events)
    assert events[-1]["event"] == "done"


def test_a5_persistent_memory_crud_and_search(client: TestClient, db: Session):
    p = client.post("/projects", json={"name": "Memory Project"}).json()
    proj_id = p["id"]

    # Create memory
    mem_resp = client.post(
        "/memory",
        json={"fact": "User is a physics graduate student studying quantum mechanics", "project_id": proj_id},
    )
    assert mem_resp.status_code == 201
    mem_data = mem_resp.json()
    mem_id = mem_data["id"]

    # Search memory preview
    search_resp = client.get(f"/memory?q=physics&project_id={proj_id}")
    assert search_resp.status_code == 200
    results = search_resp.json()
    assert len(results) >= 1
    assert "physics" in results[0]["fact"].lower()

    # Update memory
    patch_resp = client.patch(f"/memory/{mem_id}", json={"fact": "User is studying quantum optics"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["fact"] == "User is studying quantum optics"

    # Delete memory
    del_resp = client.delete(f"/memory/{mem_id}")
    assert del_resp.status_code == 204


def test_a6_models_discovery_and_reindex(client: TestClient, db: Session):
    # Models discovery
    m_resp = client.get("/models")
    assert m_resp.status_code == 200
    m_data = m_resp.json()
    assert "models" in m_data
    assert len(m_data["models"]) > 0
    # Check capabilities
    assert any("chat" in m["capabilities"] for m in m_data["models"])
    assert any("embedding" in m["capabilities"] for m in m_data["models"])

    # Reindex preview and execution
    p = client.post("/projects", json={"name": "Reindex Project"}).json()
    proj_id = p["id"]

    prev_resp = client.post(
        f"/projects/{proj_id}/reindex/preview",
        params={"target_embedding_model": "text-embedding-3-small", "target_chunk_size": 800},
    )
    assert prev_resp.status_code == 200
    prev_data = prev_resp.json()
    assert prev_data["will_reembed"] is True
    assert prev_data["will_rechunk"] is True

    exec_resp = client.post(
        f"/projects/{proj_id}/reindex",
        json={"confirmed": True, "target_embedding_model": "text-embedding-3-small", "target_chunk_size": 800},
    )
    assert exec_resp.status_code == 200
    assert exec_resp.json()["status"] == "queued"


def test_a7_studio_artifacts_and_planned_tiles(client: TestClient, db: Session):
    p = client.post("/projects", json={"name": "Studio Project"}).json()
    proj_id = p["id"]

    # Planned tile honesty check
    plan_resp = client.post(f"/projects/{proj_id}/studio/audio_overview")
    assert plan_resp.status_code == 200
    assert plan_resp.json()["status"] == "planned"

    # Supported studio kind: mindmap
    mindmap_resp = client.post(f"/projects/{proj_id}/studio/mindmap")
    assert mindmap_resp.status_code == 202
    data = mindmap_resp.json()
    assert data["kind"] == "mindmap"
    assert data["status"] in ("queued", "running", "succeeded")
    assert "data" in data

    # Supported studio kind: flashcards
    fc_resp = client.post(f"/projects/{proj_id}/studio/flashcards")
    assert fc_resp.status_code == 202
    assert fc_resp.json()["kind"] == "flashcards"

    # Supported studio kind: quiz
    quiz_resp = client.post(f"/projects/{proj_id}/studio/quiz")
    assert quiz_resp.status_code == 202
    assert quiz_resp.json()["kind"] == "quiz"

    # Fetch latest artifact
    get_resp = client.get(f"/projects/{proj_id}/studio/mindmap")
    assert get_resp.status_code == 200
    assert get_resp.json()["kind"] == "mindmap"


def test_a8_answer_actions_save_and_export(client: TestClient, db: Session):
    p = client.post("/projects", json={"name": "Action Project"}).json()
    proj_id = uuid.UUID(p["id"])
    chat = chat_service.create_chat(proj_id, "Action Chat", db)

    # Generate sync answer
    msg_resp = client.post(
        f"/chats/{chat.id}/messages",
        json={"content": "Explain gradient descent"},
    )
    assert msg_resp.status_code == 200
    msg_id = msg_resp.json()["id"]

    # Export message as Markdown
    exp_resp = client.get(f"/chats/{chat.id}/messages/{msg_id}/export")
    assert exp_resp.status_code == 200
    assert "text/markdown" in exp_resp.headers["content-type"]
    assert "LearnOS Exported Answer" in exp_resp.text

    # Save message as source
    save_resp = client.post(f"/chats/{chat.id}/messages/{msg_id}/save-as-source")
    assert save_resp.status_code == 201
    assert save_resp.json()["kind"] == "file"
    assert "Answer -" in save_resp.json()["title"]


def test_a9_honest_progress_and_dead_job_sweep(db: Session):
    p = Project(name="Dead Job Project")
    db.add(p)
    db.commit()

    asset = ContentAsset(kind="file", external_key="hash_dead", title="file.pdf")
    db.add(asset)
    db.commit()

    from datetime import UTC, datetime, timedelta
    stale_time = datetime.now(UTC) - timedelta(minutes=20)
    job = Job(asset_id=asset.id, stage="embed", status="running", locked_at=stale_time)
    db.add(job)
    db.commit()

    findings = deletion_engine.sweep_orphans(db, dry_run=False)
    assert findings.get("dead_jobs_marked", 0) >= 1

    db.refresh(job)
    assert job.status == "dead"
    assert "Worker abandoned job" in (job.error or "")


def test_a10_deep_health_probe(client: TestClient):
    resp = client.get("/health/deep")
    assert resp.status_code in (200, 503)
    data = resp.json()
    assert "database" in data
    assert "embedding_model" in data
    assert "vector_store" in data
    assert "status" in data["database"]
    assert "status" in data["embedding_model"]
    assert "status" in data["vector_store"]


def test_a11_language_readiness():
    # English prompt
    en_sys = get_prompt("chat_system", "en")
    assert "LearnOS" in en_sys

    # Hindi prompt
    hi_sys = get_prompt("chat_system", "hi")
    assert "LearnOS" in hi_sys
    assert "हिंदी" in hi_sys

    # Arabic prompt
    ar_sys = get_prompt("chat_system", "ar")
    assert "LearnOS" in ar_sys

    # Unsupported language must raise UnsupportedLanguageError
    with pytest.raises(UnsupportedLanguageError):
        get_prompt("chat_system", "fr")

    # Missing prompt key must raise MissingPromptError
    with pytest.raises(MissingPromptError):
        get_prompt("non_existent_key", "en")
