# C00 - Manual Databricks verification

Prepared on 2026-11-23 (Asia/Jakarta). **These are instructions and expected results, not executed cloud evidence.** Use Databricks Free Edition only. No ETL, source connector, data table, subscription, trial, or paid deployment is part of C00.

## Evidence and acceptance contract

Record each check's timestamp with timezone, actual output or sanitized error, workspace edition, execution surface, and outcome. Save evidence locally under `docs/checkpoints/evidence/` after removing credentials, account identifiers, and personal information. Do not send tokens or credential-file contents.

Required cloud acceptance: confirmed Free Edition login, notebook count of 10, catalog/schema query, verified schema and managed volume, a successful SQL Editor query, and one successful single-task smoke job. CLI/SDK requests are conditional on safely available authentication and installed tools. A skipped conditional check must stay NOT_TESTED; browser success does not prove CLI/SDK access.

| Check | Actual outcome | Evidence |
| --- | --- | --- |
| Free Edition workspace confirmed | NOT_TESTED | Pending user action |
| Notebook `spark.range(10).count()` | NOT_TESTED | Pending user action |
| `SELECT current_catalog(), current_schema()` | NOT_TESTED | Pending user action |
| Schema and managed volume | NOT_TESTED | Pending user action |
| SQL Editor execution | NOT_TESTED | Pending user action |
| Lakeflow Jobs smoke run | NOT_TESTED | Pending user action |
| CLI authenticated read (conditional) | NOT_TESTED | No existing local authentication/tools detected |
| SDK authenticated read (conditional) | NOT_TESTED | No existing local authentication/tools detected |

## 1. Confirm workspace and edition

