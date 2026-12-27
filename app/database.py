from __future__ import annotations

import os
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = ROOT_DIR / ".data" / "fieldledger.db"

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS projects (
    project_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    business_unit TEXT NOT NULL,
    client TEXT NOT NULL,
    location TEXT NOT NULL,
    status TEXT NOT NULL,
    contract_value REAL NOT NULL CHECK (contract_value >= 0),
    budget REAL NOT NULL CHECK (budget >= 0),
    percent_complete REAL NOT NULL CHECK (percent_complete BETWEEN 0 AND 100),
    start_date TEXT NOT NULL,
    target_end_date TEXT NOT NULL,
    project_manager TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS tasks (
    task_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    owner TEXT NOT NULL,
    status TEXT NOT NULL,
    percent_complete REAL NOT NULL CHECK (percent_complete BETWEEN 0 AND 100),
    start_date TEXT NOT NULL,
    due_date TEXT NOT NULL,
    priority TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS costs (
    cost_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
    cost_code TEXT NOT NULL,
    description TEXT NOT NULL,
    vendor TEXT NOT NULL,
    record_type TEXT NOT NULL CHECK (record_type IN ('actual', 'committed')),
    amount REAL NOT NULL CHECK (amount >= 0),
    transaction_date TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS import_log (
    import_id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset TEXT NOT NULL,
    source_name TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'success'
);

CREATE INDEX IF NOT EXISTS idx_tasks_project_due ON tasks(project_id, due_date);
CREATE INDEX IF NOT EXISTS idx_costs_project_type ON costs(project_id, record_type);
CREATE INDEX IF NOT EXISTS idx_import_log_imported_at ON import_log(imported_at);
"""


class Database:
    def __init__(self, path: str | Path | None = None):
        configured = path or os.getenv("FIELDLEDGER_DB") or DEFAULT_DB_PATH
        self.path = Path(configured)
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.path), check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(SCHEMA)

    def is_empty(self) -> bool:
        with self.connect() as connection:
            row = connection.execute("SELECT COUNT(*) AS n FROM projects").fetchone()
            return int(row["n"]) == 0
