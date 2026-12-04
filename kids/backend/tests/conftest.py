import os
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

os.environ.setdefault("STARSPROUT_DATA_DIR", tempfile.mkdtemp(prefix="starsproud-test-"))
os.environ.setdefault("STARSPROUT_SECRET", "test-secret")
os.environ.setdefault("STARSPROUT_RATELIMIT", "0")  # 限流单测直接测函数，接口层关闭以免用例互相干扰

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def family(client):
    r = client.post("/api/v1/auth/family", json={"pin": "1234"})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture()
def child(client, family):
    r = client.post(
        "/api/v1/children",
        json={"name": "Lily", "age": 6, "daily_goal": 10, "consent": True},
        headers={"Authorization": f"Bearer {family['token']}"},
    )
    assert r.status_code == 200, r.text
    cid = r.json()["child"]["id"]
    sel = client.post(
        f"/api/v1/children/{cid}/select",
        headers={"Authorization": f"Bearer {family['token']}"},
    )
    assert sel.status_code == 200, sel.text
    return {"id": cid, "token": sel.json()["token"], "family": family}
