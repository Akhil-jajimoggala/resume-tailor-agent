from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from docxtpl import DocxTemplate

from .schemas import TailoredResume


@dataclass(frozen=True)
class RenderedArtifacts:
    resume_pdf_bytes: bytes
    cover_pdf_bytes: bytes | None = None


@dataclass(frozen=True)
class RenderedSnapshotBytes:
    resume_pdf_bytes: bytes
    cover_pdf_bytes: bytes | None = None


def load_rendered_artifacts(
    resume_pdf_path: Path,
    include_cover_letter: bool,
    cover_pdf_path: Path | None = None,
) -> RenderedArtifacts:
    resume_bytes = resume_pdf_path.read_bytes()
    cover_bytes: bytes | None = None
    if include_cover_letter and cover_pdf_path is not None and cover_pdf_path.exists():
        cover_bytes = cover_pdf_path.read_bytes()
    return RenderedArtifacts(
        resume_pdf_bytes=resume_bytes,
        cover_pdf_bytes=cover_bytes,
    )


def read_rendered_snapshot_bytes(
    final_pdf: Path,
    *,
    include_cover_letter: bool = False,
    cover_pdf_path: Path | None = None,
) -> RenderedSnapshotBytes:
    resume_bytes = final_pdf.read_bytes()
    cover_bytes: bytes | None = None
    if include_cover_letter and cover_pdf_path is not None and cover_pdf_path.exists():
        cover_bytes = cover_pdf_path.read_bytes()
    return RenderedSnapshotBytes(
        resume_pdf_bytes=resume_bytes,
        cover_pdf_bytes=cover_bytes,
    )


def _slug(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_") or "Role"


def _build_context(facts: dict, payload: TailoredResume) -> dict:
    ctx = {
        **facts,
        "summary": payload.summary,
    }
    for i, s in enumerate(payload.skills, start=1):
        ctx[f"skills_{i}_label"] = s.label
        ctx[f"skills_{i}_text"] = s.text

    for i, b in enumerate(payload.adroit_bullets, start=1):
        ctx[f"adroit_{i}_label"] = b.label
        ctx[f"adroit_{i}_text"] = b.text
    for i, b in enumerate(payload.kroll_bullets, start=1):
        ctx[f"kroll_{i}_label"] = b.label
        ctx[f"kroll_{i}_text"] = b.text
    for i, p in enumerate(payload.projects, start=1):
        ctx[f"project_{i}_label"] = p.label
        ctx[f"project_{i}_text"] = p.text
    return ctx


def render_outputs(root: Path, facts: dict, payload: TailoredResume) -> Path:
    build_dir = root / "build"
    out_dir = root / "applications"
    build_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    scratch_docx = build_dir / "current_resume.docx"
    doc = DocxTemplate(root / "templates/resume_template.docx")
    doc.render(_build_context(facts, payload))
    doc.save(scratch_docx)

    subprocess.run(
        [
            "soffice",
            "--headless",
            "--convert-to",
            "pdf",
            str(scratch_docx),
            "--outdir",
            str(build_dir),
        ],
        check=True,
    )
    final_pdf = (
        out_dir / f"Akhil_Jajimoggala_{_slug(payload.company_slug)}_{_slug(payload.role_slug)}.pdf"
    )
    (build_dir / "current_resume.pdf").replace(final_pdf)

    record = {
        "timestamp": datetime.now(UTC).isoformat(),
        "pdf": str(final_pdf),
        "match_score": payload.match_score,
        "missing_keywords": payload.missing_keywords,
        "payload": payload.model_dump(),
    }
    with (out_dir / "history.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")

    return final_pdf
