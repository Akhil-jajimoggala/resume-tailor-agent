from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Awaitable, Callable
from uuid import uuid4


class JobStage(str, Enum):
    QUEUED = "queued"
    GATEKEEPER = "gatekeeper"
    LLM = "llm"
    VERIFIER = "verifier"
    RENDERER = "renderer"
    SNAPSHOT = "snapshot"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    FAILED = "failed"


@dataclass
class JobRecord:
    job_id: str
    app_id: str
    stage: JobStage = JobStage.QUEUED
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    updated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    result: dict[str, Any] | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "app_id": self.app_id,
            "stage": self.stage.value,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "result": self.result,
            "error": self.error,
        }


class JobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._lock = asyncio.Lock()

    async def create(self, app_id: str) -> JobRecord:
        async with self._lock:
            record = JobRecord(job_id=uuid4().hex[:12], app_id=app_id)
            self._jobs[record.job_id] = record
            return record

    async def get(self, job_id: str) -> JobRecord | None:
        async with self._lock:
            return self._jobs.get(job_id)

    async def set_stage(self, job_id: str, stage: JobStage) -> None:
        async with self._lock:
            rec = self._jobs.get(job_id)
            if rec is not None:
                rec.stage = stage
                rec.updated_at = datetime.now(timezone.utc).isoformat()

    async def finish(
        self,
        job_id: str,
        *,
        stage: JobStage,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        async with self._lock:
            rec = self._jobs.get(job_id)
            if rec is not None:
                rec.stage = stage
                rec.result = result
                rec.error = error
                rec.updated_at = datetime.now(timezone.utc).isoformat()

    def enqueue(
        self,
        record: JobRecord,
        runner: Callable[[Callable[[JobStage], Awaitable[None]]], Awaitable[dict[str, Any]]],
    ) -> None:
        async def _task() -> None:
            async def _report(stage: JobStage) -> None:
                await self.set_stage(record.job_id, stage)

            try:
                output = await runner(_report)
                stage = (
                    JobStage.BLOCKED
                    if isinstance(output, dict) and output.get("status") == "blocked"
                    else JobStage.COMPLETED
                )
                await self.finish(record.job_id, stage=stage, result=output)
            except Exception as exc:  # pragma: no cover - surfaced to job pollers
                await self.finish(record.job_id, stage=JobStage.FAILED, error=str(exc))

        asyncio.create_task(_task())
