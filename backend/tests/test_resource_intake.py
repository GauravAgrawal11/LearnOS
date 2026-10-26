import io
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.intake_utils import extract_youtube_id
from app.models.asset import ContentAsset
from app.models.job import Job
from app.models.resource import Resource


def test_youtube_id_extraction_variants():
    """Verify various YouTube URL formats resolve to the exact canonical 11-char ID."""
    expected = "dQw4w9WgXcQ"
    urls = [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=120s&feature=share",
        "https://youtu.be/dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ?t=42",
        "https://www.youtube.com/shorts/dQw4w9WgXcQ",
        "https://www.youtube.com/embed/dQw4w9WgXcQ",
        "dQw4w9WgXcQ",
    ]
    for url in urls:
        extracted = extract_youtube_id(url)
        assert extracted == expected, f"Failed extracting from {url}: got {extracted}"


def test_duplicate_url_variants_resolve_to_same_asset(client: TestClient, db: Session):
    """Adding YouTube URL variants to different projects reuses the exact same asset."""
    # Create Project 1 and Project 2
    p1 = client.post("/projects", json={"name": "Project 1"}).json()
    p2 = client.post("/projects", json={"name": "Project 2"}).json()

    # Add watch URL to Project 1
    res1 = client.post(
        f"/projects/{p1['id']}/resources",
        json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "type": "youtube"},
    )
    assert res1.status_code == 201
    r1_data = res1.json()

    # Add youtu.be URL with timestamp to Project 2
    res2 = client.post(
        f"/projects/{p2['id']}/resources",
        json={"url": "https://youtu.be/dQw4w9WgXcQ?t=65", "type": "youtube"},
    )
    assert res2.status_code == 201
    r2_data = res2.json()

    # Both must reference the EXACT same ContentAsset
    assert r1_data["asset_id"] == r2_data["asset_id"]
    asset = db.get(ContentAsset, uuid.UUID(r1_data["asset_id"]))
    assert asset is not None
    assert asset.kind == "youtube"
    assert asset.external_key == "dQw4w9WgXcQ"

    # Only 1 asset in DB
    all_assets = db.execute(select(ContentAsset)).scalars().all()
    assert len(all_assets) == 1


def test_duplicate_resource_in_same_project_rejected_409(client: TestClient):
    """Adding the same resource twice to the same project raises 409 Conflict with friendly message."""
    p = client.post("/projects", json={"name": "AI Course"}).json()

    # First addition succeeds
    res1 = client.post(
        f"/projects/{p['id']}/resources",
        json={"url": "https://youtu.be/dQw4w9WgXcQ", "type": "youtube"},
    )
    assert res1.status_code == 201

    # Second addition to SAME project raises 409
    res2 = client.post(
        f"/projects/{p['id']}/resources",
        json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "type": "youtube"},
    )
    assert res2.status_code == 409
    data = res2.json()
    assert data["error"]["code"] == "CONFLICT"
    assert "already added to this project" in data["error"]["message"]


def test_second_project_reuses_ready_asset_without_jobs(client: TestClient, db: Session):
    """When an asset is already ready, a second project reuses it without enqueuing jobs."""
    p1 = client.post("/projects", json={"name": "P1"}).json()
    p2 = client.post("/projects", json={"name": "P2"}).json()

    # Add to P1
    res1 = client.post(
        f"/projects/{p1['id']}/resources",
        json={"url": "https://youtu.be/dQw4w9WgXcQ", "type": "youtube"},
    )
    asset_id = res1.json()["asset_id"]

    # Simulate pipeline completing for this asset
    asset = db.get(ContentAsset, uuid.UUID(asset_id))
    assert asset is not None
    asset.index_status = "ready"
    asset.text_status = "ready"
    asset.metadata_status = "ready"
    db.commit()

    # Clear existing jobs
    db.query(Job).delete()
    db.commit()

    # Now add same asset to P2
    res2 = client.post(
        f"/projects/{p2['id']}/resources",
        json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "type": "youtube"},
    )
    assert res2.status_code == 201
    assert res2.json()["status"] == "ready"

    # Assert ZERO new jobs were created
    jobs = db.execute(select(Job).where(Job.asset_id == uuid.UUID(asset_id))).scalars().all()
    assert len(jobs) == 0


