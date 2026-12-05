# Databricks notebook source
"""Idempotent SQL Shed full-snapshot bootstrap into separate Bronze Delta tables.

This module is intentionally limited to Bronze ingestion. It preserves every
source row and column, adds ingestion metadata, and performs no business
deduplication, correction, filtering, or lifecycle interpretation.
"""

from dataclasses import dataclass
import re
from typing import Dict, Iterable, Literal


DATASETS = ("branches", "merchants", "customers", "accounts", "transactions")
EXPECTED_SOURCE_COUNTS = {
    "branches": 40,
    "merchants": 800,
    "customers": 9_000,
    "accounts": 14_000,
    "transactions": 320_000,
}
METADATA_COLUMNS = (
    "source_system",
    "batch_id",
    "ingested_at",
    "source_file",
    "schema_version",
)
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def validate_identifier(value: str, label: str) -> str:
    """Allow portable catalog/schema identifiers and reject SQL fragments."""
    if not value or not _IDENTIFIER.fullmatch(value):
        raise ValueError(
            f"{label} must match {_IDENTIFIER.pattern}; received an invalid identifier"
        )
    return value


def validate_token(value: str, label: str) -> str:
    """Validate metadata values used as Spark literals."""
    if not value or len(value) > 128 or any(ord(character) < 32 for character in value):
        raise ValueError(f"{label} must be non-empty, <=128 characters, and contain no control characters")
    return value


def quote_identifier(value: str) -> str:
    validate_identifier(value, "identifier")
    return f"`{value}`"


@dataclass(frozen=True)
class BronzeConfig:
    catalog: str
    schema: str
    source_base_path: str
    batch_id: str
    schema_version: str = "1.0.0"
    source_system: str = "sqlshed"

    def __post_init__(self) -> None:
        validate_identifier(self.catalog, "catalog")
        validate_identifier(self.schema, "schema")
        validate_token(self.batch_id, "batch_id")
        validate_token(self.schema_version, "schema_version")
        validate_token(self.source_system, "source_system")
        if not self.source_base_path or not self.source_base_path.strip():
            raise ValueError("source_base_path must be configured")
        if self.source_base_path.lower().startswith(("http://", "https://")):
            raise ValueError("source_base_path must be a staged storage path, not an HTTP URL")

    @property
    def quoted_schema(self) -> str:
        return f"{quote_identifier(self.catalog)}.{quote_identifier(self.schema)}"

    def source_path(self, dataset: str) -> str:
        validate_dataset(dataset)
        return f"{self.source_base_path.rstrip('/')}/{dataset}.parquet"

    def table_name(self, dataset: str) -> str:
        validate_dataset(dataset)
        return f"bronze_{dataset}"

    def quoted_table(self, dataset: str) -> str:
        return f"{self.quoted_schema}.{quote_identifier(self.table_name(dataset))}"

    def unquoted_table(self, dataset: str) -> str:
        return f"{self.catalog}.{self.schema}.{self.table_name(dataset)}"


def validate_dataset(dataset: str) -> str:
    if dataset not in DATASETS:
        raise ValueError(f"Unsupported dataset: {dataset!r}")
    return dataset


def decide_bootstrap_action(
    *, total_target_rows: int, existing_batch_rows: int, source_rows: int
) -> Literal["WRITE", "SKIP"]:
    """Return the safe action or fail on partial/conflicting bootstrap state."""
    if min(total_target_rows, existing_batch_rows, source_rows) < 0:
        raise ValueError("Row counts cannot be negative")
    if existing_batch_rows == source_rows and total_target_rows == source_rows:
        return "SKIP"
    if total_target_rows == 0 and existing_batch_rows == 0:
        return "WRITE"
    if 0 < existing_batch_rows < source_rows:
        raise RuntimeError("Partial batch detected; automatic append is refused")
    if existing_batch_rows > source_rows:
        raise RuntimeError("Existing batch exceeds source count; automatic append is refused")
    if existing_batch_rows == source_rows and total_target_rows > source_rows:
        raise RuntimeError("Other batches already exist; initial bootstrap mode refuses mixed batches")
    if existing_batch_rows == 0 and total_target_rows > 0:
        raise RuntimeError("Target contains a different batch; initial bootstrap mode refuses append")
    raise RuntimeError("Inconsistent target state; automatic append is refused")


def _spark_functions():
    try:
        from pyspark.sql import functions as functions
    except ImportError as error:
        raise RuntimeError("PySpark is required at runtime; execute this module on Databricks") from error
    return functions


