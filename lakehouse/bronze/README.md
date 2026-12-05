# C02 SQL Shed Bronze bootstrap

## Runtime configuration

Run `01_bootstrap_sqlshed_bronze.py` as a Databricks notebook with serverless compute. Supply all values through notebook widgets or job parameters:

| Parameter | Example | Rule |
| --- | --- | --- |
| `catalog` | `workspace` | Existing writable Unity Catalog catalog; do not copy this example blindly |
| `schema` | `banking_bronze` | Created if absent; portable SQL identifier |
| `source_base_path` | `/Volumes/<catalog>/<landing_schema>/<volume>/sqlshed` | Directory containing exactly the five C01 Parquet filenames |
| `batch_id` | `sqlshed_bootstrap_20261124` | Stable idempotency key for this immutable snapshot |
| `schema_version` | `1.0.0` | Contract version stored on every row |
| `source_system` | `sqlshed` | Source label stored on every row |

Catalog, schema, source path, and batch ID have no operational default. Empty values fail before any table write.

## Rerun behavior

- An empty or absent target table is written once with Delta append semantics.
- A complete target containing only the same batch and the expected count is validated and skipped.
- A partial batch, an oversized batch, or a different existing batch fails before append.
- Per-table Delta commits are atomic. If execution stops between tables, rerunning the same batch skips completed tables and resumes missing ones.
- The five tables do not share a single multi-table transaction. Inspect all five validation rows before accepting the checkpoint.

No business key deduplication is performed. Repeated transaction business content and the 535 suspected C01 card-payment pairs remain present. Source null counts are compared with the matching Bronze batch after write or skip.

## Source staging

Upload the five unchanged files from local `data/raw/sqlshed/` to the configured Unity Catalog Volume directory:

```text
branches.parquet
merchants.parquet
customers.parquet
accounts.parquet
transactions.parquet
```

Do not upload the browser sample. The notebook rejects counts other than 40, 800, 9,000, 14,000, and 320,000.
