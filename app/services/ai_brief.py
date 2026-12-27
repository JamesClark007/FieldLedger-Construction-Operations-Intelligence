from __future__ import annotations

import json
import os
from typing import Any


def _context(dashboard: dict[str, Any]) -> str:
    compact_projects = []
    for project in dashboard["projects"]:
        compact_projects.append({
            "id": project["project_id"], "name": project["name"],
            "business_unit": project["business_unit"], "status": project["status"],
            "percent_complete": project["percent_complete"],
            "budget": project["budget"], "forecast_cost": project["forecast_cost"],
            "budget_variance_pct": project["budget_variance_pct"],
            "overdue_tasks": project["overdue_tasks"], "blocked_tasks": project["blocked_tasks"],
            "health": project["health"],
        })
    return json.dumps({"as_of": dashboard["as_of"], "kpis": dashboard["kpis"],
                       "projects": compact_projects, "risks": dashboard["risks"][:12]}, indent=2)


def _fallback(dashboard: dict[str, Any], question: str | None = None) -> dict[str, str]:
    kpis = dashboard["kpis"]
    projects = dashboard["projects"]
    critical = [risk for risk in dashboard["risks"] if risk["severity"] == "Critical"]
    watch = [risk for risk in dashboard["risks"] if risk["severity"] == "High"]
    largest_overrun = sorted(projects, key=lambda item: item["budget_variance_pct"], reverse=True)
    lines = [
        f"As of {dashboard['as_of']}, the demo portfolio contains {kpis['active_projects']} active projects "
        f"with ${kpis['contract_value']:,.0f} in contract value.",
        f"The current screening forecast is ${kpis['forecast_cost']:,.0f} against "
        f"${kpis['portfolio_budget']:,.0f} in approved budgets, for a forecast portfolio margin of "
        f"{kpis['forecast_margin_pct']:.1f}%.",
        f"There are {kpis['critical_risks']} critical risk signals and {kpis['overdue_tasks']} overdue tasks.",
        "",
        "Recommended attention:",
    ]
    if critical:
        for risk in critical[:3]:
            lines.append(f"• {risk['project']}: {risk['title']} — {risk['detail']} Next: {risk['action']}")
    else:
        lines.append("• No critical signals are currently detected by the screening rules.")
    if watch:
        risk = watch[0]
        lines.append(f"• Follow up: {risk['project']} — {risk['title']}. {risk['action']}")
    if largest_overrun and largest_overrun[0]["budget_variance_pct"] > 0:
        project = largest_overrun[0]
        lines.append(f"• Highest forecast variance: {project['name']} at {project['budget_variance_pct']:.1f}% "
                     f"above budget (screening estimate).")
    lines.extend([
        "",
        "Suggested next step: review the highest-risk project's cost-code detail and blocked/overdue task owners "
        "with its project manager before changing the forecast.",
        "",
        "Method note: forecast cost is an earned-value CPI projection, floored by actual plus committed cost. "
        "It is a triage signal, not an approved estimate at completion. Validate quantities, change orders, "
        "contingency and remaining commitments with the project team.",
    ])
    return {"answer": "\n".join(lines), "mode": "Rules-based analysis (no external AI service configured)"}


def generate_brief(dashboard: dict[str, Any], question: str | None = None) -> dict[str, str]:
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip()
    api_key = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT", "").strip()
    api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21").strip()
    if not (endpoint and api_key and deployment):
        return _fallback(dashboard, question)

    try:
        from openai import AzureOpenAI
        client = AzureOpenAI(azure_endpoint=endpoint, api_key=api_key, api_version=api_version, timeout=20.0)
        user_prompt = question or "Write an executive portfolio brief with the three most important actions."
        completion = client.chat.completions.create(
            model=deployment,
            temperature=0.2,
            messages=[
                {"role": "system", "content": (
                    "You are a construction operations analyst. Use only the supplied project data. "
                    "Do not invent facts, owners, dates, causes, contract terms or completed integrations. "
                    "Distinguish observed data from hypotheses. Explain that forecast estimates are screening signals. "
                    "Write for project managers and executives, with clear next actions and plain language."
                )},
                {"role": "user", "content": f"Question: {user_prompt}\n\nCurrent portfolio data (JSON):\n{_context(dashboard)}"},
            ],
        )
        answer = completion.choices[0].message.content or "The AI service returned an empty response."
        return {"answer": answer, "mode": f"Azure OpenAI · {deployment}"}
    except Exception:
        # Keep the core app usable if the optional AI dependency or cloud service is unavailable.
        fallback = _fallback(dashboard, question)
        fallback["mode"] = "Rules-based fallback (Azure OpenAI unavailable)"
        return fallback
