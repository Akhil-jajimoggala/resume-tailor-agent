from __future__ import annotations

from pydantic import BaseModel, Field, model_validator


class Bullet(BaseModel):
    label: str = Field(min_length=1)
    text: str = Field(min_length=1)


class TailoredResume(BaseModel):
    company_slug: str = Field(min_length=1)
    role_slug: str = Field(min_length=1)
    match_score: int = Field(ge=0, le=100)
    missing_keywords: list[str] = Field(default_factory=list)
    summary: str = Field(min_length=1)

    skills: list[Bullet]
    adroit_bullets: list[Bullet]
    kroll_bullets: list[Bullet]
    projects: list[Bullet]

    cover_letter: str | None = None

    @model_validator(mode="after")
    def validate_slot_counts(self) -> "TailoredResume":
        expected = {
            "skills": 6,
            "adroit_bullets": 3,
            "kroll_bullets": 4,
            "projects": 3,
        }
        mismatches: list[str] = []
        for field_name, count in expected.items():
            actual = len(getattr(self, field_name))
            if actual != count:
                mismatches.append(f"{field_name}: expected {count}, got {actual}")

        if mismatches:
            raise ValueError("Invalid resume slot counts: " + "; ".join(mismatches))
        return self
