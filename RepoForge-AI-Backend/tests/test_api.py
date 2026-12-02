"""HTTP contract tests: these mirror exactly what frontend/src/api/client.js calls."""


def test_health_and_root(client):
    assert client.get("/api/health").json()["status"] == "healthy"
    assert client.get("/").status_code == 200


def test_cors_allows_vite_origin(client):
    r = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_full_frontend_flow(client):
    assert client.get("/api/dashboard").json()["metrics"]["totalImages"] == 0

    r = client.post("/api/images/generate", json={"category": "Landscapes", "prompt": "coast scene", "quantity": 2})
    assert r.status_code == 200
    images = r.json()["items"]
    assert len(images) == 2
    media = client.get(images[0]["url"].replace("http://testserver", ""))
    assert media.status_code == 200 and media.headers["content-type"] == "image/png"
    assert len(client.get("/api/images").json()["items"]) == 2

    ds_id = images[0]["datasetId"]
    r = client.post("/api/tasks/generate", json={"datasetId": ds_id, "imageIds": [i["id"] for i in images],
                                                  "taskTypes": ["Object Counting", "Color Recognition"]})
    assert r.status_code == 200 and len(r.json()["items"]) == 4
    task_id = r.json()["items"][0]["id"]
    assert len(client.get("/api/tasks").json()["items"]) == 4
    assert client.get(f"/api/tasks/{task_id}").json()["instructions"]
    assert client.get("/api/tasks/task-missing").status_code == 404

    datasets = client.get("/api/datasets").json()["items"]
    assert datasets[0]["imageCount"] == 2 and datasets[0]["taskCount"] == 4
    detail = client.get(f"/api/datasets/{ds_id}").json()
    assert len(detail["images"]) == 2 and len(detail["tasks"]) == 4

    ev = client.post("/api/evaluations", json={"model": "GPT-4o", "datasetId": ds_id}).json()
    assert ev["total"] == 4 and ev["status"] == "completed"
    assert client.get(f"/api/evaluations/{ev['id']}").status_code == 200
    assert client.get("/api/evaluations").json()["items"][0]["id"] == ev["id"]
    assert client.get("/api/results").json()["items"]

    reports = client.get("/api/reports").json()["items"]
    dl = client.get(f"/api/reports/{reports[0]['id']}/download")
    assert dl.status_code == 200 and dl.headers["content-type"].startswith("text/csv")
    assert "attachment" in dl.headers["content-disposition"]
    assert client.get("/api/dashboard").json()["metrics"]["modelsEvaluated"] == 1


def test_errors_are_readable_strings(client):
    r = client.post("/api/images/generate", json={"category": "", "prompt": "x"})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    r = client.post("/api/evaluations", json={"model": "GPT-4o", "datasetId": "ds-none"})
    assert r.status_code == 404 and r.json()["detail"] == "Dataset not found."


def test_legacy_pages_feeds(client):
    repos = client.get("/api/repositories").json()["items"]
    assert {r["id"] for r in repos} == {"click", "zod", "jsoncpp"}
    assert client.get("/api/validations").json() == {"items": []}


def test_repoforge_routes_moved_without_collision(client):
    assert client.get("/api/repoforge/tasks/").status_code in (200, 404)
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/validation/results" not in paths
    assert "/api/tasks/generate" in paths and "/api/repoforge/tasks/generate" in paths
