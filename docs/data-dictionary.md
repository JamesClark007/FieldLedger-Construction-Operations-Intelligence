# Canonical data dictionary

## projects

| Column | Type | Meaning |
|---|---|---|
| project_id | string, primary key | Stable project identifier shared across imports |
| name | string | Project display name |
| business_unit | string | Operating company or construction discipline |
| client / location | string | Client and project location |
| status | string | Project lifecycle status |
| contract_value | decimal | Current contract value in demo currency (USD) |
| budget | decimal | Approved cost budget |
| percent_complete | 0–100 | Project-level completion percentage |
| start_date / target_end_date | ISO date | Baseline project dates |
| project_manager | string | Primary project manager label |

## tasks

| Column | Type | Meaning |
|---|---|---|
| task_id | string, primary key | Stable task identifier |
| project_id | foreign key | Parent project |
| name / owner | string | Work item and responsible owner |
| status | string | Open, In Progress, Blocked, Done, etc. |
| percent_complete | 0–100 | Task completion percentage |
| start_date / due_date | ISO date | Task dates |
| priority | string | Business priority label |

## costs

| Column | Type | Meaning |
|---|---|---|
| cost_id | string, primary key | Stable cost record identifier |
| project_id | foreign key | Parent project |
| cost_code | string | Cost-code/category reference |
| description / vendor | string | Human-readable record details |
| record_type | actual or committed | Actual cost or open commitment |
| amount | decimal | Non-negative amount in demo currency (USD) |
| transaction_date | ISO date | Source transaction/commitment date |

The canonical model is intentionally small. A production model should add company/entity, source-system IDs, sync timestamps, currency, tax, original and revised budgets, change-order status, commitment balance, cost-code dimensions and audit metadata.
