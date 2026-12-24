from resume_agent.scoring import score_jd_against_facts


def test_score_jd_empty_returns_zero() -> None:
    result = score_jd_against_facts("", {"skills": ["Python"]})
    assert result == {
        "match_score": 0,
        "keywords": [],
        "matched_keywords": [],
        "missing_gaps": [],
    }


def test_score_jd_matches_and_gaps() -> None:
    facts = {"roles": [{"title": "Backend Engineer", "stack": ["Python", "FastAPI"]}]}
    jd = "Looking for Python FastAPI Kubernetes engineers."
    result = score_jd_against_facts(jd, facts, limit=5)
    assert result["match_score"] == 40
    assert "Kubernetes" in result["missing_gaps"]
