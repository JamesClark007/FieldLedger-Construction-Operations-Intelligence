from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import date
from typing import Any


def _money(value: float) -> float:
    return round(float(value or 0), 2)


def calculate_project_health(project: dict[str, Any], cost_rows: list[dict[str, Any]],
                             task_rows: list[dict[str, Any]], as_of: date | None = None) -> dict[str, Any]:
    """Calculate transparent cost/schedule signals from project, cost and task records.

    Estimate-at-completion uses an earned-value CPI projection, floored by actual plus
    open commitments. It is a screening estimate, not a replacement for a PM's forecast.
    """
    as_of = as_of or date.today()
    budget = float(project["budget"])
    contract = float(project["contract_value"])
    progress = float(project["percent_complete"]) / 100.0
    actual = sum(float(row["amount"]) for row in cost_rows if row["record_type"] == "actual")
    committed = sum(float(row["amount"]) for row in cost_rows if row["record_type"] == "committed")
    earned_value = budget * progress
    cpi = earned_value / actual if actual > 0 and earned_value > 0 else 1.0
    ev_forecast = budget / cpi if cpi > 0 else budget
    projected_cost = max(ev_forecast, actual + committed)
    variance = budget - projected_cost
    variance_pct = (projected_cost - budget) / budget * 100 if budget > 0 else 0.0
    forecast_margin = (contract - projected_cost) / contract * 100 if contract > 0 else 0.0

    active_tasks = [t for t in task_rows if str(t["status"]).strip().lower() not in {"done", "complete", "completed", "closed"}]
    overdue = []
    blocked = []
    for task in active_tasks:
        due = date.fromisoformat(str(task["due_date"]))
        if due < as_of:
            overdue.append({**task, "days_late": (as_of - due).days})
        if str(task["status"]).strip().lower() in {"blocked", "on hold"}:
            blocked.append(task)
    overdue.sort(key=lambda item: item["days_late"], reverse=True)

    risks: list[dict[str, str]] = []
    if variance_pct >= 10:
        risks.append({"type": "Cost", "severity": "Critical", "title": "Forecast above approved budget",
                      "detail": f"Current forecast is {variance_pct:.1f}% above the approved budget.",
                      "action": "Review cost-code drivers, remaining quantities and subcontractor exposure."})
    elif variance_pct >= 5:
        risks.append({"type": "Cost", "severity": "High", "title": "Budget pressure emerging",
                      "detail": f"Current forecast is {variance_pct:.1f}% above the approved budget.",
                      "action": "Validate the estimate at completion with the project manager."})
    if overdue:
        worst = overdue[0]
        severity = "Critical" if worst["days_late"] >= 14 or len(overdue) >= 3 else "High"
        risks.append({"type": "Schedule", "severity": severity, "title": f"{len(overdue)} overdue task{'s' if len(overdue) != 1 else ''}",
                      "detail": f"{worst['name']} is {worst['days_late']} days past due.",
                      "action": "Confirm owner, blocker and recovery date; escalate any critical-path impact."})
    if blocked:
        risks.append({"type": "Execution", "severity": "High", "title": f"{len(blocked)} blocked task{'s' if len(blocked) != 1 else ''}",
                      "detail": ", ".join(str(task["name"]) for task in blocked[:2]),
                      "action": "Resolve dependencies and record the decision owner."})

    if any(r["severity"] == "Critical" for r in risks):
        health = "At Risk"
    elif risks:
        health = "Watch"
    else:
        health = "On Track"

    return {
        **project,
        "actual_cost": _money(actual),
        "committed_cost": _money(committed),
        "earned_value": _money(earned_value),
        "cost_performance_index": round(cpi, 2),
        "forecast_cost": _money(projected_cost),
        "budget_variance": _money(variance),
        "budget_variance_pct": round(variance_pct, 1),
        "forecast_margin_pct": round(forecast_margin, 1),
        "overdue_tasks": len(overdue),
        "blocked_tasks": len(blocked),
        "open_tasks": len(active_tasks),
        "health": health,
        "risks": risks,
        "overdue_task_details": overdue,
    }


