from datetime import date

from app.services.analytics import calculate_project_health


def test_project_health_flags_budget_and_schedule_risk():
    project = {
        "project_id": "P-1", "name": "Test Park", "business_unit": "General Contracting",
        "client": "Demo Client", "location": "McKinney TX", "status": "In Progress",
        "contract_value": 1_000_000, "budget": 800_000, "percent_complete": 50,
        "start_date": "2026-01-01", "target_end_date": "2027-01-01", "project_manager": "PM",
    }
    costs = [
        {"record_type": "actual", "amount": 500_000},
        {"record_type": "committed", "amount": 200_000},
    ]
    tasks = [
        {"status": "Blocked", "due_date": "2026-12-01", "name": "Utility approval"},
        {"status": "Done", "due_date": "2026-11-01", "name": "Survey"},
    ]
    result = calculate_project_health(project, costs, tasks, as_of=date(2026, 12, 27))

    assert result["actual_cost"] == 500_000
    assert result["committed_cost"] == 200_000
    assert result["overdue_tasks"] == 1
    assert result["blocked_tasks"] == 1
    assert result["health"] in {"Watch", "At Risk"}
    assert result["forecast_cost"] >= result["actual_cost"] + result["committed_cost"]
    assert any(risk["type"] == "Schedule" for risk in result["risks"])


def test_zero_actual_cost_does_not_divide_by_zero():
    project = {
        "project_id": "P-2", "name": "Planning Project", "business_unit": "Civil",
        "client": "Demo", "location": "Texas", "status": "Planning",
        "contract_value": 300_000, "budget": 250_000, "percent_complete": 0,
        "start_date": "2026-01-01", "target_end_date": "2027-01-01", "project_manager": "PM",
    }
    result = calculate_project_health(project, [], [], as_of=date(2026, 12, 27))
    assert result["cost_performance_index"] == 1
    assert result["forecast_cost"] == 250_000
    assert result["health"] == "On Track"
