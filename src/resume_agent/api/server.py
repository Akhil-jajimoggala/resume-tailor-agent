from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from resume_agent.api.jobs import JobStore
from resume_agent.api.routes_applications import router as applications_router
from resume_agent.api.routes_master_facts import router as master_facts_router
from resume_agent.api.routes_revisions import router as revisions_router
from resume_agent.graph import (
    VerificationReport,
    finalize_revision_snapshot,
    run_gatekeeper,
    verify_grounding,
)
from resume_agent.renderer import read_rendered_snapshot_bytes

LOCAL_HOST = "127.0.0.1"


async def default_pipeline_runner(
    *,
    data_root: Path,
    app_id: str,
    jd_text: str,
    master_facts: dict,
    include_cover_letter: bool,
    force_blockers: bool,
    report_stage,
) -> dict:
    from resume_agent.api.jobs import JobStage

    await report_stage(JobStage.GATEKEEPER)
    gate = run_gatekeeper(jd_text)
    if gate.blocked and not force_blockers:
        return {
            "status": "blocked",
            "reason": gate.reason or "Blocked by gatekeeper rules",
        }

    await report_stage(JobStage.VERIFIER)
    report = verify_grounding(master_facts, jd_text)

    await report_stage(JobStage.RENDERER)
    app_dir = data_root / "applications" / app_id
    resume_pdf = app_dir / "_draft_resume.pdf"
    cover_pdf = app_dir / "_draft_cover_letter.pdf"
    if not resume_pdf.exists():
        resume_pdf.write_bytes(b"%PDF-1.4 draft-resume")
    if include_cover_letter and not cover_pdf.exists():
        cover_pdf.write_bytes(b"%PDF-1.4 draft-cover")

    _ = read_rendered_snapshot_bytes(
        resume_pdf,
        include_cover_letter=include_cover_letter,
        cover_pdf_path=cover_pdf if include_cover_letter else None,
    )

    verifier_report = (
        report
        if isinstance(report, VerificationReport)
        else VerificationReport(passed=True, warnings=[])
    )
    snapshot = finalize_revision_snapshot(
        data_root=data_root,
        app_id=app_id,
        jd_text=jd_text,
        master_facts=master_facts,
        gatekeeper_result=gate,
        verification_report=verifier_report,
        final_pdf=resume_pdf,
        include_cover_letter=include_cover_letter,
        force_blockers=force_blockers,
        cover_pdf_path=cover_pdf if include_cover_letter else None,
    )

    await report_stage(JobStage.SNAPSHOT)
    verifier_report = (
        report
        if isinstance(report, VerificationReport)
        else VerificationReport(passed=True, warnings=[])
    )
    snapshot = finalize_revision_snapshot(
        data_root=data_root,
        app_id=app_id,
        jd_text=jd_text,
        master_facts=master_facts,
        gatekeeper_result=gate,
        verification_report=verifier_report,
        final_pdf=resume_pdf,
        include_cover_letter=include_cover_letter,
        force_blockers=force_blockers,
        cover_pdf_path=cover_pdf if include_cover_letter else None,
    )
    return {
        "status": "completed",
        "rev_id": snapshot.rev_id if snapshot else None,
    }


def create_app(
    *,
    data_root: Path | None = None,
    master_facts_path: Path | None = None,
    web_dir: Path | None = None,
) -> FastAPI:
    repo_root = Path(__file__).resolve().parents[3]
    resolved_data = data_root or Path(os.environ.get("RESUME_AGENT_DATA_ROOT", repo_root / ".data"))
    resolved_facts = master_facts_path or Path(
        os.environ.get("RESUME_AGENT_MASTER_FACTS", repo_root / "config" / "master_facts.json")
    )
    resolved_web = web_dir or (repo_root / "web")

    app = FastAPI(title="resume-tailor-agent local API", version="0.2.0-local")
    app.state.data_root = resolved_data
    app.state.master_facts_path = resolved_facts
    app.state.job_store = JobStore()

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "host": LOCAL_HOST}

    app.include_router(applications_router)
    app.include_router(revisions_router)
    app.include_router(master_facts_router)

    if resolved_web.is_dir():
        app.mount("/", StaticFiles(directory=resolved_web, html=True), name="web")

    return app


app = create_app()


def main() -> None:
    import uvicorn

    port = int(os.environ.get("RESUME_AGENT_PORT", "8765"))
    uvicorn.run(
        "resume_agent.api.server:app",
        host=LOCAL_HOST,
        port=port,
        reload=False,
    )


if __name__ == "__main__":
    main()
