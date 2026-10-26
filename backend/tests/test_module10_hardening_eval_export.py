import io
import uuid
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import RateLimitExceededError
from app.core.logging import mask_sensitive_data
from app.core.rate_limit import SlidingWindowRateLimiter
from app.evaluation.citation_check import CitationSupportChecker
from app.evaluation.retrieval import RetrievalEvaluationHarness
from app.models.asset import AssetChunk, ContentAsset
from app.models.chat import Chat, Citation, Message
from app.models.memory import Memory
from app.models.note import Highlight, Note
from app.models.project import Project
from app.models.resource import Resource
from app.models.study import Flashcard, Quiz


# ---------------------------------------------------------------------------
# 1. Hardening & Rate Limiting Tests
# ---------------------------------------------------------------------------
def test_rate_limiter_enforcement() -> None:
    limiter = SlidingWindowRateLimiter()
    key = f"test_{uuid.uuid4()}"

    # First 3 requests should pass
    limiter.check(key=key, max_requests=3, window_seconds=60.0)
    limiter.check(key=key, max_requests=3, window_seconds=60.0)
    limiter.check(key=key, max_requests=3, window_seconds=60.0)

    # 4th request must raise RateLimitExceededError
    with pytest.raises(RateLimitExceededError) as exc_info:
        limiter.check(key=key, max_requests=3, window_seconds=60.0)

    assert exc_info.value.status_code == 429
    assert exc_info.value.retry_after >= 1

    # Reset clears limit
    limiter.reset()
    limiter.check(key=key, max_requests=3, window_seconds=60.0)


def test_sensitive_log_masking() -> None:
    raw_log = "User authorization: Bearer secret_token_12345, api_key=super_secret_ai_key"
    masked = mask_sensitive_data(raw_log)
    assert "secret_token_12345" not in masked
    assert "super_secret_ai_key" not in masked
    assert "***REDACTED***" in masked


