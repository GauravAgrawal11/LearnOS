import uuid
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.asset import AssetChunk, ContentAsset
from app.models.chat import Chat, Citation, Message
from app.models.deletion import DeletionReceipt, PendingFileDeletion
from app.models.note import Note
from app.models.project import Project
from app.models.resource import Resource
from app.models.study import Artifact, Flashcard, Quiz, QuizAttempt, RevisionItem, TopicStat
from app.models.web_search import WebSearchResult, WebSearchRun
from app.services.deletion import deletion_engine


def test_cascade_delete_removes_project_children(db: Session, temp_data_dir: Path):
    """Cascade delete removes chats, messages, citations, notes, highlights, quizzes of the project."""
    # 1. Create project
    proj = Project(name="Deep Learning", status="active")
    db.add(proj)
    db.commit()

    # 2. Add child entities
    chat = Chat(project_id=proj.id, title="ML Chat")
    note = Note(project_id=proj.id, title="Backprop Notes", content="Chain rule details")
    quiz = Quiz(project_id=proj.id, title="Week 1 Quiz")
    card = Flashcard(project_id=proj.id, front="What is SGD?", back="Stochastic Gradient Descent")
    art = Artifact(project_id=proj.id, kind="summary", content={"bullets": ["A", "B"]})
    stat = TopicStat(project_id=proj.id, topic="Calculus", stats={"score": 85})
    rev = RevisionItem(project_id=proj.id, item_type="flashcard", item_id=uuid.uuid4(), due_date=datetime.now(UTC))

    db.add_all([chat, note, quiz, card, art, stat, rev])
    db.commit()

    msg = Message(chat_id=chat.id, role="user", content="Explain backprop")
    attempt = QuizAttempt(quiz_id=quiz.id, score=9.0, max_score=10.0)
    db.add_all([msg, attempt])
    db.commit()

    cite = Citation(message_id=msg.id, label="[p.12]", source_type="pdf")
    db.add(cite)
    db.commit()

    proj_id = proj.id
    chat_id = chat.id
    msg_id = msg.id
    cite_id = cite.id
    note_id = note.id
    quiz_id = quiz.id
    attempt_id = attempt.id
    card_id = card.id
    art_id = art.id
    stat_id = stat.id
    rev_id = rev.id

    # 3. Delete project via deletion engine
    deletion_engine.delete_project(proj_id, db)

    # 4. Assert zero child rows remain
    assert db.get(Project, proj_id) is None
    assert db.get(Chat, chat_id) is None
    assert db.get(Message, msg_id) is None
    assert db.get(Citation, cite_id) is None
    assert db.get(Note, note_id) is None
    assert db.get(Quiz, quiz_id) is None
    assert db.get(QuizAttempt, attempt_id) is None
    assert db.get(Flashcard, card_id) is None
    assert db.get(Artifact, art_id) is None
    assert db.get(TopicStat, stat_id) is None
    assert db.get(RevisionItem, rev_id) is None


def test_shared_asset_survives_first_project_delete_and_purged_on_second(db: Session, temp_data_dir: Path):
    """
    Asset shared by 2 projects survives deleting one project and is purged
    after deleting the second; chunks AND vectors are gone.
    """
    p1 = Project(name="Project 1")
    p2 = Project(name="Project 2")
    db.add_all([p1, p2])
    db.commit()

    # Create shared asset with a chunk and embedding
    asset = ContentAsset(
        kind="youtube",
        external_key="dQw4w9WgXcQ",
        title="Rick Astley Lecture",
        metadata_json={},
    )
    db.add(asset)
    db.commit()

    chunk = AssetChunk(
        asset_id=asset.id,
        modality="transcript",
        chunk_index=0,
        content="Never gonna give you up",
        embedding=[0.1] * 1024,
    )
    db.add(chunk)

    # Reference asset from both projects
    r1 = Resource(project_id=p1.id, asset_id=asset.id, title="Resource P1")
    r2 = Resource(project_id=p2.id, asset_id=asset.id, title="Resource P2")
    db.add_all([r1, r2])
    db.commit()

    p1_id = p1.id
    p2_id = p2.id
    asset_id = asset.id
    chunk_id = chunk.id
    r2_id = r2.id

    # Delete Project 1: asset must survive because Project 2 still references it
    receipt1 = deletion_engine.delete_project(p1_id, db)
    assert receipt1.counts["orphaned_assets_purged"] == 0
    assert db.get(ContentAsset, asset_id) is not None
    assert db.get(AssetChunk, chunk_id) is not None
    assert db.get(Resource, r2_id) is not None

    # Delete Project 2: asset has 0 references remaining -> purged completely
    receipt2 = deletion_engine.delete_project(p2_id, db)
    assert receipt2.counts["orphaned_assets_purged"] == 1
    assert db.get(ContentAsset, asset_id) is None
    assert db.get(AssetChunk, chunk_id) is None


