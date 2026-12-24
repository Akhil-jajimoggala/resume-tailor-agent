from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

router = APIRouter(prefix="/api/master-facts", tags=["master-facts"])


class RoleFact(BaseModel):
    model_config = ConfigDict(extra="allow")

    title: str = Field(min_length=1)
    company: str = ""
    period: str = ""
    bullets: list[str] = Field(default_factory=list)


class MasterFactsPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str = ""
    headline: str = ""
    skills: list[str] = Field(default_factory=list)
    roles: list[RoleFact] = Field(default_factory=list)
    education: list[dict[str, Any]] = Field(default_factory=list)


@router.get("")
def get_master_facts(request: Request) -> dict[str, Any]:
    facts_path: Path = request.app.state.master_facts_path
    if not facts_path.exists():
        return MasterFactsPayload().model_dump()
    return json.loads(facts_path.read_text(encoding="utf-8"))


@router.put("")
def put_master_facts(payload: MasterFactsPayload, request: Request) -> dict[str, Any]:
    facts_path: Path = request.app.state.master_facts_path
    data_root: Path = request.app.state.data_root

    facts_path.parent.mkdir(parents=True, exist_ok=True)
    backup_path: Path | None = None
    if facts_path.exists():
        backups_dir = data_root / "backups" / "master_facts"
        backups_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_path = backups_dir / f"master_facts_{stamp}.json"
        shutil.copy2(facts_path, backup_path)

    serialized = payload.model_dump()
    tmp_path = facts_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(serialized, indent=2), encoding="utf-8")
    tmp_path.replace(facts_path)

    if not facts_path.exists():
        raise HTTPException(status_code=500, detail="Failed to persist master facts")

    return {
        "status": "saved",
        "backup": str(backup_path) if backup_path else None,
        "master_facts": serialized,
    }
