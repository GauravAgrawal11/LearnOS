from pathlib import Path

import cv2
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.asset import AssetChunk, ContentAsset
from app.models.project import Project
from app.models.resource import Resource
from app.pipelines.visual import (
    compute_edge_density,
    extract_keyframes_from_video,
    is_diagram_or_code_frame,
    process_visual_pipeline,
)
from app.providers.vision import get_vision_provider
from app.services.deletion import deletion_engine


def test_edge_density_computation():
    # Blank image should have 0 edge density
    blank = np.zeros((100, 100), dtype=np.uint8)
    assert compute_edge_density(blank) == 0.0

    # Image with sharp geometric shapes should have non-zero edge density
    shapes = np.zeros((100, 100), dtype=np.uint8)
    cv2.rectangle(shapes, (10, 10), (90, 90), 255, 2)
    cv2.circle(shapes, (50, 50), 20, 255, 2)
    density = compute_edge_density(shapes)
    assert density > 0.01


def test_diagram_or_code_heuristics():
    # Math equation heuristic
    is_diag, cat = is_diagram_or_code_frame("Loss = \\frac{1}{N} \\sum (y - \\hat{y})^2", 0.02)
    assert is_diag is True
    assert cat == "equation_or_code"

    # Python code heuristic
    is_diag, cat = is_diagram_or_code_frame("def train_epoch(model, dataloader):", 0.01)
    assert is_diag is True
    assert cat == "equation_or_code"

    # Low text but high edge density (chart / diagram)
    is_diag, cat = is_diagram_or_code_frame("Figure 1", 0.12)
    assert is_diag is True
    assert cat == "diagram_or_chart"

    # Normal slide text
    is_diag, cat = is_diagram_or_code_frame("Introduction to Computer Science and History", 0.02)
    assert is_diag is False
    assert cat == "text_slide"


def test_vision_provider_dispatch():
    provider = get_vision_provider()
    desc = provider.describe_frame(b"dummy_image_data")
    assert isinstance(desc, str)
    assert len(desc) > 0


def test_keyframe_extraction_and_deduplication(tmp_path: Path):
    video_file = tmp_path / "test_lecture.mp4"
    frames_dir = tmp_path / "frames"

    # Generate a small 3-second synthetic video with 2 slide changes
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")  # type: ignore[attr-defined]
    fps = 10.0
    writer = cv2.VideoWriter(str(video_file), fourcc, fps, (320, 240))

    # Slide 1 (first 15 frames: black background with white text)
    frame1 = np.zeros((240, 320, 3), dtype=np.uint8)
    cv2.putText(frame1, "Slide 1: Overview", (20, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    for _ in range(15):
        writer.write(frame1)

    # Slide 2 (next 15 frames: white background with red rectangle diagram)
    frame2 = np.full((240, 320, 3), 255, dtype=np.uint8)
    cv2.rectangle(frame2, (50, 50), (200, 180), (0, 0, 255), -1)
    for _ in range(15):
        writer.write(frame2)

    writer.release()

    keyframes = extract_keyframes_from_video(
        video_path=video_file,
        frames_dir=frames_dir,
        max_frames=10,
        diff_threshold=15.0,
    )

    # Should detect the initial slide and the transition slide
    assert len(keyframes) >= 2
    for kf in keyframes:
        saved_file = settings.DATA_DIR / kf["frame_path"]
        assert saved_file.exists()


def test_visual_pipeline_integration_and_deletion(db: Session, tmp_path: Path):
    # Setup test project and video asset
    project = Project(name="Visual Lecture Project")
    db.add(project)
    db.commit()

    asset_dir = settings.DATA_DIR / "test_video_asset"
    asset_dir.mkdir(parents=True, exist_ok=True)
    video_file = asset_dir / "lecture.mp4"

    # Create synthetic video
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")  # type: ignore[attr-defined]
    writer = cv2.VideoWriter(str(video_file), fourcc, 5.0, (160, 120))
    f = np.zeros((120, 160, 3), dtype=np.uint8)
    cv2.putText(f, "Neural Networks", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
    for _ in range(10):
        writer.write(f)
    writer.release()

    rel_path = video_file.relative_to(settings.DATA_DIR).as_posix()
    asset = ContentAsset(
        kind="file",
        external_key="hash_visual_test",
        title="lecture.mp4",
        file_path=rel_path,
        text_status="ready",
        visual_status="pending",
    )
    db.add(asset)
    db.commit()

    resource = Resource(project_id=project.id, asset_id=asset.id, title="lecture.mp4", status="ready")
    db.add(resource)
    db.commit()

    # Add a mock transcript chunk to test nearest transcript linking
    transcript_chunk = AssetChunk(
        asset_id=asset.id,
        chunk_index=0,
        modality="transcript",
        content="Welcome to our lecture on neural network architectures.",
        start_time=1.0,
        end_time=3.0,
        metadata_json={"citation_label": "[▶ 00:01]"},
    )
    db.add(transcript_chunk)
    db.commit()

    # Execute visual pipeline
    chunks = process_visual_pipeline(asset, db)

    db.refresh(asset)
    assert asset.visual_status == "ready"
    assert len(chunks) > 0

    # Verify modality and nearest transcript chunk linking
    modalities = {c["modality"] for c in chunks}
    assert "ocr" in modalities or "visual" in modalities

    for c in chunks:
        meta = c["metadata_json"]
        assert "nearest_transcript_chunk_id" in meta
        assert meta["nearest_transcript_chunk_id"] == str(transcript_chunk.id)
        assert meta["citation_label"].startswith("[Slide ▶") or meta["citation_label"].startswith("[Visual ▶")

    # Verify complete deletion: deleting resource then purging asset removes all frames and chunks
    db.delete(resource)
    db.commit()

    purged, files_deleted, bytes_freed = deletion_engine.purge_asset_if_unreferenced(asset.id, db)
    assert purged is True

    # Zero leftover chunks
    remaining_chunks = db.execute(select(AssetChunk).where(AssetChunk.asset_id == asset.id)).scalars().all()
    assert len(remaining_chunks) == 0

    # Frames dir removed
    frames_dir = settings.DATA_DIR / str(asset.id) / "frames"
    assert not frames_dir.exists()
