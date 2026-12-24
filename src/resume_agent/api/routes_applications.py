from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from resume_agent.api.jobs import JobStage, JobStore
from resume_agent.scoring import score_jd_against_facts

router = APIRouter(prefix="/api/applications", tags=["applications"])

_SLUG_RE = re.compile(r"[^a-z0-9-]+")


class CreateApplicationRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    company: str = Field(default="", max_length=120)
    jd_text: str = Field(default="")


class ScorePreviewRequest(BaseModel):
    jd_text: str
    limit: int = Field(default=12, ge=1, le=50)


class RunRevisionRequest(BaseModel):
    jd_text: str = Field(min_length=1)
    include_cover_letter: bool = False
    force_blockers: bool = False


def _data_root(request: Request) -> Path:
    return request.app.state.data_root


def _facts_path(request: Request) -> Path:
    return request.app.state.master_facts_path


def _slugify(value: str) -> str:
    slug = _SLUG_RE.sub("-", value.strip().lower()).strip("-")
    return slug or "application"


def _workspace_path(data_root: Path) -> Path:
    return data_root / "workspace.json"


def _read_workspace(data_root: Path) -> dict[str, Any]:
    path = _workspace_path(data_root)
    if not path.exists():
        return {"active_app_id": None}
    return json.loads(path.read_text(encoding="utf-8"))


def _write_workspace(data_root: Path, active_app_id: str | None) -> None:
    data_root.mkdir(parents=True, exist_ok=True)
    _workspace_path(data_root).write_text(
        json.dumps({"active_app_id": active_app_id}, indent=2),
        encoding="utf-8",
    )


def _load_facts(facts_path: Path) -> dict[str, Any]:
    if not facts_path.exists():
        return {}
    return json.loads(facts_path.read_text(encoding="utf-8"))


@router.get("")
def list_applications(request: Request) -> dict[str, Any]:
    apps_dir = _data_root(request) / "applications"
    workspace = _read_workspace(_data_root(request))
    items: list[dict[str, Any]] = []
    if apps_dir.exists():
        for meta_file in sorted(apps_dir.glob("*/meta.json")):
            items.append(json.loads(meta_file.read_text(encoding="utf-8")))
    return {
        "active_app_id": workspace.get("active_app_id"),
        "applications": items,
    }


@router.post("", status_code=201)
def create_application(
    payload: CreateApplicationRequest,
    request: Request,
) -> dict[str, Any]:
    data_root = _data_root(request)
    apps_dir = data_root / "applications"
    apps_dir.mkdir(parents=True, exist_ok=True)

    base_id = _slugify(f"{payload.company}-{payload.title}" if payload.company else payload.title)
    app_id = base_id
    counter = 2
    while (apps_dir / app_id).exists():
        app_id = f"{base_id}-{counter}"
        counter += 1

    now = datetime.now(timezone.utc).isoformat()
    app_dir = apps_dir / app_id
    (app_dir / "revisions").mkdir(parents=True, exist_ok=False)
    meta = {
        "app_id": app_id,
        "title": payload.title.strip(),
        "company": payload.company.strip(),
        "jd_text": payload.jd_text,
        "active_revision": None,
        "created_at": now,
        "updated_at": now,
    }
    (app_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    _write_workspace(data_root, app_id)
    return meta


@router.post("/score-preview")
def score_preview(payload: ScorePreviewRequest, request: Request) -> dict[str, Any]:
    facts = _load_facts(_facts_path(request))
    return score_jd_against_facts(
        jd_text=payload.jd_text,
        master_facts=facts,
        limit=payload.limit,
    )


@router.post("/{app_id}/runs", status_code=202)
async def start_run(
    app_id: str,
    payload: RunRevisionRequest,
    request: Request,
) -> dict[str, Any]:
    data_root = _data_root(request)
    app_dir = data_root / "applications" / app_id
    if not app_dir.exists():
        raise HTTPException(status_code=404, detail="Application not found")

    job_store: JobStore = request.app.state.job_store
    record = await job_store.create(app_id)
    facts = _load_facts(_facts_path(request))
    pipeline_runner = getattr(request.app.state, "pipeline_runner", None)

    async def _run(report_stage: Any) -> dict[str, Any]:
        await report_stage(JobStage.GATEKEEPER)
        if pipeline_runner is None:
            raise HTTPException(
                status_code=503,
                detail="Pipeline runner not configured on app.state.pipeline_runner",
            )
        return await pipeline_runner(
            data_root=data_root,
            app_id=app_id,
            jd_text=payload.jd_text,
            master_facts=facts,
            include_cover_letter=payload.include_cover_letter,
            force_blockers=payload.force_blockers,
            report_stage=report_stage,
        )

    job_store.enqueue(record, _run)
    return {"job_id": record.job_id, "stage": record.stage.value}


@router.get("/runs/{job_id}")
async def get_run_status(job_id: str, request: Request) -> dict[str, Any]:
    job_store: JobStore = request.app.state.job_store
    record = await job_store.get(job_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return record.to_dict()
