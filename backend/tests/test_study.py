import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.asset import AssetChunk, ContentAsset
from app.models.resource import Resource
from app.providers.embedding import get_embedding_provider


def test_notes_and_highlights_lifecycle(client: TestClient, db: Session):
    # 1. Setup project and resource
    p = client.post("/projects", json={"name": "Notes Project"}).json()
    proj_id = uuid.UUID(p["id"])

    asset = ContentAsset(kind="file", external_key="hash_note_doc", title="Calculus Doc")
    db.add(asset)
    db.commit()

    res = Resource(project_id=proj_id, asset_id=asset.id, title="Calculus Book", status="ready")
    db.add(res)
    db.commit()

    # 2. Create note
    create_note_res = client.post(
        f"/projects/{proj_id}/notes",
        json={"title": "Derivatives Note", "content": "Chain rule and product rule notes.", "resource_id": str(res.id)},
    )
    assert create_note_res.status_code == 201
    note_data = create_note_res.json()
    note_id = note_data["id"]
    assert note_data["title"] == "Derivatives Note"

    # 3. Create highlight
    hl_res = client.post(
        f"/resources/{res.id}/highlights",
        json={"text": "The derivative of sin(x) is cos(x)", "anchor_data": {"page": 5}},
        params={"note_id": note_id},
    )
    assert hl_res.status_code == 201
    assert hl_res.json()["text"] == "The derivative of sin(x) is cos(x)"

    # 4. List highlights
    list_hl_res = client.get(f"/resources/{res.id}/highlights")
    assert list_hl_res.status_code == 200
    assert len(list_hl_res.json()) >= 1

    # 5. Update note
    patch_res = client.patch(f"/notes/{note_id}", json={"content": "Updated rule notes."})
    assert patch_res.status_code == 200
    assert patch_res.json()["content"] == "Updated rule notes."

    # 6. Delete note
    del_res = client.delete(f"/notes/{note_id}")
    assert del_res.status_code == 204


def test_quiz_generation_and_attempt_scoring(client: TestClient, db: Session):
    provider = get_embedding_provider()

    # 1. Project with resource & chunks
    p = client.post("/projects", json={"name": "Quiz Project"}).json()
    proj_id = uuid.UUID(p["id"])

    asset = ContentAsset(kind="file", external_key="hash_quiz_doc", title="ML Doc")
    db.add(asset)
    db.commit()

    chunk = AssetChunk(
        asset_id=asset.id,
        modality="text",
        chunk_index=0,
        content="Convolutional Neural Networks use spatial filters to detect local features like edges.",
        embedding=provider.embed_text("Convolutional Neural Networks use spatial filters to detect local features like edges."),
        metadata_json={"citation_label": "[p.10]"},
    )
    res = Resource(project_id=proj_id, asset_id=asset.id, title="CNN Guide", status="ready")
    db.add_all([chunk, res])
    db.commit()

    # 2. Generate quiz
    gen_res = client.post(
        f"/projects/{proj_id}/quizzes/generate",
        json={"title": "CNN Quiz", "num_questions": 2, "topic": "Convolutional Neural Networks"},
    )
    assert gen_res.status_code == 201
    quiz_data = gen_res.json()
    quiz_id = quiz_data["id"]
    questions = quiz_data["questions"]
    assert len(questions) >= 1
    first_q = questions[0]
    assert len(first_q["options"]) >= 2
    assert first_q["citation"] != ""

    # List quizzes for project
    list_q_res = client.get(f"/projects/{proj_id}/quizzes")
    assert list_q_res.status_code == 200
    quizzes_list = list_q_res.json()
    assert len(quizzes_list) >= 1
    assert quizzes_list[0]["id"] == quiz_id

    # 3. Submit quiz attempt with correct answer
    chosen_answers = {first_q["id"]: first_q["correct_option_index"]}
    attempt_res = client.post(
        f"/quizzes/{quiz_id}/attempts",
        json={"selected_answers": chosen_answers},
    )
    assert attempt_res.status_code == 200
    attempt_data = attempt_res.json()
    assert attempt_data["score"] >= 1.0
    assert attempt_data["percentage"] > 0.0


def test_flashcards_generation_and_sm2_spaced_repetition(client: TestClient, db: Session):
    provider = get_embedding_provider()

    p = client.post("/projects", json={"name": "Flashcards Project"}).json()
    proj_id = uuid.UUID(p["id"])

    asset = ContentAsset(kind="file", external_key="hash_fc_doc", title="Stats Doc")
    db.add(asset)
    db.commit()

    chunk = AssetChunk(
        asset_id=asset.id,
        modality="text",
        chunk_index=0,
        content="Standard deviation measures the dispersion of values relative to their mean.",
        embedding=provider.embed_text("Standard deviation measures the dispersion of values relative to their mean."),
        metadata_json={"citation_label": "[p.8]"},
    )
    res = Resource(project_id=proj_id, asset_id=asset.id, title="Stats PDF", status="ready")
    db.add_all([chunk, res])
    db.commit()

    # 1. Generate flashcards
    fc_res = client.post(
        f"/projects/{proj_id}/flashcards/generate",
        json={"num_cards": 2, "topic": "Standard Deviation"},
    )
    assert fc_res.status_code == 201
    cards = fc_res.json()
    assert len(cards) >= 1
    card_id = cards[0]["id"]
    assert cards[0]["front"] != ""
    assert cards[0]["back"] != ""

    # 2. Check due flashcards (newly created cards are due)
    due_res = client.get(f"/projects/{proj_id}/flashcards/due")
    assert due_res.status_code == 200
    assert any(c["id"] == card_id for c in due_res.json())

    # 3. Review flashcard with high quality (5 = perfect recall)
    rev_res = client.post(
        f"/flashcards/{card_id}/review",
        json={"quality": 5},
    )
    assert rev_res.status_code == 200
    rev_data = rev_res.json()
    assert rev_data["repetitions"] == 1
    assert rev_data["interval_days"] == 1

    # 4. Review again with high quality (repetitions -> 2, interval -> 6 days)
    rev_res2 = client.post(
        f"/flashcards/{card_id}/review",
        json={"quality": 5},
    )
    assert rev_res2.status_code == 200
    assert rev_res2.json()["repetitions"] == 2
    assert rev_res2.json()["interval_days"] == 6

    # 5. Blackout rating (quality = 1 -> reset repetitions to 0, interval to 1)
    rev_res3 = client.post(
        f"/flashcards/{card_id}/review",
        json={"quality": 1},
    )
    assert rev_res3.status_code == 200
    assert rev_res3.json()["repetitions"] == 0
    assert rev_res3.json()["interval_days"] == 1


def test_artifact_summary_generation(client: TestClient, db: Session):
    p = client.post("/projects", json={"name": "Artifact Project"}).json()
    proj_id = uuid.UUID(p["id"])

    gen_res = client.post(
        f"/projects/{proj_id}/artifacts/generate",
        json={"kind": "summary", "topic": "Artificial Intelligence Fundamentals"},
    )
    assert gen_res.status_code == 201
    art_data = gen_res.json()
    assert art_data["kind"] == "summary"
    assert "key_takeaways" in art_data["content"]
    assert "overview" in art_data["content"]

    # List artifacts
    list_res = client.get(f"/projects/{proj_id}/artifacts")
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1
