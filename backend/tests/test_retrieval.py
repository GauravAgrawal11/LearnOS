import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.asset import AssetChunk, ContentAsset
from app.models.project import Project
from app.models.resource import Resource
from app.providers.embedding import get_embedding_provider
from app.services.retrieval import retrieval_service


def test_scoped_retrieval_respects_project_isolation(db: Session):
    """
    Core Rule (Section 0.5):
    Chunks of other projects are NEVER retrieved.
    """
    provider = get_embedding_provider()

    # Project A: Computer Science
    proj_a = Project(name="Project A (CS)")
    db.add(proj_a)
    db.commit()

    asset_a = ContentAsset(kind="web", external_key="http://cs.edu/ml", title="Machine Learning")
    db.add(asset_a)
    db.commit()

    chunk_a = AssetChunk(
        asset_id=asset_a.id,
        modality="text",
        chunk_index=0,
        content="Backpropagation computes gradients of the loss function.",
        embedding=provider.embed_text("Backpropagation computes gradients of the loss function."),
        metadata_json={"citation_label": "[p.5]"},
    )
    res_a = Resource(project_id=proj_a.id, asset_id=asset_a.id, title="ML Resource", status="ready")
    db.add_all([chunk_a, res_a])

    # Project B: Culinary Arts
    proj_b = Project(name="Project B (Cooking)")
    db.add(proj_b)
    db.commit()

    asset_b = ContentAsset(kind="web", external_key="http://culinary.com/baking", title="Pastry Baking")
    db.add(asset_b)
    db.commit()

    chunk_b = AssetChunk(
        asset_id=asset_b.id,
        modality="text",
        chunk_index=0,
        content="French pastry requires laminated dough with butter layers.",
        embedding=provider.embed_text("French pastry requires laminated dough with butter layers."),
        metadata_json={"citation_label": "[p.12]"},
    )
    res_b = Resource(project_id=proj_b.id, asset_id=asset_b.id, title="Pastry Resource", status="ready")
    db.add_all([chunk_b, res_b])
    db.commit()

    # Query Project A for baking/pastry: must return ZERO chunks from Project B!
    results = retrieval_service.retrieve(
        project_id=proj_a.id,
        query="laminated butter dough pastry",
        db=db,
        top_k=5,
    )

    # Any results returned must strictly belong to asset_a, NEVER asset_b
    for r in results:
        assert r.asset_id == asset_a.id
        assert r.asset_id != asset_b.id
        assert "pastry" not in r.content.lower()


def test_scoped_retrieval_with_resource_filter(db: Session):
    """Passing resource_ids restricts search strictly to the selected resources."""
    provider = get_embedding_provider()

    proj = Project(name="Multi Resource Project")
    db.add(proj)
    db.commit()

    # Resource 1: Linear Algebra
    asset_1 = ContentAsset(kind="file", external_key="hash_la", title="Linear Algebra")
    db.add(asset_1)
    db.commit()

    res_1 = Resource(project_id=proj.id, asset_id=asset_1.id, title="LA Book", status="ready")
    chunk_1 = AssetChunk(
        asset_id=asset_1.id,
        modality="text",
        chunk_index=0,
        content="Eigenvalues and eigenvectors of symmetric matrices.",
        embedding=provider.embed_text("Eigenvalues and eigenvectors of symmetric matrices."),
        metadata_json={"citation_label": "[p.20]"},
    )
    db.add_all([res_1, chunk_1])

    # Resource 2: Probability
    asset_2 = ContentAsset(kind="file", external_key="hash_prob", title="Probability")
    db.add(asset_2)
    db.commit()

    res_2 = Resource(project_id=proj.id, asset_id=asset_2.id, title="Prob Book", status="ready")
    chunk_2 = AssetChunk(
        asset_id=asset_2.id,
        modality="text",
        chunk_index=0,
        content="Bayes rule and conditional probability distributions.",
        embedding=provider.embed_text("Bayes rule and conditional probability distributions."),
        metadata_json={"citation_label": "[p.45]"},
    )
    db.add_all([res_2, chunk_2])
    db.commit()

    # Search filtered strictly to res_1
    results = retrieval_service.retrieve(
        project_id=proj.id,
        query="probability distributions and Bayes rule",
        resource_ids=[res_1.id],
        db=db,
    )

    # All returned chunks must be from res_1, even if query matched res_2 better
    for r in results:
        assert r.resource_id == res_1.id
        assert r.resource_id != res_2.id


def test_search_in_empty_project_returns_empty_list(db: Session):
    proj = Project(name="Empty Project")
    db.add(proj)
    db.commit()

    results = retrieval_service.retrieve(
        project_id=proj.id,
        query="Any search query",
        db=db,
    )
    assert results == []


def test_retrieval_api_endpoint(client: TestClient, db: Session):
    """POST /projects/{id}/search returns HTTP 200 with structured citations."""
    provider = get_embedding_provider()

    # 1. Create project
    p = client.post("/projects", json={"name": "API Search Project"}).json()
    proj_id = uuid.UUID(p["id"])

    # 2. Add asset and ready resource directly
    asset = ContentAsset(kind="youtube", external_key="vid123", title="Video Lecture")
    db.add(asset)
    db.commit()

    chunk = AssetChunk(
        asset_id=asset.id,
        modality="transcript",
        chunk_index=0,
        content="Support Vector Machines find the maximum-margin hyperplane.",
        embedding=provider.embed_text("Support Vector Machines find the maximum-margin hyperplane."),
        metadata_json={"citation_label": "[▶️ 15:30]"},
    )
    res = Resource(project_id=proj_id, asset_id=asset.id, title="SVM Lecture", status="ready")
    db.add_all([chunk, res])
    db.commit()

    # 3. Call search API
    api_res = client.post(
        f"/projects/{proj_id}/search",
        json={"query": "maximum margin hyperplane SVM", "top_k": 3},
    )
    assert api_res.status_code == 200
    data = api_res.json()
    assert data["project_id"] == str(proj_id)
    assert data["results_count"] >= 1
    first_result = data["chunks"][0]
    assert first_result["citation_label"] == "[▶️ 15:30]"
    assert "hyperplane" in first_result["content"]