def test_file_upload_valid_pdf_and_deduplication(client: TestClient, db: Session, temp_data_dir: Path):
    """Multipart upload of valid PDF ingests correctly and deduplicates by SHA-256."""
    p1 = client.post("/projects", json={"name": "PDF Project 1"}).json()
    p2 = client.post("/projects", json={"name": "PDF Project 2"}).json()

    pdf_bytes = b"%PDF-1.5 \n%Fake PDF content for intake testing"
    file_payload = ("lecture_slides.pdf", io.BytesIO(pdf_bytes), "application/pdf")

    # Upload to P1
    upload_res1 = client.post(
        f"/projects/{p1['id']}/resources",
        files={"file": file_payload},
    )
    assert upload_res1.status_code == 201
    data1 = upload_res1.json()
    assert data1["kind"] == "file"
    assert data1["title"] == "lecture_slides.pdf"

    # Upload same file with different filename to P2
    file_payload2 = ("different_name.pdf", io.BytesIO(pdf_bytes), "application/pdf")
    upload_res2 = client.post(
        f"/projects/{p2['id']}/resources",
        files={"file": file_payload2},
    )
    assert upload_res2.status_code == 201
    data2 = upload_res2.json()

    # Deduplicated by SHA-256
    assert data1["asset_id"] == data2["asset_id"]


def test_file_upload_invalid_magic_bytes_rejected(client: TestClient):
    """Uploading a file with invalid magic bytes is rejected with 400."""
    p = client.post("/projects", json={"name": "Project Test"}).json()

    # File named .pdf but containing plain text instead of %PDF-
    bad_bytes = b"This is not a real PDF file"
    file_payload = ("fake.pdf", io.BytesIO(bad_bytes), "application/pdf")

    res = client.post(
        f"/projects/{p['id']}/resources",
        files={"file": file_payload},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


def test_get_resource_details_and_retry(client: TestClient, db: Session):
    """GET /resources/{id} returns real statuses and POST /resources/{id}/retry resets failed status."""
    p = client.post("/projects", json={"name": "Retry Project"}).json()
    res = client.post(
        f"/projects/{p['id']}/resources",
        json={"url": "https://youtu.be/dQw4w9WgXcQ", "type": "youtube"},
    ).json()

    resource_id = res["id"]

    # 1. GET /resources/{id}
    get_res = client.get(f"/resources/{resource_id}")
    assert get_res.status_code == 200
    data = get_res.json()
    assert data["layer_statuses"]["metadata_status"] == "pending"
    assert data["current_stage"] == "metadata"

    # 2. Simulate failure
    r_obj = db.get(Resource, uuid.UUID(resource_id))
    assert r_obj is not None
    r_obj.status = "failed"
    r_obj.asset.text_status = "failed"
    db.commit()

    # 3. POST /resources/{id}/retry
    retry_res = client.post(f"/resources/{resource_id}/retry")
    assert retry_res.status_code == 200
    assert retry_res.json()["resource_id"] == resource_id

    # Verify reset
    db.refresh(r_obj)
    assert r_obj.status == "pending"
    assert r_obj.asset.text_status == "pending"


def test_list_resources_in_project(client: TestClient, db: Session):
    """Test listing all resources associated with a project."""
    p = client.post("/projects", json={"name": "Listing Project"}).json()
    p_id = p["id"]

    # Initial list is empty
    empty_res = client.get(f"/projects/{p_id}/resources")
    assert empty_res.status_code == 200
    assert empty_res.json() == []

    # Add a resource
    client.post(
        f"/projects/{p_id}/resources",
        json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "type": "youtube"},
    )
    populated_res = client.get(f"/projects/{p_id}/resources")
    assert populated_res.status_code == 200
    items = populated_res.json()
    assert len(items) == 1
    assert items[0]["kind"] == "youtube"
    assert items[0]["project_id"] == p_id

