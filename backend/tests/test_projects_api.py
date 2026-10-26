import uuid

from fastapi.testclient import TestClient


def test_create_and_get_project(client: TestClient):
    # 1. Create project
    create_res = client.post("/projects", json={"name": "Machine Learning", "description": "Course notes"})
    assert create_res.status_code == 201
    data = create_res.json()
    assert data["name"] == "Machine Learning"
    assert data["description"] == "Course notes"
    assert data["status"] == "active"
    assert data["resource_count"] == 0
    project_id = data["id"]

    # 2. Get project by ID
    get_res = client.get(f"/projects/{project_id}")
    assert get_res.status_code == 200
    assert get_res.json()["id"] == project_id


def test_list_projects(client: TestClient):
    client.post("/projects", json={"name": "Project Alpha"})
    client.post("/projects", json={"name": "Project Beta"})

    res = client.get("/projects")
    assert res.status_code == 200
    items = res.json()
    assert len(items) >= 2
    names = [p["name"] for p in items]
    assert "Project Alpha" in names
    assert "Project Beta" in names


def test_update_project(client: TestClient):
    create_res = client.post("/projects", json={"name": "Old Name", "description": "Old Desc"})
    project_id = create_res.json()["id"]

    patch_res = client.patch(f"/projects/{project_id}", json={"name": "New Name"})
    assert patch_res.status_code == 200
    assert patch_res.json()["name"] == "New Name"
    assert patch_res.json()["description"] == "Old Desc"


def test_delete_project_api(client: TestClient):
    create_res = client.post("/projects", json={"name": "To Delete"})
    project_id = create_res.json()["id"]

    del_res = client.delete(f"/projects/{project_id}")
    assert del_res.status_code == 200
    receipt = del_res.json()
    assert receipt["entity_type"] == "project"
    assert receipt["entity_id"] == project_id
    assert receipt["counts"]["projects"] == 1

    # Verify 404 after deletion
    get_res = client.get(f"/projects/{project_id}")
    assert get_res.status_code == 404


def test_project_not_found(client: TestClient):
    random_id = str(uuid.uuid4())
    res = client.get(f"/projects/{random_id}")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "NOT_FOUND"
