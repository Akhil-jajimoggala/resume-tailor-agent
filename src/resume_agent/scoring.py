from __future__ import annotations

import re
from typing import Any

_TOKEN_RE = re.compile(r"[a-z0-9+#.-]{2,}")
_CANDIDATE_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9+#./-]{1,24}\b")


def _extract_fact_terms(master_facts: dict[str, Any]) -> set[str]:
    terms: set[str] = set()

    def walk(node: Any) -> None:
        if isinstance(node, str):
            for match in _TOKEN_RE.findall(node.lower()):
                if len(match) >= 3:
                    terms.add(match)
        elif isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            for value in node.values():
                walk(value)

    walk(master_facts)
    return terms


def score_jd_against_facts(
    jd_text: str,
    master_facts: dict[str, Any],
    limit: int = 12,
) -> dict[str, Any]:
    jd_tokens = {t for t in _TOKEN_RE.findall(jd_text.lower()) if len(t) >= 3}
    fact_terms = _extract_fact_terms(master_facts)

    candidates: list[str] = []
    seen: set[str] = set()
    for raw in _CANDIDATE_RE.findall(jd_text):
        key = raw.lower()
        if key in seen or key not in jd_tokens:
            continue
        seen.add(key)
        candidates.append(raw)

    top_keywords = candidates[: max(limit, 0)]
    matched = [k for k in top_keywords if k.lower() in fact_terms]
    missing_gaps = [k for k in top_keywords if k.lower() not in fact_terms]

    score = int(round((len(matched) / len(top_keywords)) * 100)) if top_keywords else 0
    return {
        "match_score": score,
        "keywords": top_keywords,
        "matched_keywords": matched,
        "missing_gaps": missing_gaps,
    }
