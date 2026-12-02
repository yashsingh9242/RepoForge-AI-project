import os

os.environ.setdefault("SEED_DEMO", "false")
os.environ.setdefault("IMAGE_PROVIDER", "procedural")
os.environ["OPENAI_API_KEY"] = ""

import pytest

from app.visual.service import VisualService
from app.visual.store import Store


@pytest.fixture()
def svc(tmp_path):
    return VisualService(Store(tmp_path / "test.db"), tmp_path / "media")


@pytest.fixture()
def client(svc):
    from fastapi.testclient import TestClient

    from app.api.visual import get_service
    from app.main import app

    app.dependency_overrides[get_service] = lambda: svc
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
