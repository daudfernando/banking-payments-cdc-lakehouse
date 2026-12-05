# Databricks notebook source
# MAGIC %md
# MAGIC # C02 — SQL Shed Bronze bootstrap
# MAGIC
# MAGIC Reads the five staged SQL Shed Parquet files and creates separate Bronze
# MAGIC Delta tables. Configuration is supplied through widgets; no workspace,
# MAGIC catalog, schema, or storage path is hardcoded. The same `batch_id` can be
# MAGIC rerun safely. This notebook performs no business deduplication.

# COMMAND ----------
# MAGIC %run ./bootstrap

# COMMAND ----------
dbutils.widgets.text("catalog", "", "Unity Catalog catalog")
dbutils.widgets.text("schema", "", "Bronze schema")
dbutils.widgets.text("source_base_path", "", "Directory containing the five Parquet files")
dbutils.widgets.text("batch_id", "", "Immutable bootstrap batch ID")
dbutils.widgets.text("schema_version", "1.0.0", "Source schema version")
dbutils.widgets.text("source_system", "sqlshed", "Source system")

# COMMAND ----------
config = BronzeConfig(
    catalog=dbutils.widgets.get("catalog").strip(),
    schema=dbutils.widgets.get("schema").strip(),
    source_base_path=dbutils.widgets.get("source_base_path").strip(),
    batch_id=dbutils.widgets.get("batch_id").strip(),
    schema_version=dbutils.widgets.get("schema_version").strip(),
    source_system=dbutils.widgets.get("source_system").strip(),
)

print(
    {
        "catalog": config.catalog,
        "schema": config.schema,
        "source_base_path": config.source_base_path,
        "batch_id": config.batch_id,
        "schema_version": config.schema_version,
        "source_system": config.source_system,
    }
)

# COMMAND ----------
bootstrap_results = bootstrap_all(spark, config)
display(spark.createDataFrame(bootstrap_results).orderBy("dataset"))

# COMMAND ----------
assert len(bootstrap_results) == 5
assert all(result["source_count"] == result["bronze_batch_count"] for result in bootstrap_results)
assert all(result["metadata_null_count"] == 0 for result in bootstrap_results)
assert all(result["null_counts_preserved"] for result in bootstrap_results)
print("C02 Bronze bootstrap validation: PASS")