Sign in to your existing Free Edition workspace. If you do not have one, use the official [Free Edition entry point](https://www.databricks.com/learn/free-edition) and select the personal Free Edition offering. Stop if asked to activate a trial, attach a cloud subscription, or add payment details. Record how the edition was confirmed and the visible quota state; redact the account identity. The [Free Edition documentation](https://docs.databricks.com/aws/en/getting-started/free-edition) describes its serverless workspace and default storage.

## 2. Notebook smoke test

Create a Python notebook named `c00_environment_smoke` in your workspace user folder and select the available serverless compute. Add these two Python cells only:

```python
count = spark.range(10).count()
print(count)
assert count == 10
```

```python
display(spark.sql("SELECT current_catalog(), current_schema()"))
```

Expected: `10`, no assertion error, and one row containing the actual current catalog and schema. Do not assume either is named `main`, `workspace`, or `default`. Save the actual results and notebook run time. `range` is an ephemeral computation; it creates no persisted data table.

## 3. SQL Editor smoke test

Open **SQL Editor**, create a query, and select the existing Free Edition SQL warehouse. Run:

```sql
SELECT current_catalog(), current_schema();
SELECT count(*) AS row_count FROM range(10);
```

Expected: one context row and `row_count = 10`, with successful query history. Record the actual warehouse size, query result, and timestamp. If no warehouse is available, stop and record the observed access/quota issue. Menu visibility alone does not prove execution. See [SQL Editor](https://docs.databricks.com/aws/en/sql/user/sql-editor/).

## 4. Create and verify an empty schema and managed volume

First discover catalogs with `SHOW CATALOGS;`. Select an existing, writable **Unity Catalog** catalog in Catalog Explorer. Do not use `hive_metastore`, `system`, or a read-only sample catalog. Replace `YOUR_CATALOG` below with the actual selected catalog identifier (keep the backticks).

Schema creation needs `USE CATALOG` and `CREATE SCHEMA` on the parent catalog. Use the workspace's existing managed storage; do not specify an external storage path. [Schema prerequisites](https://docs.databricks.com/aws/en/schemas/create-schema).

```sql
CREATE SCHEMA IF NOT EXISTS `YOUR_CATALOG`.`banking_c00`;
DESCRIBE SCHEMA EXTENDED `YOUR_CATALOG`.`banking_c00`;
```

Volume creation needs `USE CATALOG`, plus `USE SCHEMA` and `CREATE VOLUME` on the schema. Create a managed volume by omitting an external location. In the UI, the equivalent path is Catalog > selected schema > Create > Volume > Managed. [Volume creation and permissions](https://docs.databricks.com/aws/en/volumes/utility-commands).

```sql
CREATE VOLUME IF NOT EXISTS `YOUR_CATALOG`.`banking_c00`.`c00_checks`;
SHOW VOLUMES IN `YOUR_CATALOG`.`banking_c00`;
DESCRIBE VOLUME `YOUR_CATALOG`.`banking_c00`.`c00_checks`;
```

Expected: the schema exists; `c00_checks` appears under that schema and is a managed volume. Its file namespace is `/Volumes/YOUR_CATALOG/banking_c00/c00_checks/`. Keep it empty. `IF NOT EXISTS` permits reruns but does not prove a pre-existing object has the intended type; inspect the description. If permissions or managed storage are missing, record the exact sanitized error and stop this step. Do not grant broad privileges or provision external storage to work around it. No data table is created.

## 5. Lakeflow Jobs smoke test

In **Jobs & Pipelines**, choose **Create > Job**. Name it `c00_environment_smoke`, add one Notebook task pointing to the two-cell notebook from step 2, and select serverless compute. Keep it manual/on-demand, with no schedule, no notification destinations, and no downstream tasks. Save and select **Run now** once.

Expected: the run and task both succeed, the task prints `10`, and its catalog/schema query returns one row. Record the run ID, timestamp, status, and sanitized output. Do not include the schema/volume DDL in this job. If only the Jobs page is visible, classify UI access separately and leave job execution NOT_TESTED. See the official [Jobs UI workflow](https://docs.databricks.com/aws/en/jobs/jobs-quickstart); use only this document's smoke notebook, not the tutorial's table-writing example.

## 6. Conditional CLI/SDK authentication check

The local audit found neither tool nor standard authentication hints. **No authenticated request was attempted.** A browser session alone is insufficient for local API access. Tool installation and interactive login are manual prerequisites; do not paste tokens into the repository or chat.

If you later choose to set up CLI access, use the current [Windows CLI installation instructions](https://docs.databricks.com/aws/en/dev-tools/cli/install). After installation, confirm `databricks --version`. Complete OAuth yourself with your existing Free Edition workspace URL:

```powershell
databricks auth login --host https://YOUR_WORKSPACE_HOST --profile banking-c00
```

This is a manual login instruction, not a command executed during this audit. It uses workspace-level authentication; Free Edition account-console access is not assumed. See [OAuth user authentication](https://docs.databricks.com/aws/en/dev-tools/auth/oauth-u2m).

Only after safe authentication exists, run this read-only probe in PowerShell. It captures output without printing identity details, tokens, or raw errors:

```powershell
$identityOutput = & databricks current-user me --profile banking-c00 --output json 2>$null
$identityExitCode = $LASTEXITCODE
if ($identityExitCode -eq 0) {
    $identityObject = ($identityOutput -join "`n") | ConvertFrom-Json
    Write-Output ("CLI identity response received: " + [bool]$identityObject.id)
} else {
    Write-Output ("CLI request failed; exit code: " + $identityExitCode)
}
Remove-Variable identityOutput, identityObject -ErrorAction SilentlyContinue
```

For an already installed SDK in an appropriate local virtual environment, use the same existing profile:

```python
from databricks.sdk import WorkspaceClient

try:
    user = WorkspaceClient(profile="banking-c00").current_user.me()
    print("SDK identity response received:", bool(user.id))
except Exception as error:
    print("SDK request failed:", type(error).__name__)
    raise SystemExit(1)
```

Expected: a true identity-response indicator. A failure may reflect authentication, network, or permissions; it does not by itself prove Free Edition prohibits the API. This call does not start compute or write data. Review [SDK authentication and environment requirements](https://docs.databricks.com/aws/en/dev-tools/sdk-python) before installing it; this audit has not established Python 3.14 compatibility with project Spark/SDK dependencies.

## 7. Relevant Free Edition limits

Documentation checked on 2026-11-23. These are documented product constraints, **not observations from the user's account**. Recheck the live sources when running the tests.

Free Edition constraints: serverless-only; no custom compute/storage; restricted outbound domains; small notebook capacity; one 2X-Small SQL warehouse; five concurrent job tasks; one active pipeline per type. Fair-use exhaustion suspends compute until daily, or exceptionally monthly, reset. Numeric general quotas are unspecified. One workspace/metastore; no account console/APIs, enterprise SSO/SCIM, private networking, security customization, or compliance enforcement. Login supports email OTP, Google, and Microsoft. No R/Scala, online tables, CDC database connectors in Lakeflow Connect, clean rooms, legacy features, or Knowledge Assistant. Non-commercial only; no SLA/support guarantee; prolonged inactivity risks account deletion; Marketplace provider use is prohibited. Conditional LinkedIn verification can increase selected limits, not remove enterprise restrictions. Peripheral caps: three Apps with 24-hour lifetimes; one scale-to-zero Lakebase project; one single-unit AI Search endpoint without Direct Vector Access; model serving has endpoint/model restrictions, no GPU serving, provisioned throughput, or custom GPU/batch models. [Free Edition limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations).

Serverless implications: use Spark Connect DataFrame/SQL APIs, not RDDs. Default ANSI errors and UTC affect quality/time handling. Use Unity Catalog; DBFS is limited. Notebook/job relative paths are unreliable. No Maven coordinates, global temporary views, container services, or IPv6-only resources. Notebook JARs and R/Scala are unavailable. UDF sandboxes default to 1 GiB. Spark UI/logs are unavailable; use query profiles/client logs. Notebook/job streaming requires AvailableNow or deprecated Once; ProcessingTime and Continuous triggers are unsupported there (pipeline modes differ). Notebook-session pip libraries need reinstallation; notebook task libraries are unsupported. Jobs lack a default query timeout, have a seven-day maximum, and task-page logs can mix task outputs. No compute policies, pools, init scripts, compute-scoped libraries/environment variables, or most Spark settings. Caching depends on environment version and preview enablement; several cache/checkpoint APIs remain unsupported. [Serverless limitations](https://docs.databricks.com/aws/en/compute/serverless/limitations).

Free Edition is for learning; its terms allow Databricks to train on submitted data. Use synthetic/public data only. This project must not depend on a paid trial. [Free Edition versus trial](https://docs.databricks.com/aws/en/getting-started/free-trial-vs-free-edition).

Project consequences: public-source network access and Auto Loader operation remain NOT_TESTED; a laptop's PostgreSQL localhost is not reachable as the cloud workspace's localhost. No source connector or network tunnel is created in C00. Later source ingestion, streaming, runtime comparisons, and governance claims must respect the above constraints. Local fallback remains explicitly local, not cloud evidence.

## 8. Completion gate

Return the actual results for steps 1-5 and the disposition of the conditional CLI/SDK checks. Keep C00 **MANUAL_REQUIRED** while required cloud evidence is absent. Any required executed test that fails must be reported with its cause and unresolved status; do not upgrade the checkpoint to PASS merely because the menus exist or these instructions were written.
