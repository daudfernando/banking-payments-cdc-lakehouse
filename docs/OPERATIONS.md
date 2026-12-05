# Operations and governance runbook

## Execution boundary

The local CI workflow validates public source contracts and the deterministic CDC reference model. It does not execute Delta Lake, Databricks notebooks, Lakeflow Jobs, or dashboard refreshes. A passing GitHub Actions run is not evidence of cloud processing.

Databricks uses the existing `workspace.default` Unity Catalog namespace only after the operator verifies access. Production-like execution should use a dedicated catalog/schema and a separate Volume for fixture inputs. The current C04 fixture upload is isolated in `/Volumes/workspace/default/sqlshed_raw/c04_fixtures/`; SQL Shed raw Parquet files are at the Volume root.

## Suggested Lakeflow Job sequence

Create a job in Databricks Jobs & Pipelines only after each task's notebook succeeds interactively. Use explicit task dependencies:

1. C02 Bronze bootstrap: five SQL Shed Parquet files, same source batch ID, complete same-batch rerun returns `SKIP`.
2. C04 transaction CDC and customer SCD2: run the full fixture verifier. It must print `C04_FULL_FIXTURE_PASS` and unchanged replay counts.
3. C05 SQL Shed Silver enrichment: read the five Bronze tables, preserve 320,000 transaction rows, and record 163,900 lifecycle warnings for the frozen snapshot.
4. C06 Gold products: create four snapshot dimensions, the 320,000-row transaction fact, and daily currency metrics; rerun must return `SKIP`.
5. C07 quality/reconciliation task: compare Delta table counts, source hashes, quarantine reasons, and per-currency signed totals with the local audit evidence. Persist run ID, input hash, UTC start/end times, and residual by currency in a quality ledger before enabling alerts.

Use a job-level failure policy that stops downstream tasks if an upstream assertion fails. Set a finite timeout and keep retries bounded; retries are safe only for idempotent tasks. Do not schedule the job until the interactive run and replay checks pass. Free Edition feature and quota availability must be checked in the account at deployment time. No job has been created or scheduled by this runbook.

## Access and data handling

- Use synthetic or CC0 public inputs only. Never upload credentials, real customer data, or account exports.
- Grant only the required catalog/schema/Volume and table privileges to a job identity if the Free Edition account supports those controls; record the actual grants and principal in the run evidence. Do not broaden access merely to make a test pass.
- Keep raw source immutable and use distinct table names for smoke tests and full fixtures. Replays must not replace event history.
- Treat similar card payments as review flags. The 535 C01 adjacent pairs remain valid source rows unless separate business evidence proves otherwise.
- Treat SQL Shed `posted_at` as timezone-naive; do not label its derived date as UTC or a bank business date.
- Preserve quarantine payloads and reasons, while excluding them from current-state and Gold facts until reviewed.

## Recovery

If a Delta task fails, record the job run ID, failing statement, target table version, and input fixture hash. Check whether history, current state, quarantine, and customer SCD2 were partially written before rerunning. Customer SCD2 close and append are separate writes in the C04 helper; if the close succeeded and append failed, restore the prior table version or repair the missing current row from the accepted change before replay. Compare final state and history against the uninterrupted fixture oracle. Never mark recovery successful from row counts alone.
