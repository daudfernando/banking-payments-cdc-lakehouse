# Banking Data Reliability & CDC Lakehouse

[![Banking lakehouse checks](https://github.com/daudfernando/banking-payments-cdc-lakehouse/actions/workflows/ci.yml/badge.svg)](https://github.com/daudfernando/banking-payments-cdc-lakehouse/actions/workflows/ci.yml)

An evidence-driven data engineering portfolio project for banking transaction snapshots and deterministic change events. It uses the public [SQL Shed Banking Transactions dataset](https://sqlshed.com/practice-datasets/banking-transactions/), Python, PySpark, and Delta Lake. Each checkpoint separates tested behavior from implementation that still needs a cloud run.

![Banking CDC lakehouse data flow with technology logos and three connected processing lanes](docs/images/banking-cdc-linkedin.png)

The [LinkedIn-ready PNG](docs/images/banking-cdc-linkedin.png) is 2400 × 1350 pixels. An [editable SVG](docs/images/architecture.svg), [offline diagram builder](scripts/build_architecture_diagram.py), and [brand asset credits](docs/images/BRAND_SOURCES.md) are included. Solid arrows identify observed steps within a lane; dashed arrows identify prepared Spark processing awaiting a full cloud run. The quality and recovery measures join in the local evidence ledger.

## Executive summary

| Decision question | Evidence-backed answer |
| --- | --- |
| What data is modeled? | Five public SQL Shed Parquet tables, including **320,000 transactions**, plus a fixed-seed CDC fixture with **130 valid** and **6 invalid** records. |
| How are changes controlled? | Immutable event identities, sequence-guarded current state, tombstones, quarantine, and customer SCD Type 2 are implemented with local contract/replay tests. |
| What has run in Databricks? | The five-table Bronze bootstrap passed in Databricks Free Edition; a small C04 Delta SQL smoke scenario also passed. |
| What is the current acceptance gap? | Full-fixture C04 Spark execution, C05-C09 cloud integration, Lakeflow, and live monitoring still require observed results. |

The project has **41 passing local project tests**, a [successful hosted GitHub Actions run](https://github.com/daudfernando/banking-payments-cdc-lakehouse/actions/runs/47470660643), and a measured offline reliability dashboard. These results support the implementation claims above; they do not establish an end-to-end cloud service level.

## Architecture and status

| Area | What the repository contains | Verification boundary |
| --- | --- | --- |
| Source profiling | Resilient downloader, actual schema and quality audit, source contracts | [C01 PASS](docs/checkpoints/C01.md) |
| Bronze Delta | Five source-preserving tables, ingestion metadata, controlled bootstrap | [C02 PASS](docs/checkpoints/C02.md) in Databricks Free Edition |
| CDC fixtures | Fixed-seed generator, invalid cases, expected transaction states | [C03 PASS](docs/checkpoints/C03.md) locally |
| CDC and SCD Type 2 | Immutable event history, quarantine, sequence-guarded state, customer versions | [C04 MANUAL_REQUIRED](docs/checkpoints/C04.md): local tests and a small Delta SQL smoke run; full Spark fixture result unobserved |
| Silver and Gold | Source-grain enrichment; fact, dimensions, and daily currency aggregate | [C05](docs/checkpoints/C05.md) / [C06](docs/checkpoints/C06.md): local contracts pass; cloud runs pending |
| Reliability | Reconciliation audit, replay recovery, offline Control Tower | [C07](docs/checkpoints/C07.md) / [C09](docs/checkpoints/C09.md) / [C10](docs/checkpoints/C10.md): measured locally; cloud monitoring pending |
| Delivery | GitHub Actions workflow and operations runbook | [C08 MANUAL_REQUIRED](docs/checkpoints/C08.md): hosted CI passed; Lakeflow Job and access controls pending |

The [checkpoint ledger](docs/checkpoints/README.md) records the technical status and approval history. A local test result does not establish Databricks end-to-end success.

## Reproduce the local evidence

Use Python 3.12 or newer from the repository root. Local verification used Python 3.14.5; the workflow specifies Python 3.12. Raw Parquet files go under `data/raw/sqlshed/` and are ignored by Git.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-ci.txt
.venv\Scripts\python.exe ingestion/sqlshed_loader.py --download
.venv\Scripts\python.exe ingestion/transaction_generator.py
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.venv\Scripts\python.exe -B scripts/audit_reliability.py
.venv\Scripts\python.exe -B scripts/benchmark_recovery.py
```

Expected local results for the frozen fixture: `LOCAL_RELIABILITY_PASS`, 130 event-history rows, 60 current transaction states, six quarantined records, and `LOCAL_RECOVERY_PASS`. Timing values vary by machine. The audit writes [C07 JSON evidence](docs/checkpoints/evidence/C07-quality.json); the benchmark writes [C09 JSON evidence](docs/checkpoints/evidence/C09-baseline.json).

To build the offline dashboard from the generated evidence, run:

```powershell
.venv\Scripts\python.exe -B scripts/build_control_tower.py
```

Open `artifacts/control_tower.html` locally. This generated file is ignored by Git; the builder and its evidence are tracked. The [operations runbook](docs/OPERATIONS.md) describes the cloud verification sequence and recovery checks.

## Repository guide

| Path | Purpose |
| --- | --- |
| `ingestion/` | Public-source acquisition and deterministic CDC fixture generation |
| `lakehouse/bronze/`, `lakehouse/silver/`, `lakehouse/gold/`, `lakehouse/cdc/` | Delta and PySpark implementation by data layer |
| `scripts/` | Environment audit, reliability and recovery measurement, dashboard builder |
| `tests/` | Source, contract, CDC, SCD, and dashboard tests |
| `docs/checkpoints/` | Acceptance criteria, executed results, status, and raw evidence |
| `docs/images/architecture.svg`, `docs/images/banking-cdc-linkedin.png` | Editable architecture image and LinkedIn export |

## Known limits

- The C04 full-fixture PySpark notebook was submitted but its completion output was not observed. C05-C09 Databricks integration and live monitoring remain unverified. The local machine had no Databricks CLI/SDK authentication available on 2026-11-29.
- The 535 suspected adjacent card-payment pairs are review flags; no payment was removed based on similar attributes. SQL Shed timestamps have no assigned timezone, and account lifecycle anomalies remain source-quality warnings.
- Local five-run timings measure an in-memory Python reference reducer. They do not measure Spark, Delta MERGE, a Lakeflow Job, or event-to-Gold latency.
- No production bank connection, real customer data, paid infrastructure, or external deployment is represented here.

See the [project charter](docs/PROJECT_CHARTER.md), [data dictionary](docs/DATA_DICTIONARY.md), [metrics plan](docs/METRICS_PLAN.md), and [GitHub publishing guide](docs/GITHUB_PUBLISHING.md) for scope, source semantics, and handoff.
