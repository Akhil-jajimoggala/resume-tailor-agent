from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from resume_agent.api.jobs import JobStore
from resume_agent.api.routes_applications import router as applications_router
from resume_agent.api.routes_master_facts import router as master_facts_router
from resume_agent.api.routes_revisions import router as revisions_router

LOCAL_HOST = "127.0.0.1"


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
