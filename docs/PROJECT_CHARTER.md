# Project charter

## Purpose

Demonstrate an auditable banking data platform that handles changes incrementally and exposes reliability evidence suitable for a technical portfolio.

## Authorized delivery

The user authorized C04 transaction CDC on 2026-11-28 and then broadened implementation authorization with `oke langsung beresin aja semua deh biar sekaligus beres projectnya`. C04 through C10 may be implemented in sequence with individual evidence reports. Earlier C03 fixture scope and results remain unchanged. This authorization covers free local implementation and Databricks Free Edition verification where access is available. On 2026-12-05 the user explicitly requested the first GitHub upload of the complete C00-C10 project. That later request authorizes this portfolio publication, without implying paid infrastructure, production banking integration, real customer data, or Databricks deployment.

## Delivered scope and intended outcome

- Profile five public SQL Shed Parquet files and generate deterministic synthetic transaction changes using valid public-source identifiers.
- Preserve the source snapshot in five Bronze Delta tables. Provide repository implementations for Silver source-grain enrichment, transaction CDC, customer SCD Type 2, and Gold dimensional products.
- Demonstrate local data contracts, replay, quarantine, reconciliation, and recovery checks with raw evidence. Cloud integration beyond the completed Bronze run and small C04 SQL smoke test remains pending.
- Provide an offline Banking Data Reliability Control Tower, an operations runbook, and a GitHub Actions workflow definition. Hosted CI and live Databricks monitoring remain unverified.

## Constraints and exclusions

Prefer Databricks Free Edition and free local open-source tooling. Record feature availability and execution evidence per checkpoint. Local fallback evidence must be labeled as local. Do not create paid infrastructure, trials, or subscriptions without approval. The first GitHub publication is authorized by the user's 2026-12-05 request; merges and cloud deployments require separate scope.

The previous project's GCP, GCS, BigQuery, Kafka, Airflow, dbt, BI JISDOR, and Yahoo Finance stack is excluded. Production banking integration, real customer data, and automated sanctions adjudication are out of scope. Reference-data demonstrations must not be represented as compliance certification.

## Completion and acceptance

Each checkpoint requires a scoped implementation, executed checks, actual evidence, an honest status, and explicit user review. C01-C03 have technical PASS. C00 and C04-C10 retain MANUAL_REQUIRED status where cloud or hosted execution is part of acceptance. Local C07/C09 measurements are documented in `METRICS_PLAN.md`; cloud latency and end-to-end reliability targets have not been established.

## Risks to resolve at later checkpoints

| Risk | Required response |
| --- | --- |
| Free Edition features or quotas differ from the planned stack | Verify at time of use; document supported implementation or local fallback |
| SQL Shed identity, endpoint, access, and licensing are unclear | Obtain authoritative source details before building its connector |
| Source change ordering or delete semantics are unclear | Define contracts and test replay/correction rules before canonical state |
| Late events distort reporting and latency measures | Specify event-time and processing-time boundaries separately |
| Public reference sources change schema or access rules | Preserve retrieval metadata and validate contracts |
| Local and cloud evidence become mixed | Label execution environment on every relevant result |
