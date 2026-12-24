from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class RevisionPaths:
    rev_id: str
    root: Path
    manifest_path: Path
    verifier_path: Path
    resume_pdf: Path
    cover_pdf: Path


def next_revision_id(app_dir: Path) -> str:
    revs_dir = app_dir / "revisions"
    revs_dir.mkdir(parents=True, exist_ok=True)
    existing: list[int] = []
    for child in revs_dir.iterdir():
        if child.is_dir() and child.name.startswith("v") and child.name[1:].isdigit():
            existing.append(int(child.name[1:]))
    next_num = (max(existing) + 1) if existing else 1
    return f"v{next_num}"


def create_revision_snapshot(
    data_root: Path,
    app_id: str,
    jd_text: str,
    include_cover_letter: bool,
    force_blockers: bool,
    blockers: list[str],
    scoring: dict[str, Any],
    verifier_warnings: list[dict[str, Any]],
    resume_pdf_bytes: bytes,
    cover_pdf_bytes: bytes | None = None,
) -> RevisionPaths:
    app_dir = data_root / "applications" / app_id
    rev_id = next_revision_id(app_dir)
    rev_dir = app_dir / "revisions" / rev_id
    rev_dir.mkdir(parents=True, exist_ok=False)

    resume_pdf = rev_dir / "resume.pdf"
    resume_pdf.write_bytes(resume_pdf_bytes)

    cover_pdf = rev_dir / "cover_letter.pdf"
    has_cover = False
    if include_cover_letter and cover_pdf_bytes is not None:
        cover_pdf.write_bytes(cover_pdf_bytes)
        has_cover = True

    verifier_path = rev_dir / "verifier.json"
    verifier_path.write_text(
        json.dumps({"warnings": verifier_warnings}, indent=2),
        encoding="utf-8",
    )

    created_at = datetime.now(UTC).isoformat()
    manifest_path = rev_dir / "manifest.json"
    manifest = {
        "revision": rev_id,
        "created_at": created_at,
        "jd_sha256": hashlib.sha256(jd_text.encode("utf-8")).hexdigest(),
        "include_cover_letter": include_cover_letter,
        "force_blockers": force_blockers,
        "blockers": blockers,
        "has_cover_letter_pdf": has_cover,
        "warning_count": len(verifier_warnings),
        **scoring,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    meta_path = app_dir / "meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    else:
        meta = {"app_id": app_id}
    meta["active_revision"] = rev_id
    meta["updated_at"] = created_at
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    return RevisionPaths(
        rev_id=rev_id,
        root=rev_dir,
        manifest_path=manifest_path,
        verifier_path=verifier_path,
        resume_pdf=resume_pdf,
        cover_pdf=cover_pdf,
    )
