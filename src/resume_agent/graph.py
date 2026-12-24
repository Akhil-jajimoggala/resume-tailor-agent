from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from resume_agent.gatekeeper import check_jd_blockers
from resume_agent.renderer import read_rendered_snapshot_bytes
from resume_agent.revisions import RevisionPaths, create_revision_snapshot
from resume_agent.scoring import score_jd_against_facts


@dataclass(frozen=True)
class GatekeeperResult:
    blocked: bool
    reason: str | None = None


@dataclass(frozen=True)
class VerificationReport:
    passed: bool
    warnings: list[str]


_METRIC_RE = re.compile(
    r"\b\d+(?:\.\d+)?(?:%|x|k|m|b|\+|ms|s|yrs?|years?)\b",
    re.IGNORECASE,
)
_WORD_RE = re.compile(r"[a-z0-9]{4,}")


def _collect_bullets(payload: Any) -> list[str]:
    bullets: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, str):
            text = node.strip()
            if text:
                bullets.append(text)
        elif isinstance(node, dict):
            for key, value in node.items():
                if key in {"summary", "bullets", "highlights", "achievements"}:
                    walk(value)
                elif isinstance(value, (dict, list)):
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif hasattr(node, "model_dump"):
            walk(node.model_dump())
        elif hasattr(node, "__dict__"):
            walk(vars(node))

    walk(payload)
    return bullets


def run_gatekeeper(jd_text: str) -> GatekeeperResult:
    matches = check_jd_blockers(jd_text)
    hard_matches = [m for m in matches if not m.preferred_only]
    if not hard_matches:
        return GatekeeperResult(blocked=False)

    first = hard_matches[0]
    reason = f"Matched {first.category} blocker: {first.line}"
    return GatekeeperResult(blocked=True, reason=reason)


def verify_grounding(payload: Any, facts_text: str) -> VerificationReport:
    warnings: list[str] = []
    facts_lower = facts_text.lower()
    fact_tokens = set(_WORD_RE.findall(facts_lower))
    fact_metrics = {m.lower() for m in _METRIC_RE.findall(facts_text)}

    for text in _collect_bullets(payload):
        text_lower = text.lower()
        tokens = set(_WORD_RE.findall(text_lower))
        if tokens and not (tokens & fact_tokens):
            warnings.append(f"Ungrounded claim: {text[:80]}")

        for metric in _METRIC_RE.findall(text):
            if metric.lower() not in fact_metrics:
                warnings.append(f"Unverified metric token: {metric}")

    return VerificationReport(passed=not warnings, warnings=warnings)


def build_verifier_warnings(
    report: VerificationReport,
    unverified_metrics: list[str] | None = None,
) -> list[dict[str, str]]:
    warnings: list[dict[str, str]] = [
        {"code": "grounding", "message": str(w)} for w in report.warnings
    ]
    for metric in unverified_metrics or []:
        warnings.append(
            {
                "code": "unverified_metric",
                "message": f"Unverified metric token: {metric}",
            }
        )
    return warnings


def finalize_revision_snapshot(
    *,
    data_root: Path,
    app_id: str,
    jd_text: str,
    master_facts: dict[str, Any],
    gatekeeper_result: GatekeeperResult,
    verification_report: VerificationReport,
    final_pdf: Path,
    include_cover_letter: bool = False,
    force_blockers: bool = False,
    cover_pdf_path: Path | None = None,
    unverified_metrics: list[str] | None = None,
) -> RevisionPaths | None:
    blockers: list[str] = []
    if gatekeeper_result.blocked and gatekeeper_result.reason:
        blockers.append(gatekeeper_result.reason)

    if blockers and not force_blockers:
        return None

    scoring = score_jd_against_facts(jd_text=jd_text, master_facts=master_facts)
    warnings = build_verifier_warnings(verification_report, unverified_metrics)
    rendered = read_rendered_snapshot_bytes(
        final_pdf,
        include_cover_letter=include_cover_letter,
        cover_pdf_path=cover_pdf_path,
    )

    return create_revision_snapshot(
        data_root=data_root,
        app_id=app_id,
        jd_text=jd_text,
        include_cover_letter=include_cover_letter,
        force_blockers=force_blockers,
        blockers=blockers,
        scoring=scoring,
        verifier_warnings=warnings,
        resume_pdf_bytes=rendered.resume_pdf_bytes,
        cover_pdf_bytes=rendered.cover_pdf_bytes,
    )
