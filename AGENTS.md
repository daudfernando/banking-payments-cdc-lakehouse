# Repository working agreement

## Purpose and current scope

Build **Banking Data Reliability & CDC Lakehouse** through explicitly approved checkpoints. On 2026-11-28 the user broadened authorization with `oke langsung beresin aja semua deh biar sekaligus beres projectnya`. C04 through C10 may now be implemented in sequence, preserving separate scope, tests, evidence, and status for each checkpoint. On 2026-12-05 the user separately authorized uploading the complete C00-C10 project to GitHub as its first publication. No paid infrastructure, production banking integration, or real customer data is implied.

User explanations must be in Indonesian. Code and portfolio documentation must use professional English.

## Mandatory checkpoint workflow

1. Read this file, inspect the repository, and read the previous checkpoint report before changing anything.
2. Implement only the checkpoint explicitly requested by the user. C00 through C10 are identifiers; use two-digit filenames such as `C00.md`.
3. Start each checkpoint by stating its scope, proposed files, and test acceptance criteria.
4. Implement the smallest testable component. Do not build later checkpoints in advance.
5. Explain the impact before modifying files belonging to an earlier checkpoint.
6. Run available checks and record exact commands, actual results, and evidence in `docs/checkpoints/CXX.md` using `_TEMPLATE.md`.
7. Never mark PASS without executing the relevant tests. Distinguish automated checks from manual verification and cloud evidence.
8. For errors, identify the root cause, affected file, and smallest corrective change. Preserve unresolved limitations.
9. Ask for explicit checkpoint approval after reporting, then STOP unless the user has already explicitly authorized subsequent checkpoint work in the same session. PASS is a technical result, not permission to proceed by itself.
10. Do not start the next checkpoint without explicit user authorization for its scope. Record the actual approval wording and date; never infer approval from silence. The 2026-11-28 authorization covers C04 through C10 implementation in sequence.
11. If required account access is unavailable, provide manual steps and stop the dependent work. Use BLOCKED or MANUAL_REQUIRED as appropriate.

## Cost, access, and Git boundaries

- Prefer Databricks Free Edition, Python, PostgreSQL, and free open-source tools.
- Do not create paid resources, activate trials, create AWS/Azure subscriptions, or deploy anything that may incur costs without explicit approval.
- Do not push, merge, or deploy to the cloud without explicit approval. The 2026-12-05 request authorizes the first GitHub publication of this complete project; it does not authorize unrelated repositories, merges, or Databricks deployment.
- Verify feature availability when a checkpoint needs it. Label a local fallback as local; never claim it is a cloud implementation.
- Do not add GCP, GCS, BigQuery, Kafka, Airflow, dbt, BI JISDOR, or Yahoo Finance to this project.
- Never commit credentials, account exports, real banking/customer data, or local environment files. Use synthetic or appropriately licensed public inputs.

## Reliability and evidence rules

- Separate technical duplicate events from suspected duplicate business payments. Similar amount, merchant, and time are not sufficient grounds to delete a payment.
- Preserve auditable customer history and corrections/cancellations when their implementation is authorized.
- KPI thresholds are targets until measured. Never invent row counts, benchmark improvements, screenshots, deployment results, or Databricks output.
- Document source semantics, replay behavior, reconciliation boundaries, and limitations before claiming correctness.
- Do not claim AWS, Azure DevOps, Microsoft Fabric, or job-specific experience without tested evidence.

## Required final report

Include work summary, file changes, execution commands, actual test results, expected output, self-verification steps, unresolved errors/limitations, checkpoint status, and a question asking for approval. Stop after the report.

## Navigation

- `docs/PROJECT_CHARTER.md`: scope and delivery boundaries.
- `docs/checkpoints/README.md`: proposed roadmap and approval ledger.
- `docs/checkpoints/_TEMPLATE.md`: checkpoint reporting contract.
- `docs/METRICS_PLAN.md`: measurement definitions, not results.
- `docs/DECISION_LOG.md`: decisions and unresolved questions.