def test_upload_quota_rejection(client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    # Set low quota threshold for test
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_BYTES", 100)

    proj = Project(name="Quota Test Project", status="active")
    db.add(proj)
    db.commit()
    db.refresh(proj)

    oversized_bytes = b"X" * 200
    files = {"file": ("oversized.pdf", io.BytesIO(oversized_bytes), "application/pdf")}
    resp = client.post(f"/projects/{proj.id}/resources", files=files)
    assert resp.status_code == 413
    data = resp.json()
    assert data["error"]["code"] == "PAYLOAD_TOO_LARGE"


# ---------------------------------------------------------------------------
# 2. Retrieval Evaluation Harness Tests
# ---------------------------------------------------------------------------
def test_retrieval_evaluation_harness(tmp_path: Path) -> None:
    harness = RetrievalEvaluationHarness(dataset_path="docs/eval/benchmark_dataset.json")
    items = harness.load_dataset()
    assert len(items) >= 5

    # Run evaluation on configuration
    metrics = harness.evaluate_configuration(
        config_name="Test Hybrid Config",
        chunk_size=500,
        hybrid=True,
        top_k=5,
    )
    assert metrics.recall_at_1 >= 0.0
    assert metrics.recall_at_5 >= 0.5
    assert metrics.mrr > 0.0
    assert metrics.latency_mean_ms >= 0.0
    assert metrics.total_queries == len(items)

    # Generate report
    report_file = tmp_path / "test_report.md"
    report_str = harness.generate_markdown_report([metrics], output_path=report_file)
    assert report_file.exists()
    assert "Test Hybrid Config" in report_str
    assert "Recall@1" in report_str


# ---------------------------------------------------------------------------
# 3. Citation Support & Grounding Checker Tests
# ---------------------------------------------------------------------------
def test_citation_support_checker() -> None:
    checker = CitationSupportChecker(use_llm_judge=True)

    samples = [
        {
            "answer": "The CPU traps on page fault exceptions [p.42]. In non-preemptive scheduling, a process keeps CPU until termination [p.17].",
            "chunks_by_label": {
                "[p.42]": "When a page fault occurs, the hardware traps to the kernel handler to load the page.",
                "[p.17]": "In non-preemptive scheduling, the process keeps CPU until termination or voluntary yield.",
            },
        },
        {
            "answer": "Quantum computers violate thermodynamics and generate infinite energy [p.99].",
            "chunks_by_label": {
                "[p.99]": "Thermodynamics laws are universally respected in all physical computational systems.",
            },
        },
    ]

    report = checker.evaluate_sample(samples)
    assert report.total_citations == 3
    assert report.supported_count >= 1
    assert report.unsupported_count >= 1
    assert report.results[2].support_level == "unsupported"


# ---------------------------------------------------------------------------
# 4. Project Export & Import (ZIP) Full Lifecycle Tests
# ---------------------------------------------------------------------------
def test_project_export_and_import_roundtrip(client: TestClient, db: Session) -> None:
    # 1. Create a project with rich data
    proj = Project(
        name="Module 10 Source Project",
        description="Comprehensive export testing project",
        chat_model="llama3.2:3b",
        embedding_model="BAAI/bge-m3",
        language="en",
        status="active",
    )
    db.add(proj)
    db.commit()
    db.refresh(proj)

    # Add Asset & Resource
    asset = ContentAsset(
        kind="pdf",
        external_key=f"pdf_{uuid.uuid4()}",
        title="Operating Systems Notes",
        text_status="ready",
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)

    res = Resource(
        project_id=proj.id,
        asset_id=asset.id,
        title="OS Chapter 1",
        status="ready",
    )
    db.add(res)

    chunk = AssetChunk(
        asset_id=asset.id,
        chunk_index=0,
        modality="text",
        content="Virtual memory creates an illusion of contiguous physical memory.",
        metadata_json={"page_number": 1, "citation_label": "[p.1]"},
        embedding=[0.1] * 1024,
    )
    db.add(chunk)

    # Add Note & Highlight
    note = Note(
        project_id=proj.id,
        title="Virtual Memory Summary",
        content="# Virtual Memory Notes\nPaging allows non-contiguous allocation.",
    )
    db.add(note)
    db.commit()
    db.refresh(note)

    hl = Highlight(
        note_id=note.id,
        resource_id=res.id,
        text="Virtual memory creates an illusion",
        anchor_data={"color": "#FFE066", "page_number": 1},
    )
    db.add(hl)

    # Add Flashcard & Quiz
    fc = Flashcard(
        project_id=proj.id,
        front="What is demand paging?",
        back="Pages are loaded into RAM only when referenced.",
    )
    db.add(fc)

    quiz = Quiz(
        project_id=proj.id,
        title="Memory Quiz",
    )
    db.add(quiz)

    # Add Chat & Message
    chat = Chat(project_id=proj.id, title="OS Study Chat")
    db.add(chat)
    db.commit()
    db.refresh(chat)

    msg = Message(chat_id=chat.id, role="assistant", content="Virtual memory isolates address spaces [p.1].")
    db.add(msg)
    db.commit()
    db.refresh(msg)

    cit = Citation(message_id=msg.id, label="[p.1]", source_type="page", page_number=1)
    db.add(cit)

    # Add Memory
    mem = Memory(project_id=proj.id, fact="User prefers detailed algorithmic explanations.")
    db.add(mem)
    db.commit()

    # 2. Export Project via API
    export_resp = client.get(f"/projects/{proj.id}/export")
    assert export_resp.status_code == 200
    assert export_resp.headers["content-type"] == "application/zip"
    zip_bytes = export_resp.content

    # Validate ZIP Structure
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        names = zf.namelist()
        assert "project.json" in names
        assert "manifest.json" in names
        assert any(n.startswith("notes/") and n.endswith(".md") for n in names)

    # 3. Import Project via API
    files = {"file": ("exported_project.zip", io.BytesIO(zip_bytes), "application/zip")}
    data = {"target_name": "Restored OS Project"}

    import_resp = client.post("/projects/import", files=files, data=data)
    assert import_resp.status_code == 201
    import_data = import_resp.json()

    assert import_data["status"] == "success"
    assert import_data["project_name"] == "Restored OS Project"
    assert import_data["counts"]["resources"] == 1
    assert import_data["counts"]["notes"] == 1
    assert import_data["counts"]["flashcards"] == 1
    assert import_data["counts"]["quizzes"] == 1
    assert import_data["counts"]["chats"] == 1
    assert import_data["counts"]["messages"] == 1
    assert import_data["counts"]["memories"] == 1

    restored_id = uuid.UUID(import_data["project_id"])
    restored_proj = db.get(Project, restored_id)
    assert restored_proj is not None
    assert restored_proj.name == "Restored OS Project"
    assert restored_proj.chat_model == "llama3.2:3b"

    # Verify restored notes
    restored_notes = db.execute(select(Note).where(Note.project_id == restored_id)).scalars().all()
    assert len(restored_notes) == 1
    assert "Paging allows non-contiguous allocation" in restored_notes[0].content
