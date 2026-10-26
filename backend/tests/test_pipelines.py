from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.asset import AssetChunk, ContentAsset
from app.models.job import Job
from app.models.project import Project
from app.models.resource import Resource
from app.pipelines.chunker import (
    chunk_pdf_pages,
    chunk_web_content,
    chunk_youtube_transcript,
    format_timestamp,
)
from app.pipelines.executor import pipeline_executor
from app.pipelines.indexer import index_chunks


def test_format_timestamp():
    assert format_timestamp(45) == "00:45"
    assert format_timestamp(125) == "02:05"
    assert format_timestamp(3665) == "01:01:05"


def test_chunk_youtube_transcript():
    segments = [
        {"start": 0.0, "duration": 5.0, "text": "Welcome to the introduction to machine learning."},
        {"start": 5.0, "duration": 10.0, "text": "Today we will cover supervised learning and neural networks."},
        {"start": 15.0, "duration": 8.0, "text": "Let us examine cost functions and loss minimization."},
    ]
    chunks = chunk_youtube_transcript(segments, target_words=10)
    assert len(chunks) >= 1
    for c in chunks:
        assert c["modality"] == "transcript"
        assert "[▶️ " in c["metadata_json"]["citation_label"]
        assert "start_time" in c["metadata_json"]


def test_chunk_pdf_pages():
    pages = [
        {"page_number": 1, "text": "Chapter 1: Foundational Mathematics for AI and Optimization."},
        {"page_number": 2, "text": "Chapter 2: Backpropagation algorithm and matrix calculus."},
    ]
    chunks = chunk_pdf_pages(pages, target_words=20)
    assert len(chunks) == 2
    assert chunks[0]["metadata_json"]["page_number"] == 1
    assert chunks[0]["metadata_json"]["citation_label"] == "[p.1]"
    assert chunks[1]["metadata_json"]["page_number"] == 2
    assert chunks[1]["metadata_json"]["citation_label"] == "[p.2]"


def test_chunk_web_content():
    web_data = {
        "title": "Introduction to Linear Models",
        "url": "https://example.com/linear-models",
        "paragraphs": [
            "Linear models form the foundation of statistical learning theory.",
            "Ordinary least squares minimizes the residual sum of squares between targets and predictions.",
        ],
    }
    chunks = chunk_web_content(web_data, target_words=15)
    assert len(chunks) >= 1
    for c in chunks:
        assert c["modality"] == "web"
        assert c["metadata_json"]["url"] == "https://example.com/linear-models"
        assert "Introduction to Linear Models" in c["metadata_json"]["citation_label"]


def test_index_chunks_idempotency(db: Session):
    asset = ContentAsset(kind="web", external_key="http://test.com/chunk-test", title="Test")
    db.add(asset)
    db.commit()

    raw_chunks = [
        {"chunk_index": 0, "modality": "text", "content": "Chunk zero content", "metadata_json": {"idx": 0}},
        {"chunk_index": 1, "modality": "text", "content": "Chunk one content", "metadata_json": {"idx": 1}},
    ]

    # First index
    count1 = index_chunks(asset.id, raw_chunks, db)
    assert count1 == 2

    # Second index with same keys updates rather than duplicates
    count2 = index_chunks(asset.id, raw_chunks, db)
    assert count2 == 2

    # Total rows in asset_chunks is still 2
    all_chunks = db.execute(select(AssetChunk).where(AssetChunk.asset_id == asset.id)).scalars().all()
    assert len(all_chunks) == 2


