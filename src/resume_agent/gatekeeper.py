from __future__ import annotations

import re
from dataclasses import dataclass

_CLEARANCE_PATTERNS = [
    r"\b(?:sc|dv)\s+clearance\b",
    r"\bsecurity\s+check\s+(?:clearance|level)\b",
    r"\bdeveloped\s+vetting\b",
    r"\bclearance\s*:\s*(?:sc|dv)\b",
]

_EXP_PATTERNS = [
    r"\b(?:4\+|at\s+least\s+4|minimum\s+4|min\.?\s*4)\s*(?:\+)?\s*years?\b",
    r"\b4\s*[-–]\s*(?:6|7|8|10)\s*years?\b",
    r"\bfour\s+or\s+more\s+years?\b",
]

_PREFERRED_RE = re.compile(
    r"\b(?:preferred|nice[- ]to[- ]have|desirable|bonus)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class BlockerMatch:
    category: str  # "clearance" | "experience"
    line: str
    preferred_only: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "category": self.category,
            "line": self.line,
            "preferred_only": self.preferred_only,
        }


def check_jd_blockers(jd_text: str) -> list[BlockerMatch]:
    matches: list[BlockerMatch] = []
    for raw_line in jd_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        preferred_only = bool(_PREFERRED_RE.search(line))

        if any(re.search(p, line, flags=re.IGNORECASE) for p in _CLEARANCE_PATTERNS):
            matches.append(BlockerMatch("clearance", line, preferred_only))
        if any(re.search(p, line, flags=re.IGNORECASE) for p in _EXP_PATTERNS):
            matches.append(BlockerMatch("experience", line, preferred_only))
    return matches


def evaluate_gatekeeper(jd_text: str) -> tuple[list[str], list[dict[str, object]]]:
    """Return (hard_blockers, all_matches_as_dicts)."""
    matches = check_jd_blockers(jd_text)
    hard_blockers = [
        f"[{m.category}] {m.line}" for m in matches if not m.preferred_only
    ]
    serialized = [m.to_dict() for m in matches]
    return hard_blockers, serialized
