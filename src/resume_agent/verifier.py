from __future__ import annotations

from typing import Any


def _get_items(payload: Any, field: str) -> list[Any]:
    if isinstance(payload, dict):
        value = payload.get(field, [])
    else:
        value = getattr(payload, field, [])
    return list(value or [])


def _check_group(name: str, items: list[Any], expected_count: int, errors: list[str]) -> None:
    if len(items) != expected_count:
        errors.append(f"{name}: expected {expected_count} items, got {len(items)}")
        return

    for idx, item in enumerate(items):
        if isinstance(item, dict):
            label = str(item.get("label", "")).strip()
            text = str(item.get("text", "")).strip()
        else:
            label = str(getattr(item, "label", "")).strip()
            text = str(getattr(item, "text", "")).strip()

        if not label:
            errors.append(f"{name}[{idx}]: missing label")
        if not text:
            errors.append(f"{name}[{idx}]: missing text")


def verify_payload(payload: Any, facts: dict[str, Any] | None = None) -> None:
    errors: list[str] = []

    summary = (
        payload.get("summary", "")
        if isinstance(payload, dict)
        else getattr(payload, "summary", "")
    )
    if not str(summary).strip():
        errors.append("summary: missing text")

    _check_group("skills", _get_items(payload, "skills"), 6, errors)
    _check_group("adroit_bullets", _get_items(payload, "adroit_bullets"), 3, errors)
    _check_group("kroll_bullets", _get_items(payload, "kroll_bullets"), 4, errors)
    _check_group("projects", _get_items(payload, "projects"), 3, errors)

    if errors:
        raise ValueError("Payload verification failed:\n- " + "\n- ".join(errors))
