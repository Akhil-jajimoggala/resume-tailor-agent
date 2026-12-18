from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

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
        "--jd",
        required=True,
        help="Path to the job description text file.",
    )
    parser.add_argument(
        "--facts",
        required=True,
        help="Path to config/master_facts.json.",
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


def append_history(repo_root: Path, jd_path: str, payload: object, pdf_path: Path) -> None:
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
        "company_slug": payload_data.get("company_slug"),
        "role_slug": payload_data.get("role_slug"),
        "match_score": payload_data.get("match_score"),
    }
    with history_file.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")


def main() -> int:
    args = _parse_args()
    repo_root = Path.cwd()

    jd_text = Path(args.jd).read_text(encoding="utf-8")
    facts = json.loads(Path(args.facts).read_text(encoding="utf-8"))

    # Step 0: Disqualify SC/DV clearance or 4+ year experience JDs before any side effects.
    _abort_on_blockers(jd_text)

    model = args.model or os.getenv("MODEL_NAME", "openrouter/free")
    payload = tailor_resume(jd_text, facts, model, args.cover_letter)
    verify_payload(payload, facts)
    pdf_path = render_outputs(repo_root, facts, payload)
    append_history(repo_root, args.jd, payload, pdf_path)

    print(f"Rendered PDF: {pdf_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
