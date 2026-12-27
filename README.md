# FieldLedger — Construction Operations Intelligence

**A practical data-engineering and AI portfolio project for construction operations.**

FieldLedger brings project register data, schedule tasks, actual costs and open commitments into one local data model. It calculates explainable cost and schedule signals, provides a project-level drill-down, and creates an executive operations brief from the current portfolio.

> **Portfolio-demo disclaimer:** This is an independent interview project. All sample projects, clients, people, amounts and transactions are synthetic. It is not affiliated with, endorsed by, or connected to Millis Development & Construction or any real contractor. No private company data or credentials are included.

## Why this problem

Multi-company contractors often have project information spread across accounting exports, schedules and operational spreadsheets. The practical problem is not simply displaying another dashboard: it is establishing a dependable data contract, validating records before they enter reporting, identifying mismatches and giving project managers a useful next action.

FieldLedger is designed around construction work such as parks, bridges, amenity centers, civil/sitework and commercial landscaping. The business-unit field is deliberately configurable, so a group can compare unlike project types without forcing every operating company into the same workflow.

## What it demonstrates

| Job requirement | FieldLedger implementation |
|---|---|
| Own a problem end to end | Business problem, data model, API, UI, tests, operating notes and demo script |
| Clarify business rules | Explicit import contracts, cost/schedule rules, assumptions and validation errors |
| Build data pipelines | CSV ingestion for projects, tasks, actual costs and commitments; SQLite persistence; import log |
| Keep reporting accurate | Type/range/date checks, foreign-key checks, transactional imports and deterministic calculations |
| Connect business systems | Adapter-ready canonical schema and documented Azure/ERP integration path; CSV is the working source adapter in this demo |
| Reproduce and diagnose problems | API health endpoint, validation messages, project-level cost/task drill-down and test cases |
| Apply AI practically | Azure OpenAI integration is optional; grounded prompts use current portfolio metrics; deterministic fallback works offline |
| Cybersecurity awareness | Environment-based secrets, no committed credentials, upload limits, strict dataset allowlists and SQL parameterization |

## Feature tour

- **Portfolio overview:** contract value, forecast margin, critical signals and overdue tasks.
- **Business-unit exposure:** compares contract value with forecast cost by operating unit.
- **Risk register:** highlights forecast budget pressure, overdue tasks and blocked work, with suggested follow-up actions.
- **Project drill-down:** inspect actuals, commitments, task owners, due dates and the calculation behind a risk signal.
- **Data ingestion:** import project, task and cost CSV files. Imports are validated and committed as a unit; an invalid row rejects the batch.
- **Data health:** shows basic coverage across project, schedule and cost records, plus the latest ingestion event.
- **Operations brief:** creates a management readout from current portfolio facts. With Azure OpenAI configured, a language model can phrase and prioritize the analysis; without it, the rules-based engine still produces a useful result.
- **API documentation:** FastAPI's interactive OpenAPI page is available at `/docs`.

## Run it locally

Requires Python 3.10 or newer.

