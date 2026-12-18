from pydantic import BaseModel, Field


class GatekeeperResult(BaseModel):
    blocked: bool
    reason: str = ""
    selected_track: str = "DevOps"


class Bullet(BaseModel):
    label: str
    text: str


class TailoredResume(BaseModel):
    company_slug: str
    role_slug: str
    match_score: int = Field(ge=0, le=100)
    missing_keywords: list[str]
    summary: str
    skills: list[Bullet] = Field(min_length=6, max_length=6)
    adroit_bullets: list[Bullet] = Field(min_length=3, max_length=3)
    kroll_bullets: list[Bullet] = Field(min_length=4, max_length=4)
    projects: list[Bullet] = Field(min_length=3, max_length=3)
    cover_letter: str = ""


class VerificationReport(BaseModel):
    passed: bool
    warnings: list[str] = []
