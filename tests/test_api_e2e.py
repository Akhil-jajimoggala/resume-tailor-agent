from __future__ import annotations

import json
import time
from pathlib import Path

from fastapi.testclient import TestClient

from resume_agent.api.jobs import JobStage
from resume_agent.api.server import create_app


def _write_revision(
    data_root: Path,
    app_id: str,
    rev_id: str,
    *,
    with_cover: bool = False,
) -> None:
    rev_dir = data_root / "applications" / app_id / "revisions" / rev_id
    rev_dir.mkdir(parents=True, exist_ok=True)
    (rev_dir / "resume.pdf").write_bytes(f"%PDF-1.4 {rev_id}".encode())
    if with_cover:
        (rev_dir / "cover_letter.pdf").write_bytes(f"%PDF-1.4 {rev_id}-cover".encode())
    manifest = {
        "rev_id": rev_id,
        "force_blockers": False,
        "has_cover_letter_pdf": with_cover,
        "warning_count": 0,
    }
    verifier = {"passed": True, "warnings": []}
    (rev_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (rev_dir / "verifier.json").write_text(json.dumps(verifier), encoding="utf-8")


def test_workspace_locking_revisions_and_master_facts_backup(tmp_path: Path) -> None:
    data_root = tmp_path / ".data"
    facts_path = tmp_path / "config" / "master_facts.json"
    facts_path.parent.mkdir(parents=True, exist_ok=True)
    facts_path.write_text(json.dumps({"name": "Ada", "skills": ["Python"]}), encoding="utf-8")

    app = create_app(data_root=data_root, master_facts_path=facts_path)
    client = TestClient(app)

    assert client.get("/health").status_code == 200

    # Create app 1 -> becomes active workspace
    r1 = client.post(
        "/api/applications",
        json={"title": "Platform Engineer", "company": "Acme", "jd_text": "Python"},
    )
    assert r1.status_code == 201
    app1_id = r1.json()["app_id"]

    # Create app 2 -> switches active workspace
    r2 = client.post(
        "/api/applications",
        json={"title": "Staff Backend", "company": "Beta", "jd_text": "FastAPI"},
    )
    assert r2.status_code == 201
    app2_id = r2.json()["app_id"]

    listed = client.get("/api/applications").json()
    assert listed["active_app_id"] == app2_id
    assert {item["app_id"] for item in listed["applications"]} == {app1_id, app2_id}

    # Revisions + PDF streaming + traversal rejection
    _write_revision(data_root, app1_id, "v1", with_cover=False)
    _write_revision(data_root, app1_id, "v2", with_cover=True)

    revs = client.get(f"/api/applications/{app1_id}/revisions")
    assert revs.status_code == 200
    assert [item["rev_id"] for item in revs.json()["revisions"]] == ["v1", "v2"]

    pdf_v1 = client.get(f"/api/applications/{app1_id}/revisions/v1/pdf/resume")
    assert pdf_v1.status_code == 200
    assert pdf_v1.content == b"%PDF-1.4 v1"

    missing_cover = client.get(f"/api/applications/{app1_id}/revisions/v1/pdf/cover")
    assert missing_cover.status_code == 404

    traversal = client.get(f"/api/applications/{app1_id}/revisions/..%2Fv1/pdf/resume")
    assert traversal.status_code in (400, 404)

    # Master facts PUT creates backup before atomic write
    put_resp = client.put(
        "/api/master-facts",
        json={"name": "Ada Lovelace", "skills": ["Python", "FastAPI"]},
    )
    assert put_resp.status_code == 200
    backup = Path(put_resp.json()["backup"])
    assert backup.exists()
    assert json.loads(backup.read_text(encoding="utf-8"))["name"] == "Ada"
    assert json.loads(facts_path.read_text(encoding="utf-8"))["name"] == "Ada Lovelace"


def test_async_run_job_polling(tmp_path: Path) -> None:
    data_root = tmp_path / ".data"
    facts_path = tmp_path / "config" / "master_facts.json"
    app = create_app(data_root=data_root, master_facts_path=facts_path)

    async def fake_runner(**kwargs):
        await kwargs["report_stage"](JobStage.SNAPSHOT)
        return {"status": "completed", "rev_id": "v1"}

    app.state.pipeline_runner = fake_runner
    client = TestClient(app)

    app_id = client.post("/api/applications", json={"title": "Role"}).json()["app_id"]
    started = client.post(f"/api/applications/{app_id}/runs", json={"jd_text": "Python"})
    assert started.status_code == 202
    job_id = started.json()["job_id"]

    final_payload = None
    for _ in range(30):
        resp = client.get(f"/api/applications/runs/{job_id}")
        assert resp.status_code == 200
        payload = resp.json()
        if payload["stage"] in ("completed", "blocked", "failed"):
            final_payload = payload
            break
        time.sleep(0.05)

    assert final_payload is not None
    assert final_payload["stage"] == "completed"
    assert final_payload["result"]["rev_id"] == "v1"
