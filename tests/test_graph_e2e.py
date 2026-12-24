from __future__ import annotations

import json
from pathlib import Path

from resume_agent.graph import (
    GatekeeperResult,
    VerificationReport,
    finalize_revision_snapshot,
    run_gatekeeper,
    verify_grounding,
)


def test_run_gatekeeper_blocks_clearance_and_allows_preferred() -> None:
    blocked = run_gatekeeper("Must hold SC clearance to apply.\nPython required.")
    assert blocked.blocked is True
    assert blocked.reason is not None
    assert "clearance" in blocked.reason.lower()

    preferred_only = run_gatekeeper(
        "DV clearance preferred, not required.\n4+ years preferred."
    )
    assert preferred_only.blocked is False
    assert preferred_only.reason is None


def test_verify_grounding_flags_unverified_metrics_and_claims() -> None:
    facts_text = "Backend engineer with Python and FastAPI. Cut p99 latency by 40%."
    payload = {
        "summary": "Python engineer.",
        "bullets": [
            "Cut p99 latency by 40% on FastAPI services.",
            "Boosted throughput by 10x with Redis.",
            "Quantum telepathy deployment.",
        ],
    }

    report = verify_grounding(payload, facts_text)
    assert report.passed is False
    assert any("10x" in w for w in report.warnings)
    assert any("Ungrounded claim:" in w for w in report.warnings)


def test_finalize_snapshot_blocked_forced_and_v2_immutability(
    tmp_path: Path,
) -> None:
    data_root = tmp_path / ".data"
    app_id = "acme-platform"
    facts = {
        "roles": [{"title": "Backend Engineer", "stack": ["Python", "FastAPI"]}],
    }
    jd_text = "Python FastAPI engineer.\nDV clearance required."

    resume_v1 = tmp_path / "resume_v1.pdf"
    resume_v1.write_bytes(b"%PDF-1.4 v1-resume")

    gate_blocked = run_gatekeeper(jd_text)
    assert gate_blocked.blocked is True

    # 1. Blocked run without override creates no revision folder.
    blocked_snap = finalize_revision_snapshot(
        data_root=data_root,
        app_id=app_id,
        jd_text=jd_text,
        master_facts=facts,
        gatekeeper_result=gate_blocked,
        verification_report=VerificationReport(passed=True, warnings=[]),
        final_pdf=resume_v1,
        force_blockers=False,
    )
    assert blocked_snap is None
    assert not (data_root / "applications" / app_id / "revisions").exists()

    # 2. Forced v1 snapshot persists override, warnings, and resume.pdf only.
    v1 = finalize_revision_snapshot(
        data_root=data_root,
        app_id=app_id,
        jd_text=jd_text,
        master_facts=facts,
        gatekeeper_result=gate_blocked,
        verification_report=VerificationReport(
            passed=False,
            warnings=["Check latency claim"],
        ),
        final_pdf=resume_v1,
        include_cover_letter=False,
        force_blockers=True,
        unverified_metrics=["10x"],
    )
    assert v1 is not None
    assert v1.rev_id == "v1"
    assert v1.manifest_path.exists()
    assert v1.verifier_path.exists()
    assert v1.resume_pdf.read_bytes() == b"%PDF-1.4 v1-resume"
    assert not v1.cover_pdf.exists()

    v1_manifest = json.loads(v1.manifest_path.read_text(encoding="utf-8"))
    rev_value = (
        v1_manifest.get("rev_id")
        or v1_manifest.get("revision")
        or v1_manifest.get("version")
    )
    if rev_value is not None:
        assert rev_value == "v1"
    assert v1_manifest["force_blockers"] is True
    assert v1_manifest["has_cover_letter_pdf"] is False
    assert v1_manifest["warning_count"] == 2

    v1_verifier = json.loads(v1.verifier_path.read_text(encoding="utf-8"))
    if isinstance(v1_verifier, dict):
        if "passed" in v1_verifier:
            assert v1_verifier["passed"] is False
        raw_warnings = v1_verifier.get("warnings", [])
    else:
        raw_warnings = v1_verifier

    messages = [
        item["message"] if isinstance(item, dict) else str(item)
        for item in raw_warnings
    ]
    assert "Check latency claim" in messages
    assert "Unverified metric token: 10x" in messages

    # 3. v2 adds cover_letter.pdf while keeping v1 immutable.
    resume_v2 = tmp_path / "resume_v2.pdf"
    cover_v2 = tmp_path / "cover_v2.pdf"
    resume_v2.write_bytes(b"%PDF-1.4 v2-resume")
    cover_v2.write_bytes(b"%PDF-1.4 v2-cover")

    v2 = finalize_revision_snapshot(
        data_root=data_root,
        app_id=app_id,
        jd_text=jd_text,
        master_facts=facts,
        gatekeeper_result=GatekeeperResult(blocked=False),
        verification_report=VerificationReport(passed=True, warnings=[]),
        final_pdf=resume_v2,
        include_cover_letter=True,
        force_blockers=False,
        cover_pdf_path=cover_v2,
    )
    assert v2 is not None
    assert v2.rev_id == "v2"
    assert v2.resume_pdf.read_bytes() == b"%PDF-1.4 v2-resume"
    assert v2.cover_pdf.read_bytes() == b"%PDF-1.4 v2-cover"

    v2_manifest = json.loads(v2.manifest_path.read_text(encoding="utf-8"))
    assert v2_manifest["has_cover_letter_pdf"] is True
    assert v2_manifest["force_blockers"] is False

    # v1 remains untouched after v2 creation.
    assert v1.resume_pdf.read_bytes() == b"%PDF-1.4 v1-resume"
    assert not v1.cover_pdf.exists()
    assert json.loads(v1.manifest_path.read_text(encoding="utf-8")) == v1_manifest
