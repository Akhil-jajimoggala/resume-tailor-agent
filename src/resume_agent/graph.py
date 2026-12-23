import re

from .schemas import GatekeeperResult, TailoredResume, VerificationReport

BLOCKED_PATTERNS = [
    r"\b(SC|DV)\s+clearance\b",
    r"\b(4\+|at least 4|minimum 4|4[-–]6)\s+years?\b",
]


def run_gatekeeper(jd_text: str) -> GatekeeperResult:
    for pat in BLOCKED_PATTERNS:
        if re.search(pat, jd_text, flags=re.IGNORECASE):
            return GatekeeperResult(blocked=True, reason=f"Matched blocker: {pat}")
    return GatekeeperResult(blocked=False)


def verify_grounding(payload: TailoredResume, facts_text: str) -> VerificationReport:
    warnings: list[str] = []
    blob = " ".join(
        [
            payload.summary,
            *(f"{b.label}: {b.text}" for b in payload.adroit_bullets),
            *(f"{b.label}: {b.text}" for b in payload.kroll_bullets),
            *(f"{p.label}: {p.text}" for p in payload.projects),
        ]
    )
    for metric in re.findall(r"\b\d+(?:\.\d+)?%|\b\d{3,}\+", blob):
        if metric not in facts_text:
            warnings.append(f"Unverified metric token: {metric}")
    if len(payload.summary) > 650:
        warnings.append("Summary may overflow 1-page budget (>650 chars)")
    return VerificationReport(passed=not warnings, warnings=warnings)
