from __future__ import annotations

import csv
import io
import sqlite3
from datetime import date
from typing import Any

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_ROWS = 2000

REQUIRED_COLUMNS = {
    "projects": {
        "project_id", "name", "business_unit", "client", "location", "status",
        "contract_value", "budget", "percent_complete", "start_date",
        "target_end_date", "project_manager",
    },
    "tasks": {
        "task_id", "project_id", "name", "owner", "status", "percent_complete",
        "start_date", "due_date", "priority",
    },
    "costs": {
        "cost_id", "project_id", "cost_code", "description", "vendor", "record_type",
        "amount", "transaction_date",
    },
}

UPSERTS = {
    "projects": """INSERT INTO projects (
        project_id,name,business_unit,client,location,status,contract_value,budget,
        percent_complete,start_date,target_end_date,project_manager,updated_at
    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
    ON CONFLICT(project_id) DO UPDATE SET
        name=excluded.name,business_unit=excluded.business_unit,
        client=excluded.client,location=excluded.location,status=excluded.status,
        contract_value=excluded.contract_value,budget=excluded.budget,
        percent_complete=excluded.percent_complete,start_date=excluded.start_date,
        target_end_date=excluded.target_end_date,project_manager=excluded.project_manager,
        updated_at=CURRENT_TIMESTAMP""",
    "tasks": """INSERT INTO tasks (
        task_id,project_id,name,owner,status,percent_complete,start_date,due_date,priority,updated_at
    ) VALUES (?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
    ON CONFLICT(task_id) DO UPDATE SET
        project_id=excluded.project_id,name=excluded.name,owner=excluded.owner,
        status=excluded.status,percent_complete=excluded.percent_complete,
        start_date=excluded.start_date,due_date=excluded.due_date,priority=excluded.priority,
        updated_at=CURRENT_TIMESTAMP""",
    "costs": """INSERT INTO costs (
        cost_id,project_id,cost_code,description,vendor,record_type,amount,transaction_date,updated_at
    ) VALUES (?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
    ON CONFLICT(cost_id) DO UPDATE SET
        project_id=excluded.project_id,cost_code=excluded.cost_code,
        description=excluded.description,vendor=excluded.vendor,
        record_type=excluded.record_type,amount=excluded.amount,
        transaction_date=excluded.transaction_date,updated_at=CURRENT_TIMESTAMP""",
}


def _required_text(row: dict[str, str], field: str, line: int) -> str:
    value = (row.get(field) or "").strip()
    if not value:
        raise ValueError(f"Row {line}: '{field}' is required.")
    return value


def _number(row: dict[str, str], field: str, line: int, *, minimum: float = 0,
            maximum: float | None = None) -> float:
    raw = _required_text(row, field, line)
    try:
        value = float(raw.replace(",", "").replace("$", ""))
    except ValueError as exc:
        raise ValueError(f"Row {line}: '{field}' must be a number; received '{raw}'.") from exc
    if value < minimum or (maximum is not None and value > maximum):
        bounds = f"between {minimum} and {maximum}" if maximum is not None else f"at least {minimum}"
        raise ValueError(f"Row {line}: '{field}' must be {bounds}.")
    return value


def _iso_date(row: dict[str, str], field: str, line: int) -> str:
    raw = _required_text(row, field, line)
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError as exc:
        raise ValueError(f"Row {line}: '{field}' must use YYYY-MM-DD format.") from exc


def normalize_row(dataset: str, row: dict[str, str], line: int) -> tuple[Any, ...]:
    if dataset == "projects":
        return (
            _required_text(row, "project_id", line), _required_text(row, "name", line),
            _required_text(row, "business_unit", line), _required_text(row, "client", line),
            _required_text(row, "location", line), _required_text(row, "status", line),
            _number(row, "contract_value", line), _number(row, "budget", line),
            _number(row, "percent_complete", line, maximum=100),
            _iso_date(row, "start_date", line), _iso_date(row, "target_end_date", line),
            _required_text(row, "project_manager", line),
        )
    if dataset == "tasks":
        return (
            _required_text(row, "task_id", line), _required_text(row, "project_id", line),
            _required_text(row, "name", line), _required_text(row, "owner", line),
            _required_text(row, "status", line),
            _number(row, "percent_complete", line, maximum=100),
            _iso_date(row, "start_date", line), _iso_date(row, "due_date", line),
            _required_text(row, "priority", line),
        )
    if dataset == "costs":
        record_type = _required_text(row, "record_type", line).lower()
        if record_type not in {"actual", "committed"}:
            raise ValueError(f"Row {line}: 'record_type' must be 'actual' or 'committed'.")
        return (
            _required_text(row, "cost_id", line), _required_text(row, "project_id", line),
            _required_text(row, "cost_code", line), _required_text(row, "description", line),
            _required_text(row, "vendor", line), record_type,
            _number(row, "amount", line), _iso_date(row, "transaction_date", line),
        )
    raise ValueError("Dataset must be one of: projects, tasks, costs.")


def import_csv(connection: sqlite3.Connection, dataset: str, content: bytes,
               source_name: str = "uploaded.csv") -> dict[str, Any]:
    if dataset not in REQUIRED_COLUMNS:
        raise ValueError("Dataset must be one of: projects, tasks, costs.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("Upload exceeds the 2 MB limit.")
    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("CSV must be UTF-8 encoded.") from exc
    reader = csv.DictReader(io.StringIO(decoded))
    if not reader.fieldnames:
        raise ValueError("CSV is empty or missing a header row.")
    headers = {header.strip() for header in reader.fieldnames if header}
    missing = sorted(REQUIRED_COLUMNS[dataset] - headers)
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    normalized: list[tuple[Any, ...]] = []
    for line, row in enumerate(reader, start=2):
        if line > MAX_ROWS + 1:
            raise ValueError(f"CSV exceeds the {MAX_ROWS:,}-row limit.")
        cleaned = {str(key).strip(): value for key, value in row.items() if key is not None}
        if not any((value or "").strip() for value in cleaned.values()):
            continue
        normalized.append(normalize_row(dataset, cleaned, line))
    if not normalized:
        raise ValueError("CSV contains no data rows.")

    try:
        with connection:
            connection.executemany(UPSERTS[dataset], normalized)
            connection.execute(
                "INSERT INTO import_log(dataset, source_name, row_count, status) VALUES(?,?,?,'success')",
                (dataset, source_name[:255], len(normalized)),
            )
    except sqlite3.IntegrityError as exc:
        raise ValueError(f"Import rejected; no rows were saved. Check project references and unique IDs. Details: {exc}") from exc

    return {"dataset": dataset, "rows_imported": len(normalized), "source_name": source_name}
