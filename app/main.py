from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Generator

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import sqlite3

from app.database import Database
from app.services.analytics import build_dashboard, get_project_metrics
from app.services.ai_brief import generate_brief
from app.services.imports import import_csv

ROOT_DIR = Path(__file__).resolve().parents[1]
STATIC_DIR = Path(__file__).resolve().parent / "static"
DATA_DIR = ROOT_DIR / "data"


class AssistantQuestion(BaseModel):
    question: str = Field(default="", max_length=1000)


def _seed_database(database: Database) -> None:
    if not database.is_empty():
        return
    with database.connect() as connection:
        for dataset, filename in (("projects", "projects.csv"), ("tasks", "tasks.csv"), ("costs", "costs.csv")):
            content = (DATA_DIR / filename).read_bytes()
            import_csv(connection, dataset, content, f"demo/{filename}")


def create_app(db_path: str | Path | None = None, seed_demo: bool = True) -> FastAPI:
    database = Database(db_path)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        database.initialize()
        if seed_demo:
            _seed_database(database)
        yield

    application = FastAPI(
        title="FieldLedger API",
        description="Construction operations intelligence: validated data ingestion, explainable risk signals and AI-assisted reporting.",
        version="1.0.0",
        lifespan=lifespan,
    )
    application.state.database = database

    def get_connection() -> Generator[sqlite3.Connection, None, None]:
        connection = database.connect()
        try:
            yield connection
        finally:
            connection.close()

    @application.get("/api/health")
    def health(connection: sqlite3.Connection = Depends(get_connection)) -> dict:
        connection.execute("SELECT 1")
        azure_configured = all(os.getenv(key, "").strip() for key in
                               ("AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY", "AZURE_OPENAI_DEPLOYMENT"))
        return {"status": "ok", "database": "connected", "ai_mode": "Azure OpenAI available" if azure_configured else "rules-based fallback"}

    @application.get("/api/dashboard")
    def dashboard(connection: sqlite3.Connection = Depends(get_connection)) -> dict:
        return build_dashboard(connection)

    @application.get("/api/projects")
    def projects(q: str = "", connection: sqlite3.Connection = Depends(get_connection)) -> dict:
        rows = get_project_metrics(connection)
        if q.strip():
            needle = q.casefold().strip()
            rows = [row for row in rows if needle in row["name"].casefold()
                    or needle in row["business_unit"].casefold()
                    or needle in row["location"].casefold()
                    or needle in row["project_id"].casefold()]
        return {"items": rows, "count": len(rows)}

    @application.get("/api/projects/{project_id}")
    def project_detail(project_id: str, connection: sqlite3.Connection = Depends(get_connection)) -> dict:
        for project in get_project_metrics(connection):
            if project["project_id"] == project_id:
                tasks = [dict(row) for row in connection.execute(
                    "SELECT * FROM tasks WHERE project_id=? ORDER BY due_date", (project_id,))]
                costs = [dict(row) for row in connection.execute(
                    "SELECT * FROM costs WHERE project_id=? ORDER BY transaction_date DESC", (project_id,))]
                return {"project": project, "tasks": tasks, "costs": costs}
        raise HTTPException(status_code=404, detail="Project not found.")

    @application.post("/api/import/{dataset}")
    async def upload_csv(dataset: str, file: UploadFile = File(...),
                         connection: sqlite3.Connection = Depends(get_connection)) -> dict:
        if dataset not in {"projects", "tasks", "costs"}:
            raise HTTPException(status_code=404, detail="Dataset must be projects, tasks or costs.")
        content = await file.read()
        try:
            result = import_csv(connection, dataset, content, file.filename or "uploaded.csv")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"message": "Import completed successfully.", **result}

    @application.post("/api/brief")
    def brief(connection: sqlite3.Connection = Depends(get_connection)) -> dict:
        result = generate_brief(build_dashboard(connection))
        return result

    @application.post("/api/assistant")
    def assistant(payload: AssistantQuestion,
                  connection: sqlite3.Connection = Depends(get_connection)) -> dict:
        if not payload.question.strip():
            raise HTTPException(status_code=400, detail="Enter a question about the current portfolio.")
        return generate_brief(build_dashboard(connection), payload.question.strip())

    @application.get("/api/activity")
    def activity(connection: sqlite3.Connection = Depends(get_connection)) -> dict:
        rows = [dict(row) for row in connection.execute(
            "SELECT dataset, source_name, row_count, imported_at, status FROM import_log ORDER BY import_id DESC LIMIT 8")]
        return {"items": rows}

    @application.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    application.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return application


app = create_app()
