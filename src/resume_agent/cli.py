from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .gatekeeper import check_jd_blockers
from .llm import tailor_resume
from .renderer import render_outputs
from .verifier import verify_payload


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="resume-agent",
        description="Tailor and render a 1-page DevOps/Cloud resume from a job description.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="""Run blocker checks and print resolved paths and 
        estimated tokens without calling the LLM.""",
    )
    parser.add_argument(
        "--jd",
        default="jd.txt",
        help="Path to job description text file (default: jd.txt)",
    )
    parser.add_argument(
        "--facts",
        default="config/master_facts.json",
        help="Path to master facts JSON file (default: config/master_facts.json)",
    )
    parser.add_argument(
        "--cover-letter",
        action="store_true",
        help="Include cover letter context when tailoring.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Optional model override (defaults to MODEL_NAME or openrouter/free).",
    )
    return parser.parse_args()


def _estimate_tokens(text: str, model_name: str) -> tuple[int, str]:
    try:
        import tiktoken

        try:
            enc = tiktoken.encoding_for_model(model_name)
        except KeyError:
            enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text)), "tiktoken"
    except ImportError:
        return max(1, (len(text) + 3) // 4), "chars/4 approx"


def _resolve_repo_path(repo_root: Path, raw_path: str) -> Path:
    path = Path(raw_path)
    if path.is_absolute():
        return path
    candidate = repo_root / path
    return candidate if candidate.exists() else path


def _abort_on_blockers(jd_text: str) -> None:
    matches = check_jd_blockers(jd_text)
    hard = [m for m in matches if not m.preferred_only]
    if not hard:
        return

    categories = sorted({m.category for m in hard})
    print(
        f"DISQUALIFIED: Hard JD blocker(s) triggered ({', '.join(categories)}). "
        "Skipping tailoring, rendering, and history logging.",
        file=sys.stderr,
    )
    for match in hard:
        print(f"  [{match.category}] {match.line}", file=sys.stderr)
    sys.exit(2)


def _slug_part(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", value.strip()).strip("_")
    return cleaned or fallback


def _convert_to_pdf(source_path: Path, out_dir: Path) -> Path:
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise RuntimeError("LibreOffice (soffice) not found; cannot export cover letter PDF.")

    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        soffice,
        "--headless",
        "--convert-to",
        "pdf",
        "--outdir",
        str(out_dir),
        str(source_path),
    ]
    subprocess.run(cmd, check=True)
    return out_dir / f"{source_path.stem}.pdf"


def write_cover_letter(repo_root: Path, facts: dict[str, Any], payload: Any) -> Path | None:
    cover_letter = (
        payload.get("cover_letter")
        if isinstance(payload, dict)
        else getattr(payload, "cover_letter", None)
    )
    if not cover_letter or not str(cover_letter).strip():
        return None

    def _field(name: str, default: str) -> str:
        val = payload.get(name) if isinstance(payload, dict) else getattr(payload, name, None)
        return str(val).strip() if val else default

    candidate = str(facts.get("candidate_slug") or facts.get("name") or "Akhil_Jajimoggala")
    slug = "_".join(
        [
            _slug_part(candidate, "Candidate"),
            _slug_part(_field("company_slug", "Company"), "Company"),
            _slug_part(_field("role_slug", "Role"), "Role"),
        ]
    )

    build_dir = repo_root / "build"
    app_dir = repo_root / "applications"
    build_dir.mkdir(parents=True, exist_ok=True)
    app_dir.mkdir(parents=True, exist_ok=True)

    text_body = str(cover_letter).strip()
    docx_path = build_dir / f"{slug}_cover_letter.docx"

    try:
        from docx import Document
        from docx.shared import Inches, Pt

        doc = Document()
        for section in doc.sections:
            section.top_margin = Inches(0.8)
            section.bottom_margin = Inches(0.8)
            section.left_margin = Inches(0.85)
            section.right_margin = Inches(0.85)

        style = doc.styles["Normal"]
        style.font.name = "Calibri"
        style.font.size = Pt(10.5)

        for para in text_body.split("\n\n"):
            cleaned = para.strip()
            if cleaned:
                doc.add_paragraph(cleaned.replace("\n", " "))

        doc.save(docx_path)
        source_for_pdf = docx_path
    except ImportError:
        txt_path = build_dir / f"{slug}_cover_letter.txt"
        txt_path.write_text(text_body + "\n", encoding="utf-8")
        source_for_pdf = txt_path

    converted = _convert_to_pdf(source_for_pdf, app_dir)
    final_pdf = app_dir / f"{slug}_cover_letter.pdf"
    if converted != final_pdf and converted.exists():
        converted.replace(final_pdf)
    return final_pdf


def append_history(
    repo_root: Path,
    jd_path: str,
    payload: object,
    pdf_path: Path,
    cl_path: Path | None = None,
) -> None:
    history_file = repo_root / "history.jsonl"
    history_file.parent.mkdir(parents=True, exist_ok=True)

    if hasattr(payload, "model_dump"):
        payload_data = payload.model_dump()
    elif isinstance(payload, dict):
        payload_data = payload
    else:
        payload_data = {"repr": repr(payload)}

    record = {
        "jd": jd_path,
        "pdf": str(pdf_path),
        "cover_letter": str(cl_path) if cl_path else None,
        "company_slug": payload_data.get("company_slug"),
        "role_slug": payload_data.get("role_slug"),
        "match_score": payload_data.get("match_score"),
    }
    with history_file.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")


def main() -> int:
    args = _parse_args()
    repo_root = Path.cwd()

    facts_path = _resolve_repo_path(repo_root, args.facts)
    if not facts_path.exists():
        raise RuntimeError(f"Master facts file not found: {facts_path}")
    facts = json.loads(facts_path.read_text(encoding="utf-8"))

    jd_path = _resolve_repo_path(repo_root, args.jd)
    if not jd_path.exists():
        raise RuntimeError(f"Job description file not found: {jd_path}")
    jd_text = jd_path.read_text(encoding="utf-8").replace("\r\n", "\n").strip()
    if not jd_text:
        raise RuntimeError(f"Job description file is empty: {jd_path}")

    # Step 0: Disqualify SC/DV clearance or 4+ year experience JDs before any side effects.
    _abort_on_blockers(jd_text)

    # Step 0: Disqualify SC/DV clearance or 4+ year experience JDs before any side effects.
    _abort_on_blockers(jd_text)

    model = args.model or os.getenv("MODEL_NAME", "openrouter/free")
    facts_text = json.dumps(facts, ensure_ascii=False)
    jd_tokens, jd_basis = _estimate_tokens(jd_text, model)
    facts_tokens, facts_basis = _estimate_tokens(facts_text, model)

    if args.dry_run:
        print(f"DRY RUN: blockers passed (model={model})")
        print(f"  repo_root:     {repo_root}")
        print(f"  jd_path:       {jd_path} (~{jd_tokens} tokens, {jd_basis})")
        print(f"  facts_path:    {facts_path} (~{facts_tokens} tokens, {facts_basis})")
        print(f"  est_input:     ~{jd_tokens + facts_tokens} tokens (excluding system prompt)")
        print(f"  cover_letter:  {args.cover_letter}")
        return 0
    payload = tailor_resume(jd_text, facts, model, args.cover_letter)
    verify_payload(payload, facts)

    pdf_path = render_outputs(repo_root, facts, payload)
    cl_path = write_cover_letter(repo_root, facts, payload) if args.cover_letter else None
    append_history(repo_root, str(jd_path), payload, pdf_path, cl_path)

    print(f"Rendered PDF: {pdf_path}")
    if cl_path:
        print(f"Wrote cover letter: {cl_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
