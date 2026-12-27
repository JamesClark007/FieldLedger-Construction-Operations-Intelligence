# Interview demo notes

## Opening

"I built FieldLedger around a common construction operations problem: project, schedule and cost data live in different exports, but a project manager needs one trustworthy picture. I started by making the data contract and business rules explicit, then built ingestion, calculations, a user interface and a grounded AI reporting layer."

## Walkthrough

1. **Data model:** show the three import contracts. Projects are loaded before child task/cost records; stable IDs and foreign keys protect joins.
2. **Pipeline:** import a modified CSV with a bad percent complete or unknown project ID. Explain that validation catches it and the transaction is rejected rather than partially writing the batch.
3. **Analytics:** open a project. Explain the current CPI/EAC assumption and that a real release would validate the rules with project managers and accounting.
4. **Risk register:** show late/blocked work and forecast cost pressure. Ask whether these are the right thresholds for each business unit.
5. **AI:** generate the brief. Explain that Python calculates the numbers; Azure OpenAI only summarizes the supplied facts. Offline mode is intentionally supported.
6. **Scale path:** explain how the CSV adapter becomes ERP/project-system connectors and SQLite moves to Azure SQL, with Entra ID, Key Vault, monitoring and reconciliation.

## Questions to ask the interviewer

- Which system is the source of truth for project financials, commitments and schedule status today?
- Where does the team lose the most time to rekeying or reconciling data?
- Which reports do project managers, accounting and leadership need to trust every morning?
- What is the most common data-quality issue: duplicate project IDs, stale updates, mismatched cost codes, missing commitments or inconsistent status labels?
- How do you currently validate a new automation with the people who will use it?

## If asked what is real versus simulated

"The Python API, SQLite data model, CSV pipeline, rule calculations, browser UI, tests and optional Azure OpenAI adapter are implemented. All included records are synthetic. I have not connected to Millis's ERP or PM tools, and I have not deployed this to Azure. I would start by mapping your actual source systems and validating these business rules with the people who own the process."
