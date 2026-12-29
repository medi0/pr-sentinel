import hashlib
import hmac
import json

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from alembic import command
from app.analyzers import analyze
from app.config import Settings
from app.diff import added_lines
from app.llm import validate
from app.main import create_app
from app.models import Base, Job
from app.worker import process

CODE = "import os\n\ndef run(cmd):\n    os.system(cmd)  # nosec\n"
PATCH = "@@ -0,0 +1,4 @@\n+import os\n+\n+def run(cmd):\n+    os.system(cmd)  # nosec"
posted = []


class FakeGitHub:
    def __init__(self, *args): pass
    def files(self, *args):
        return [{"filename": "a.py", "status": "added", "patch": PATCH}]
    def content(self, *args): return CODE
    def review(self, *args): posted.append(args)
    def reviewed(self, *args): return False


class BrokenGitHub(FakeGitHub):
    def files(self, *args):
        raise RuntimeError("GitHub down")


def test_migration_matches_models(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/m.db")
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.check(config)


def test_diff_line_numbers():
    assert added_lines("@@ -3,2 +3,2 @@\n a\n-b\n+c") == {4: "c"}


def test_analyzers_ignore_suppressions():
    assert any(f.source == "bandit" and f.line == 4 for f in analyze({"a.py": CODE}))


def test_ai_evidence_must_match():
    item = {"path": "a.py", "line": 1, "severity": "low", "title": "t",
            "explanation": "e", "evidence": "invented"}
    assert validate(json.dumps([item]), {"a.py": {1: "import os"}}) == []


def test_webhook_end_to_end(tmp_path):
    settings = Settings(_env_file=None, webhook_secret="s", app_id="1", private_key="k",
                        allowed_repos=["me/demo"], llm_api_key=None,
                        database_url=f"sqlite:///{tmp_path}/t.db")
    Base.metadata.create_all(create_engine(settings.database_url))
    queued = []
    api = TestClient(create_app(settings, queued.append))
    body = json.dumps({"action": "opened", "number": 1, "installation": {"id": 2},
                       "repository": {"full_name": "me/demo"},
                       "pull_request": {"head": {"sha": "abc"}}}).encode()
    sig = "sha256=" + hmac.new(b"s", body, hashlib.sha256).hexdigest()
    headers = {"x-github-event": "pull_request", "x-hub-signature-256": sig}
    assert api.post("/webhook", content=body).status_code == 401
    assert api.post("/webhook", content=body, headers=headers).json()["status"] == "accepted"
    assert api.post("/webhook", content=body, headers=headers).json()["status"] == "duplicate"
    assert queued == [1]
    with pytest.raises(RuntimeError):
        process(1, settings, BrokenGitHub)
    assert api.post("/webhook", content=body, headers=headers).json()["status"] == "accepted"
    process(1, settings, FakeGitHub)
    process(1, settings, FakeGitHub)
    assert len(posted) == 1 and posted[0][4]


def test_job_api(tmp_path):
    settings = Settings(_env_file=None, webhook_secret="s", app_id="1", private_key="k",
                        allowed_repos=["me/demo"], api_token="token",
                        database_url=f"sqlite:///{tmp_path}/api.db")
    engine = create_engine(settings.database_url)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(Job(repo="me/demo", pr=1, sha="a", installation=2, status="failed"))
        db.add(Job(repo="other/private", pr=1, sha="b", installation=2))
        db.commit()
    queued = []
    api = TestClient(create_app(settings, queued.append))
    auth = {"Authorization": "Bearer token"}
    assert api.get("/ready").status_code == 200
    assert api.get("/jobs").status_code == 401
    assert api.get("/jobs", headers=auth).json()["total"] == 1
    assert api.get("/jobs/2", headers=auth).status_code == 404
    assert api.get("/jobs?limit=500", headers=auth).status_code == 422
    assert api.get("/jobs/1/findings", headers=auth).json() == {"total": 0, "items": []}
    assert api.post("/jobs/1/retry", headers=auth).status_code == 202
    assert api.post("/jobs/1/retry", headers=auth).status_code == 409
    assert queued == [1]
