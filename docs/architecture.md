# Architecture and engineering decisions

## Boundaries

- `app/main.py`: HTTP transport, request validation and dependency wiring.
- `app/database.py`: SQLite schema and connection factory.
- `app/services/imports.py`: CSV parsing, canonicalization, validation, upsert SQL and ingestion log.
- `app/services/analytics.py`: deterministic, testable portfolio and project calculations.
- `app/services/ai_brief.py`: compact prompt context, Azure OpenAI adapter and offline rules-based fallback.
- `app/static/`: responsive browser UI; no frontend build tool is required.
- `data/`: synthetic seed records and import templates.

## Data flow and transaction boundary

An import is read in full, decoded as UTF-8, checked against an allowlisted dataset schema and normalized row by row. Only after all rows pass field-level validation does the service issue one `executemany` call inside a SQLite transaction. A foreign-key or uniqueness/database constraint failure rolls back the batch. The import log is written in the same transaction as the data.

The importer uses parameterized SQL and fixed SQL statements selected by a dataset allowlist. User-provided CSV values never become SQL identifiers or SQL fragments.

## Reconciliation and data quality

The current data quality score is deliberately simple: the percentage of projects that have at least one task and one cost record. It is a coverage metric, not a complete measure of correctness. A production pipeline should add source-to-target record counts, amount totals by project/cost code, duplicate detection, null-rate checks, status mapping checks, sync-lag metrics and exception queues.

## AI boundary

The application computes KPI values, cost projections and risk signals in Python. Azure OpenAI receives a compact JSON representation of those results and is instructed not to invent missing facts. If Azure configuration is absent or a call fails, the same endpoint returns an offline summary from the deterministic rules engine. AI output is advisory and must be reviewed before operational decisions.

## Reliability and security gaps to close before production

This is a local interview demo, not a production deployment. It does not implement user authentication, authorization, CSRF defenses, multi-tenant partitioning, PII classification, formal audit controls or production-grade secret rotation. Do not expose it publicly with real company information. Those controls belong in the production release plan.
