import sqlite3

import pytest

from app.database import SCHEMA
from app.services.imports import import_csv

PROJECT_CSV = b"""project_id,name,business_unit,client,location,status,contract_value,budget,percent_complete,start_date,target_end_date,project_manager
P-1,Test Park,General Contracting,Demo,Texas,In Progress,100000,80000,20,2026-01-01,2027-01-01,PM
"""
TASK_CSV = b"""task_id,project_id,name,owner,status,percent_complete,start_date,due_date,priority
T-1,P-1,Inspection,Owner,Open,0,2026-12-01,2026-12-29,High
"""


def setup_connection():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.executescript(SCHEMA)
    return connection


def test_import_projects_and_task_rows():
    connection = setup_connection()
    assert import_csv(connection, "projects", PROJECT_CSV)["rows_imported"] == 1
    assert import_csv(connection, "tasks", TASK_CSV)["rows_imported"] == 1
    assert connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 1


def test_bad_row_is_rejected_without_partial_write():
    connection = setup_connection()
    import_csv(connection, "projects", PROJECT_CSV)
    bad_csv = TASK_CSV.replace(b",0,2026-12-01", b",101,2026-12-01")
    with pytest.raises(ValueError, match="percent_complete"):
        import_csv(connection, "tasks", bad_csv)
    assert connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_unknown_project_reference_rolls_back_batch():
    connection = setup_connection()
    bad_csv = TASK_CSV.replace(b"P-1", b"DOES-NOT-EXIST")
    with pytest.raises(ValueError, match="Import rejected"):
        import_csv(connection, "tasks", bad_csv)
    assert connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_missing_columns_returns_actionable_error():
    connection = setup_connection()
    with pytest.raises(ValueError, match="Missing required columns"):
        import_csv(connection, "projects", b"project_id,name\nP-1,Test\n")