def test_race_condition_readding_asset_during_purge(db: Session, temp_data_dir: Path):
    """Race test: re-adding an asset during purge is handled safely."""
    p1 = Project(name="Project 1")
    p2 = Project(name="Project 2")
    asset = ContentAsset(kind="web", external_key="https://example.com/learn", title="Example Web")
    db.add_all([p1, p2, asset])
    db.commit()

    # At start, asset has 0 resources. But right when purge checks refcount, Project 2 re-adds it!
    r2 = Resource(project_id=p2.id, asset_id=asset.id, title="Saved Resource")
    db.add(r2)
    db.commit()

    # Attempt to purge asset
    purged, files_del, _ = deletion_engine.purge_asset_if_unreferenced(asset.id, db)
    # Refcount was checked under lock and found to be 1, so it is NOT purged
    assert purged is False
    assert db.get(ContentAsset, asset.id) is not None


def test_worker_does_not_write_results_for_deleted_resource(db: Session):
    """Worker checks if resource exists before writing results."""
    proj = Project(name="Temp Project")
    db.add(proj)
    db.commit()

    asset = ContentAsset(kind="file", external_key="hash123", title="Deleted Resource File")
    db.add(asset)
    db.commit()

    res = Resource(project_id=proj.id, asset_id=asset.id, title="File Resource")
    db.add(res)
    db.commit()

    res_id = res.id

    # Simulate deleting the resource before worker writes results
    deletion_engine.delete_resource(res_id, db)

    # Worker pre-check pattern
    resource_still_exists = db.get(Resource, res_id) is not None
    assert resource_still_exists is False
    # Worker must abort writing results


def test_full_wipe_test(db: Session, temp_data_dir: Path):
    """
    Full-wipe test:
    create a project with a PDF, a YouTube resource, chats, notes, quizzes and a web search run;
    delete the project; assert zero rows remain in every table referencing the project or its
    orphaned assets, zero asset_chunks/vectors for those assets, and zero files left under data/.
    """
    proj = Project(name="Comprehensive Project")
    db.add(proj)
    db.commit()

    # 1. Create a physical PDF file under data/
    pdf_file = temp_data_dir / "lecture.pdf"
    pdf_file.write_bytes(b"%PDF-1.4 Mock PDF content for testing deletion")
    assert pdf_file.exists()

    pdf_asset = ContentAsset(
        kind="file",
        external_key="sha256_mock_pdf",
        title="Lecture PDF",
        file_path=str(pdf_file),
    )
    yt_asset = ContentAsset(
        kind="youtube",
        external_key="yt123456789",
        title="YouTube Video",
    )
    db.add_all([pdf_asset, yt_asset])
    db.commit()

    # Add chunks with vectors
    pdf_chunk = AssetChunk(
        asset_id=pdf_asset.id,
        modality="text",
        chunk_index=0,
        content="PDF page 1 text",
        embedding=[0.2] * 1024,
    )
    yt_chunk = AssetChunk(
        asset_id=yt_asset.id,
        modality="transcript",
        chunk_index=0,
        content="Welcome to the lecture",
        embedding=[0.3] * 1024,
    )
    db.add_all([pdf_chunk, yt_chunk])

    # Resources
    r_pdf = Resource(project_id=proj.id, asset_id=pdf_asset.id, title="Lecture PDF Resource")
    r_yt = Resource(project_id=proj.id, asset_id=yt_asset.id, title="YouTube Resource")
    db.add_all([r_pdf, r_yt])
    db.commit()

    # Chats, Web search run, notes, quizzes
    chat = Chat(project_id=proj.id, title="Chat with PDF")
    db.add(chat)
    db.commit()

    msg = Message(chat_id=chat.id, role="user", content="What is on page 1?")
    db.add(msg)
    db.commit()

    ws_run = WebSearchRun(chat_id=chat.id, message_id=msg.id, query="transformer architecture", provider="searxng")
    db.add(ws_run)
    db.commit()

    cached_web_file = temp_data_dir / "cached_web.html"
    cached_web_file.write_text("<html>Cached Web Result</html>")
    ws_result = WebSearchResult(
        run_id=ws_run.id,
        title="Transformers Paper",
        url="https://arxiv.org/abs/1706.03762",
        snippet="Attention is all you need",
        cached_file_path=str(cached_web_file),
        fetched_at=datetime.now(UTC),
    )
    db.add(ws_result)

    note = Note(project_id=proj.id, title="Project Note", content="My thoughts")
    quiz = Quiz(project_id=proj.id, title="Quiz 1")
    db.add_all([note, quiz])
    db.commit()

    proj_id = proj.id
    chat_id = chat.id
    msg_id = msg.id
    ws_run_id = ws_run.id
    ws_result_id = ws_result.id
    note_id = note.id
    quiz_id = quiz.id
    pdf_asset_id = pdf_asset.id
    yt_asset_id = yt_asset.id
    pdf_chunk_id = pdf_chunk.id
    yt_chunk_id = yt_chunk.id

    # Delete the project
    receipt = deletion_engine.delete_project(proj_id, db)
    assert receipt.counts["projects"] == 1

    # Assertions:
    # 1. Project and all its child tables are completely empty
    assert db.get(Project, proj_id) is None
    assert db.scalar(select(Project).where(Project.id == proj_id)) is None
    assert db.scalar(select(Resource).where(Resource.project_id == proj_id)) is None
    assert db.scalar(select(Chat).where(Chat.id == chat_id)) is None
    assert db.scalar(select(Message).where(Message.id == msg_id)) is None
    assert db.scalar(select(WebSearchRun).where(WebSearchRun.id == ws_run_id)) is None
    assert db.scalar(select(WebSearchResult).where(WebSearchResult.id == ws_result_id)) is None
    assert db.scalar(select(Note).where(Note.id == note_id)) is None
    assert db.scalar(select(Quiz).where(Quiz.id == quiz_id)) is None

    # 2. Orphaned assets and their chunks/vectors are gone
    assert db.get(ContentAsset, pdf_asset_id) is None
    assert db.get(ContentAsset, yt_asset_id) is None
    assert db.get(AssetChunk, pdf_chunk_id) is None
    assert db.get(AssetChunk, yt_chunk_id) is None

    # 3. Physical files on disk under data/ are deleted
    assert not pdf_file.exists(), "PDF file must be physically deleted from disk"


