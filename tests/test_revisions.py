import json
from pathlib import Path

from resume_agent.revisions import create_revision_snapshot


def test_immutable_revisions_and_cover_toggle(tmp_path: Path) -> None:
    scoring = {
        "match_score": 80,
        "keywords": ["Python"],
        "matched_keywords": ["Python"],
        "missing_gaps": [],
    }

    v1 = create_revision_snapshot(
        data_root=tmp_path,
        app_id="acme-backend",
        jd_text="Python engineer",
        include_cover_letter=False,
        force_blockers=False,
        blockers=[],
        scoring=scoring,
        verifier_warnings=[{"bullet": 2, "reason": "check metric"}],
        resume_pdf_bytes=b"%PDF-1.4 v1",
    )
    assert v1.rev_id == "v1"
    assert v1.resume_pdf.read_bytes() == b"%PDF-1.4 v1"
    assert not v1.cover_pdf.exists()

    v2 = create_revision_snapshot(
        data_root=tmp_path,
        app_id="acme-backend",
        jd_text="Python engineer with cover letter",
        include_cover_letter=True,
        force_blockers=True,
        blockers=["missing visa note"],
        scoring=scoring,
        verifier_warnings=[],
        resume_pdf_bytes=b"%PDF-1.4 v2",
        cover_pdf_bytes=b"%PDF-1.4 cover v2",
    )
    assert v2.rev_id == "v2"
    assert v2.cover_pdf.exists()
    assert v1.resume_pdf.read_bytes() == b"%PDF-1.4 v1"

    v1_manifest = json.loads(v1.manifest_path.read_text(encoding="utf-8"))
    assert v1_manifest["revision"] == "v1"
    assert v1_manifest["warning_count"] == 1