def get_project_metrics(connection: sqlite3.Connection, as_of: date | None = None) -> list[dict[str, Any]]:
    projects = [dict(row) for row in connection.execute("SELECT * FROM projects ORDER BY target_end_date")]
    costs_by_project: dict[str, list[dict[str, Any]]] = defaultdict(list)
    tasks_by_project: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in connection.execute("SELECT * FROM costs"):
        costs_by_project[row["project_id"]].append(dict(row))
    for row in connection.execute("SELECT * FROM tasks"):
        tasks_by_project[row["project_id"]].append(dict(row))
    return [
        calculate_project_health(p, costs_by_project[p["project_id"]], tasks_by_project[p["project_id"]], as_of)
        for p in projects
    ]


def build_dashboard(connection: sqlite3.Connection, as_of: date | None = None) -> dict[str, Any]:
    projects = get_project_metrics(connection, as_of)
    risks = []
    for project in projects:
        for risk in project["risks"]:
            risks.append({"project_id": project["project_id"], "project": project["name"], **risk})
    severity_rank = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    risks.sort(key=lambda item: (severity_rank.get(item["severity"], 9), item["project"]))

    total_contract = sum(float(p["contract_value"]) for p in projects)
    total_budget = sum(float(p["budget"]) for p in projects)
    total_forecast = sum(float(p["forecast_cost"]) for p in projects)
    active_count = sum(1 for p in projects if str(p["status"]).lower() not in {"complete", "closed"})
    overdue_total = sum(int(p["overdue_tasks"]) for p in projects)
    critical_count = sum(1 for risk in risks if risk["severity"] == "Critical")

    unit_map: dict[str, dict[str, Any]] = defaultdict(lambda: {"business_unit": "", "projects": 0, "contract_value": 0.0, "forecast_cost": 0.0})
    for project in projects:
        unit = project["business_unit"]
        unit_map[unit]["business_unit"] = unit
        unit_map[unit]["projects"] += 1
        unit_map[unit]["contract_value"] += float(project["contract_value"])
        unit_map[unit]["forecast_cost"] += float(project["forecast_cost"])

    import_row = connection.execute("SELECT dataset, source_name, row_count, imported_at FROM import_log ORDER BY import_id DESC LIMIT 1").fetchone()
    counts = {
        "projects": connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0],
        "tasks": connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0],
        "cost_records": connection.execute("SELECT COUNT(*) FROM costs").fetchone()[0],
    }
    linked_projects = connection.execute("""SELECT COUNT(DISTINCT p.project_id) FROM projects p
        WHERE EXISTS(SELECT 1 FROM tasks t WHERE t.project_id=p.project_id)
        AND EXISTS(SELECT 1 FROM costs c WHERE c.project_id=p.project_id)""").fetchone()[0]
    quality = round((linked_projects / counts["projects"]) * 100) if counts["projects"] else 100

    return {
        "as_of": (as_of or date.today()).isoformat(),
        "kpis": {
            "active_projects": active_count,
            "contract_value": _money(total_contract),
            "forecast_cost": _money(total_forecast),
            "forecast_margin_pct": round((total_contract - total_forecast) / total_contract * 100, 1) if total_contract else 0,
            "critical_risks": critical_count,
            "overdue_tasks": overdue_total,
            "portfolio_budget": _money(total_budget),
        },
        "projects": projects,
        "risks": risks,
        "business_units": sorted(
            [{**value, "contract_value": _money(value["contract_value"]), "forecast_cost": _money(value["forecast_cost"])}
             for value in unit_map.values()], key=lambda item: item["contract_value"], reverse=True
        ),
        "data_quality": {"score": quality, "counts": counts, "projects_with_cost_and_schedule_data": linked_projects,
                         "last_import": dict(import_row) if import_row else None},
    }
