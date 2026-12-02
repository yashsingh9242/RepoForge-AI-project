import pytest

from app.visual.service import ServiceError


def make_dataset(svc, n=2):
    res = svc.generate_images("Landscapes", "colored shapes", n, "http://t")
    svc.generate_tasks(None, [i["id"] for i in res["items"]], ["Object Counting", "Color Recognition"])
    return res["items"][0]["datasetId"]


def test_image_generation_creates_files_and_dataset(svc):
    res = svc.generate_images("Animals", "a scene", 3, "http://t")
    assert res["status"] == "completed" and len(res["items"]) == 3
    assert all(i["url"].startswith("http://t/media/img-") for i in res["items"])
    assert len(list(svc.media_dir.glob("*.png"))) == 3
    ds = svc.list_datasets()["items"][0]
    assert ds["imageCount"] == 3 and ds["taskCount"] == 0


def test_quantity_is_clamped_and_input_validated(svc):
    assert len(svc.generate_images("Food", "pizza scene", 99, "")["items"]) == 12
    with pytest.raises(ServiceError) as e:
        svc.generate_images("Food", "x", 1, "")
    assert e.value.status == 422


def test_task_generation_validates_types_and_sources(svc):
    with pytest.raises(ServiceError):
        svc.generate_tasks(None, None, ["Object Counting"])
    img = svc.generate_images("Nature", "forest", 1, "")["items"][0]
    with pytest.raises(ServiceError) as e:
        svc.generate_tasks(None, [img["id"]], ["Not A Type"])
    assert e.value.status == 422
    tasks = svc.generate_tasks(None, [img["id"]], ["Object Counting", "Object Detection"])["items"]
    assert {t["type"] for t in tasks} == {"Object Counting", "Object Detection"}
    assert all(t["verification"] == "exact" for t in tasks)


def test_evaluation_flow_and_contract(svc):
    ds = make_dataset(svc)
    with pytest.raises(ServiceError) as e:
        svc.create_evaluation("GPT-4o", "ds-missing")
    assert e.value.status == 404
    ev = svc.create_evaluation("GPT-4o", ds)
    assert ev["total"] == ev["correct"] + ev["incorrect"] == 4
    assert ev["engine"] == "offline-pixel-baseline" and ev["note"]
    rows = svc.results()["items"]
    assert sum(r["total"] for r in rows) == ev["total"]
    assert len({r["id"] for r in rows}) == len(rows)
    assert svc.get_evaluation(ev["id"])["answers"]
    dash = svc.dashboard()
    assert dash["metrics"]["modelsEvaluated"] == 1 and dash["accuracy"] == ev["accuracy"]


def test_evaluation_needs_tasks(svc):
    svc.generate_images("Food", "pizza", 1, "")
    ds = svc.list_datasets()["items"][0]["id"]
    with pytest.raises(ServiceError) as e:
        svc.create_evaluation("GPT-4o", ds)
    assert "no tasks" in e.value.message.lower()


def test_reports_csv(svc):
    ds = make_dataset(svc)
    assert svc.reports()["items"] == []
    ev = svc.create_evaluation("Claude 3.5 Sonnet", ds)
    reports = svc.reports()["items"]
    assert reports[0]["id"] == "report-all" and len(reports) == 2
    csv_text, name = svc.report_csv(f"report-{ev['id']}")
    assert name.endswith(".csv") and csv_text.count("\n") == 5
    with pytest.raises(ServiceError):
        svc.report_csv("report-nope")


def test_dashboard_empty_state(svc):
    d = svc.dashboard()
    assert d["metrics"] == {"totalImages": 0, "totalTasks": 0, "totalDatasets": 0, "modelsEvaluated": 0}
    assert d["accuracy"] == 0 and len(d["generationTrend"]) == 6


def test_seed_demo_is_idempotent(svc):
    svc.seed_demo()
    n = svc.dashboard()["metrics"]["totalImages"]
    svc.seed_demo()
    assert n == 10 and svc.dashboard()["metrics"]["totalImages"] == 10


def test_non_procedural_image_without_key_raises_service_error(svc):
    ds = svc.store.ensure_dataset("Custom")
    img = svc.store.add_image("Custom 1", "Custom", "a photo", "missing.png", ds["id"], None, "openai")
    with pytest.raises(ServiceError) as exc:
        svc.generate_tasks(None, [img["id"]], ["Object Counting"])
    assert exc.value.status == 400
    assert "OPENAI_API_KEY" in exc.value.message