def _null_counts(dataframe, columns: Iterable[str]) -> Dict[str, int]:
    functions = _spark_functions()
    expressions = [
        functions.sum(functions.when(functions.col(f"`{column.replace('`', '``')}`").isNull(), 1).otherwise(0))
        .cast("long")
        .alias(column)
        for column in columns
    ]
    return {key: int(value) for key, value in dataframe.agg(*expressions).first().asDict().items()}


def _assert_batch_contract(source, target_batch, source_columns, source_rows: int) -> Dict[str, Dict[str, int]]:
    missing_metadata = [column for column in METADATA_COLUMNS if column not in target_batch.columns]
    target_business_columns = [column for column in target_batch.columns if column not in METADATA_COLUMNS]
    if list(source_columns) != target_business_columns:
        raise RuntimeError(
            f"Bronze business schema mismatch: source={list(source_columns)!r}, target={target_business_columns!r}"
        )
    target_rows = target_batch.count()
    if target_rows != source_rows:
        raise RuntimeError(f"Source/Bronze count mismatch: source={source_rows}, bronze_batch={target_rows}")
    if missing_metadata:
        raise RuntimeError(f"Missing Bronze metadata columns: {missing_metadata}")
    source_nulls = _null_counts(source, source_columns)
    target_nulls = _null_counts(target_batch, source_columns)
    if source_nulls != target_nulls:
        raise RuntimeError(f"Source/Bronze null-count mismatch: source={source_nulls}, bronze={target_nulls}")
    metadata_nulls = _null_counts(target_batch, METADATA_COLUMNS)
    if any(metadata_nulls.values()):
        raise RuntimeError(f"Bronze metadata contains nulls: {metadata_nulls}")
    return {"source_nulls": source_nulls, "bronze_nulls": target_nulls, "metadata_nulls": metadata_nulls}


def bootstrap_dataset(spark, config: BronzeConfig, dataset: str) -> Dict[str, object]:
    """Bootstrap one immutable full-snapshot batch and validate it in place."""
    validate_dataset(dataset)
    functions = _spark_functions()
    source_path = config.source_path(dataset)
    target_name = config.unquoted_table(dataset)
    quoted_target = config.quoted_table(dataset)

    source = spark.read.format("parquet").load(source_path)
    source_columns = list(source.columns)
    collisions = sorted(set(source_columns).intersection(METADATA_COLUMNS))
    if collisions:
        raise RuntimeError(f"Source columns collide with Bronze metadata: {collisions}")
    source_rows = source.count()
    expected_rows = EXPECTED_SOURCE_COUNTS[dataset]
    if source_rows != expected_rows:
        raise RuntimeError(
            f"Incomplete source snapshot for {dataset}: actual={source_rows}, expected={expected_rows}"
        )

    table_exists = spark.catalog.tableExists(target_name)
    if table_exists:
        target = spark.table(target_name)
        total_target_rows = target.count()
        existing_batch_rows = target.filter(functions.col("batch_id") == config.batch_id).count()
        action = decide_bootstrap_action(
            total_target_rows=total_target_rows,
            existing_batch_rows=existing_batch_rows,
            source_rows=source_rows,
        )
    else:
        action = "WRITE"

    if action == "WRITE":
        bronze = source.select(
            "*",
            functions.lit(config.source_system).alias("source_system"),
            functions.lit(config.batch_id).alias("batch_id"),
            functions.current_timestamp().alias("ingested_at"),
            functions.col("_metadata.file_path").alias("source_file"),
            functions.lit(config.schema_version).alias("schema_version"),
        )
        (
            bronze.write.format("delta")
            .mode("append")
            .option("mergeSchema", "false")
            .saveAsTable(quoted_target)
        )

    target_batch = spark.table(target_name).filter(functions.col("batch_id") == config.batch_id)
    validation = _assert_batch_contract(source, target_batch, source_columns, source_rows)
    return {
        "dataset": dataset,
        "target_table": target_name,
        "batch_id": config.batch_id,
        "action": action,
        "source_count": source_rows,
        "bronze_batch_count": source_rows,
        "metadata_columns": list(METADATA_COLUMNS),
        "null_counts_preserved": validation["source_nulls"] == validation["bronze_nulls"],
        "metadata_null_count": sum(validation["metadata_nulls"].values()),
    }


def bootstrap_all(spark, config: BronzeConfig):
    """Create the configured schema and resume the five-table bootstrap safely."""
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {config.quoted_schema}")
    results = []
    for dataset in DATASETS:
        results.append(bootstrap_dataset(spark, config, dataset))
    return results