```bash
# 1. Extract the project and enter its folder
cd fieldledger

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Start the app
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000**. The database is created at `.data/fieldledger.db` and the synthetic sample dataset is loaded on first start. The seed runs only when the projects table is empty. To start with a clean demo, stop the server and delete `.data/fieldledger.db`.

### Optional Azure OpenAI setup

The application does not require an API key. To enable Azure OpenAI:

```bash
cp .env.example .env
```

Set `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_API_VERSION` and `AZURE_OPENAI_DEPLOYMENT` in your environment. For a local shell, export them before starting Uvicorn, or use your preferred dotenv loader. **Do not commit `.env` or place real credentials in source code.** The code uses Azure OpenAI chat completions and sends a compact portfolio metrics/risk context—not the underlying vendor transaction descriptions.

### Docker

```bash
docker build -t fieldledger .
docker run --rm -p 8000:8000 -v fieldledger-data:/app/.data fieldledger
```

## Importing your own CSV exports

Use the three sample files in `data/` as templates. The header names are part of the contract and must be preserved.

1. Import `projects.csv` first.
2. Import `tasks.csv` and `costs.csv` after their referenced projects exist.
3. Reimporting an existing ID updates that record; it does not create a duplicate.
4. Each upload is limited to 2 MB and 2,000 rows. A bad row or unknown project reference rejects the entire batch.

API endpoints:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Database and AI configuration health |
| GET | `/api/dashboard` | Portfolio KPIs, project metrics, risk register and data quality |
| GET | `/api/projects` | Project list; optional `?q=` search |
| GET | `/api/projects/{project_id}` | Project, task and cost detail |
| POST | `/api/import/projects` | Upload project CSV (`multipart/form-data`, field `file`) |
| POST | `/api/import/tasks` | Upload schedule task CSV |
| POST | `/api/import/costs` | Upload actual/commitment cost CSV |
| POST | `/api/brief` | Generate a portfolio operations brief |
| POST | `/api/assistant` | Ask a question grounded in current portfolio data; JSON body: `{"question":"..."}` |
| GET | `/api/activity` | Most recent ingestion events |

## Business rules and calculation assumptions

The model intentionally makes its first-pass rules inspectable. They are screening signals for a project manager—not certified accounting, scheduling or earned-value reports.

### Financials

- `actual_cost` is the sum of cost rows where `record_type = actual`.
- `committed_cost` is the sum of cost rows where `record_type = committed`.
- `earned_value = approved_budget × percent_complete`.
- `CPI = earned_value ÷ actual_cost`. If actual cost or earned value is zero, CPI defaults to 1.0 so that a project with no actual cost does not divide by zero.
- `EAC = max(approved_budget ÷ CPI, actual_cost + committed_cost)`.
- `budget_variance_pct = (EAC − approved_budget) ÷ approved_budget × 100`.
- Forecast margin is calculated as `(contract_value − EAC) ÷ contract_value × 100`.

In production, the team should align these definitions with the controller and project managers: earned-value progress may need cost-code weighting; commitments may need remaining-balance logic; approved change orders, pending changes, allowances, retainage, tax, contingency and stored materials may need separate fields. FieldLedger documents the current assumption rather than hiding it.

### Schedule and risk

- A task is overdue when its due date is before the dashboard date and its status is not Done, Complete, Completed or Closed.
- Blocked and On Hold tasks are separately surfaced.
- Cost forecast at least 10% above budget or a task at least 14 days late / three or more overdue tasks creates a Critical signal.
- Cost forecast 5–10% above budget or less severe overdue/blocked work creates a High signal.
- A project is At Risk when it has at least one Critical signal, Watch when it has non-critical signals, and On Track otherwise.

These thresholds are demo defaults. A real release should use thresholds agreed with the operations team and add project-type-specific calendars, float, critical-path and procurement lead-time rules.

## Architecture

```text
ERP / accounting exports      Project schedules / PM tools
          |                              |
          +---------- CSV adapters ------+
                         |
                  FastAPI ingestion
             validate · normalize · upsert
                         |
                    SQLite store
         projects · tasks · costs · import_log
                         |
              Analytics / risk service
       earned value · forecast · overdue · blockers
                         |
              FastAPI read / write API
                   /           \
          Operations UI       AI brief service
          (HTML/CSS/JS)       (Azure OpenAI optional)
```

Key design choices:

- A canonical project/task/cost model decouples reporting from source-system column names.
- CSV ingestion is an adapter, not the canonical data architecture. An ERP adapter should map source fields into the same import contract.
- SQLite keeps the demo zero-infrastructure and easy to run. For multiple concurrent users in a company environment, move persistence to Azure SQL or PostgreSQL.
- AI is downstream of deterministic data calculations. The model narrates facts already computed by the application; it does not own financial arithmetic.
- The API layer separates data ingestion, business logic and presentation so the UI can be replaced without rewriting calculations.

## Tests

```bash
pytest -q
```

The test suite covers the cost/schedule rules, CSV contract validation, transactional failure on invalid references and API behavior.

## Next production increments

1. Interview operations, accounting and project management users; confirm project IDs, cost-code hierarchy, percent-complete source, change-order behavior and task status mappings.
2. Add source adapters for the actual ERP and project management systems, with incremental sync, watermarking, retry/dead-letter handling and reconciliation totals.
3. Deploy behind Microsoft Entra ID authentication and role-based access; store service credentials in Azure Key Vault and use managed identity wherever possible.
4. Replace SQLite with Azure SQL; place source extracts in Azure Blob Storage; use Azure Functions or Data Factory for scheduled orchestration and Azure Monitor / Application Insights for observability.
5. Add row-level access rules, audit history, data retention, approval workflow and a documented data owner for each field.
6. Evaluate the AI assistant with a curated set of real business questions and expected answers before exposing it broadly.

## Interview demo flow (3–4 minutes)

1. Open the dashboard and explain that project cost arithmetic is deterministic, not left to a language model.
2. Point to a flagged project and open it. Walk through actual cost, commitments, percent complete and the EAC/CPI assumptions.
3. Show an overdue/blocked task and explain how the signal translates into a concrete follow-up for a project manager.
4. Generate the portfolio brief. Explain that Azure OpenAI is optional; the same application remains useful without it.
5. Import one of the provided CSVs. Mention validation, foreign keys, upsert behavior and transaction rollback.
6. Open `/docs` and show the API contract and test suite.

**Honest positioning:** This portfolio demonstrates Python, SQL/SQLite, API design, data validation, test-driven business logic, AI integration patterns and a practical Azure migration plan. The Azure deployment and live ERP connectors are design targets, not implemented integrations in this local demo.