def test_pipeline_executor_web_end_to_end(db: Session):
    """Pipeline executor processes web metadata stage, enqueues text, and finishes ready."""
    project = Project(name="Web Pipeline Project")
    db.add(project)
    db.commit()

    asset = ContentAsset(
        kind="web",
        external_key="https://example.com/pipeline-doc",
        title="Web Doc",
    )
    db.add(asset)
    db.commit()

    resource = Resource(project_id=project.id, asset_id=asset.id, title="Web Doc Resource", status="pending")
    db.add(resource)
    db.commit()

    job1 = Job(asset_id=asset.id, stage="metadata", status="running")
    db.add(job1)
    db.commit()

    # 1. Execute metadata stage
    pipeline_executor.execute_stage(job1, db)
    assert asset.metadata_status == "ready"

    # Verify text stage job was enqueued
    text_job = db.execute(select(Job).where(Job.asset_id == asset.id, Job.stage == "text")).scalar_one_or_none()
    assert text_job is not None

    # 2. Execute text stage with mock safe_request
    mock_html = "<html><head><title>Linear Algebra Guide</title></head><body><h1>Linear Algebra</h1><p>Vectors and matrices are core mathematical objects used in ML.</p></body></html>"

    with patch("app.pipelines.web.safe_fetch_url", return_value=(200, {}, mock_html.encode("utf-8"))):
        pipeline_executor.execute_stage(text_job, db)

    db.refresh(asset)
    db.refresh(resource)
    assert asset.text_status == "ready"
    assert asset.index_status == "ready"
    assert resource.status == "ready"

    # Verify chunks exist in DB
    chunks = db.execute(select(AssetChunk).where(AssetChunk.asset_id == asset.id)).scalars().all()
    assert len(chunks) >= 1
    assert any("Vectors and matrices" in c.content for c in chunks)


def test_pipeline_executor_pdf_file(db: Session, temp_data_dir: Path):
    """Pipeline executor processes local PDF file, extracts pages, chunks, and marks ready."""
    import pypdf

    # Create a small valid PDF file
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=100, height=100)
    pdf_file = temp_data_dir / "test_lecture.pdf"
    with open(pdf_file, "wb") as f:
        writer.write(f)

    project = Project(name="PDF Pipeline Project")
    db.add(project)
    db.commit()

    rel_path = pdf_file.relative_to(temp_data_dir).as_posix()
    asset = ContentAsset(kind="file", external_key="hash_pdf", title="test_lecture.pdf", file_path=rel_path)
    db.add(asset)
    db.commit()

    resource = Resource(project_id=project.id, asset_id=asset.id, title="PDF Resource", status="pending")
    db.add(resource)
    db.commit()

    job = Job(asset_id=asset.id, stage="text", status="running")
    db.add(job)
    db.commit()

    # Mock extract_pdf_pages to return deterministic test text
    mock_pages = [
        {"page_number": 1, "text": "Page 1: Introduction to convex optimization.", "char_count": 40},
        {"page_number": 2, "text": "Page 2: Karush-Kuhn-Tucker (KKT) conditions and duality.", "char_count": 52},
    ]

    with patch("app.pipelines.executor.extract_pdf_pages", return_value=mock_pages):
        pipeline_executor.execute_stage(job, db)

    db.refresh(asset)
    db.refresh(resource)
    assert asset.text_status == "ready"
    assert asset.index_status == "ready"
    assert resource.status == "ready"

    chunks = db.execute(select(AssetChunk).where(AssetChunk.asset_id == asset.id)).scalars().all()
    assert len(chunks) == 2
    assert chunks[0].metadata_json is not None
    assert chunks[0].metadata_json["citation_label"] == "[p.1]"
    assert chunks[1].metadata_json is not None
    assert chunks[1].metadata_json["citation_label"] == "[p.2]"


def test_pipeline_executor_youtube_missing_captions_error(db: Session):
    """When a YouTube video has no captions, reports clear error and marks failed."""
    project = Project(name="YouTube Pipeline Project")
    db.add(project)
    db.commit()

    asset = ContentAsset(kind="youtube", external_key="nocaptions12", title="No Captions Video")
    db.add(asset)
    db.commit()

    resource = Resource(project_id=project.id, asset_id=asset.id, title="No Captions", status="pending")
    db.add(resource)
    db.commit()

    job = Job(asset_id=asset.id, stage="text", status="running")
    db.add(job)
    db.commit()

    with patch(
        "app.pipelines.executor.extract_youtube_transcript",
        side_effect=RuntimeError("No captions available for this YouTube video."),
    ):
        with pytest.raises(RuntimeError):
            pipeline_executor.execute_stage(job, db)

    db.refresh(asset)
    db.refresh(resource)
    assert asset.text_status == "failed"
    assert asset.index_status == "failed"
    assert resource.status == "failed"
    assert asset.error is not None
    assert "No captions available" in asset.error["error"]
