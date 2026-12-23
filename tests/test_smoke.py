import pytest
from pydantic import ValidationError

from resume_agent import cli, gatekeeper, llm, renderer, schemas


def test_package_imports():
    assert cli is not None
    assert gatekeeper is not None
    assert llm is not None
    assert renderer is not None
    assert schemas is not None


def test_gatekeeper_blocks_hard_clearance():
    result = gatekeeper.check_jd_blockers("Must hold active DV clearance to apply.")
    assert len(result) > 0


def test_schema_enforces_exact_slot_counts():
    bullets = [schemas.Bullet(label="Item", text="Detail") for _ in range(3)]
    with pytest.raises(ValidationError):
        schemas.TailoredResume(
            company_slug="acme",
            role_slug="devops",
            match_score=80,
            missing_keywords=[],
            summary="Summary",
            skills=bullets,
            adroit_bullets=bullets,
            kroll_bullets=bullets,
            projects=bullets,
        )