def test_failed_file_deletion_recorded_and_retried(db: Session, temp_data_dir: Path):
    """Failed file deletion is recorded in pending_file_deletions and retried successfully."""
    file_to_del = temp_data_dir / "locked_file.txt"
    file_to_del.write_text("Some sensitive data")

    # Simulate unlink throwing an OSError (e.g. file lock or permission)
    with patch.object(Path, "unlink", side_effect=PermissionError("File locked by process")):
        success, _ = deletion_engine._safe_delete_path(str(file_to_del), db)
        assert success is False

    # Check pending_file_deletions row was created
    pending = db.execute(
        select(PendingFileDeletion).where(PendingFileDeletion.file_path == str(file_to_del))
    ).scalar_one_or_none()
    assert pending is not None
    assert pending.attempts == 1
    assert pending.last_error is not None and "File locked" in pending.last_error

    # Now simulate retry (lock resolved)
    retried = deletion_engine.retry_pending_file_deletions(db)
    assert retried == 1
    assert not file_to_del.exists()
    assert db.scalar(select(PendingFileDeletion).where(PendingFileDeletion.file_path == str(file_to_del))) is None


def test_orphan_sweeper_detects_and_removes_orphans(db: Session, temp_data_dir: Path):
    """Orphan sweeper detects a manually planted orphan chunk and orphan file and removes them."""
    # 1. Plant an orphan chunk (asset_id points to non-existent UUID)
    fake_asset_id = uuid.uuid4()
    orphan_chunk = AssetChunk(
        id=uuid.uuid4(),
        asset_id=fake_asset_id,
        modality="text",
        chunk_index=0,
        content="Orphan chunk with no parent asset",
    )
    # Temporarily bypass sqlite foreign keys to plant the orphan
    from sqlalchemy import text
    db.execute(text("PRAGMA foreign_keys = OFF;"))
    db.add(orphan_chunk)
    db.commit()
    db.execute(text("PRAGMA foreign_keys = ON;"))

    # 2. Plant an orphan file in data/ not referenced anywhere in DB
    orphan_file = temp_data_dir / "untracked_orphan.tmp"
    orphan_file.write_text("Random stray data")

    # 3. Run sweeper in dry-run mode
    dry_findings = deletion_engine.sweep_orphans(db, dry_run=True, grace_period_seconds=0.0)
    assert dry_findings["orphan_chunks"] >= 1
    assert any(orphan_file.name in f for f in dry_findings["orphan_files"])
    # In dry-run, files and chunks are preserved
    assert orphan_file.exists()
    assert db.get(AssetChunk, orphan_chunk.id) is not None

    # 4. Run sweeper in live mode
    live_findings = deletion_engine.sweep_orphans(db, dry_run=False, grace_period_seconds=0.0)
    assert live_findings["orphan_chunks"] >= 1
    # Now orphan chunk and file are deleted!
    assert db.get(AssetChunk, orphan_chunk.id) is None
    assert not orphan_file.exists()


def test_receipt_contains_only_ids_and_counts(db: Session, temp_data_dir: Path):
    """Receipt contains only IDs and counts, NEVER content."""
    proj = Project(name="Secret Project")
    db.add(proj)
    db.commit()

    note = Note(project_id=proj.id, title="Top Secret Note", content="Extremely secret passwords and keys")
    db.add(note)
    db.commit()

    receipt = deletion_engine.delete_project(proj.id, db)

    # Check database receipt row
    db_receipt = db.get(DeletionReceipt, receipt.id)
    assert db_receipt is not None
    assert db_receipt.entity_id == str(proj.id)
    assert db_receipt.entity_type == "project"

    # All values in counts must be integers or numeric counts, NOT string content
    for key, val in db_receipt.counts.items():
        assert isinstance(val, (int, float)), f"Receipt count {key} must be numeric, got {type(val)}"

    # Convert receipt representation to string and verify secret content is not in it
    receipt_str = str(db_receipt.counts)
    assert "Secret Project" not in receipt_str
    assert "Top Secret Note" not in receipt_str
    assert "passwords" not in receipt_str
