# Azure deployment blueprint (planned, not deployed)

This repository's application is runnable locally. The following is a target architecture and implementation checklist for a company environment; it is not a claim that the demo has already been deployed to Azure or connected to a live ERP.

```text
Microsoft Entra ID
       |
Azure App Service / Container Apps ---- Application Insights
       |
FastAPI application
   |       |          |
Azure SQL  Key Vault  Azure OpenAI
   |
Blob Storage (raw source extracts)
   |
Data Factory / Azure Functions (scheduled ingestion)
```

## Suggested phased delivery

1. **Identity and secrets:** Entra ID sign-in, role-based access for PM/accounting/leadership, managed identity, Key Vault. Never store cloud credentials in Git.
2. **Persistence:** provision Azure SQL with private networking; migrate SQLite entities and enforce tenant/business-unit access using an agreed security model.
3. **Landing zone:** store source exports in Blob Storage with retention and source lineage. Use Data Factory or Functions to run incremental ingestion and capture watermarks.
4. **Observability:** Application Insights traces, structured logs, failed-import queue, reconciliation metrics and alerts for stale sources.
5. **AI:** deploy an approved Azure OpenAI model, use a private endpoint where required, apply prompt and output logging policy, evaluate grounded answers and limit data sent to the model.
6. **Release:** build and scan the container in CI, deploy to a test slot, run smoke/reconciliation checks, obtain stakeholder sign-off and promote to production.

## Questions to resolve with stakeholders

- Which ERP/accounting, project-management, document and scheduling systems are authoritative?
- What uniquely identifies a project across operating companies and source tools?
- Are budget, committed cost, actual cost, pending change and estimate-at-completion stored at project or cost-code level?
- Which progress measure is reliable for earned value, and who owns it?
- Which schedules include calendars, dependencies, float and critical path?
- How should intercompany work, shared equipment, overhead, tax and subcontractor commitments be attributed?
- Which roles may see contract value, vendor pricing, employee names and client-specific data?
- What latency is acceptable: near-real-time, hourly, daily or close-of-business?
