from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

router = APIRouter(prefix="/api/applications/{app_id}/revisions", tags=["revisions"])

_REV_RE = re.compile(r"^v[1-9][0-9]*$")


def _rev_dir(request: Request, app_id: str, rev_id: str) -> Path:
    if not _REV_RE.match(rev_id):
        raise HTTPException(status_code=400, detail="Invalid revision id")
    data_root: Path = request.app.state.data_root
    rev_dir = (data_root / "applications" / app_id / "revisions" / rev_id).resolve()
    app_root = (data_root / "applications" / app_id / "revisions").resolve()
    if app_root not in rev_dir.parents or not rev_dir.is_dir():
        raise HTTPException(status_code=404, detail="Revision not found")
    return rev_dir


@router.get("")
def list_revisions(app_id: str, request: Request) -> dict[str, Any]:
    data_root: Path = request.app.state.data_root
    revs_dir = data_root / "applications" / app_id / "revisions"
    if not revs_dir.exists():
        raise HTTPException(status_code=404, detail="Application revisions not found")

    revisions: list[dict[str, Any]] = []
    for child in sorted(
        revs_dir.iterdir(),
        key=lambda p: int(p.name[1:]) if _REV_RE.match(p.name) else -1,
    ):
        if not child.is_dir() or not _REV_RE.match(child.name):
            continue
        manifest_path = child / "manifest.json"
        if manifest_path.exists():
            revisions.append(json.loads(manifest_path.read_text(encoding="utf-8")))
    return {"app_id": app_id, "revisions": revisions}


@router.get("/{rev_id}/verifier")
def get_verifier(app_id: str, rev_id: str, request: Request) -> dict[str, Any]:
    rev_dir = _rev_dir(request, app_id, rev_id)
    verifier_path = rev_dir / "verifier.json"
    if not verifier_path.exists():
        raise HTTPException(status_code=404, detail="Verifier report not found")
    return json.loads(verifier_path.read_text(encoding="utf-8"))


@router.get("/{rev_id}/pdf/{doc_kind}")
def get_revision_pdf(
    app_id: str,
    rev_id: str,
    doc_kind: str,
    request: Request,
) -> FileResponse:
    rev_dir = _rev_dir(request, app_id, rev_id)
    if doc_kind == "resume":
        pdf_path = rev_dir / "resume.pdf"
    elif doc_kind == "cover":
        pdf_path = rev_dir / "cover_letter.pdf"
    else:
        raise HTTPException(status_code=400, detail="Unsupported document kind")

    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="PDF not found for revision")

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=f"{app_id}-{rev_id}-{pdf_path.name}",
    )
