"""Transaction CDC reference semantics and executable Delta MERGE helpers.

The pure-Python reference model provides fast deterministic contract tests. The
Spark entry point applies the same rules to Delta tables in Databricks.
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass
from typing import Any, Iterable, MutableMapping, Sequence

from ingestion.transaction_generator import validate_event


HISTORY_MERGE_SQL = """
MERGE INTO {history_table} AS t
USING c04_valid_events AS s
ON t.event_id = s.event_id
WHEN NOT MATCHED THEN INSERT *
"""

CURRENT_STATE_MERGE_SQL = """
MERGE INTO {current_table} AS t
USING c04_current_candidates AS s
ON t.transaction_id = s.transaction_id
WHEN MATCHED AND s.event_sequence > t.event_sequence THEN UPDATE SET
  t.event_id = s.event_id,
  t.operation = s.operation,
  t.event_sequence = s.event_sequence,
  t.event_timestamp = s.event_timestamp,
  t.emitted_at = s.emitted_at,
  t.amount = s.amount,
  t.status = s.status,
  t.source_system = s.source_system,
  t.account_id = s.account_id,
  t.customer_id = s.customer_id,
  t.scenario_id = s.scenario_id,
  t.schema_version = s.schema_version,
  t.duplicate_of_event_id = s.duplicate_of_event_id,
  t.is_deleted = s.is_deleted
WHEN NOT MATCHED THEN INSERT *
"""

QUARANTINE_MERGE_SQL = """
MERGE INTO {quarantine_table} AS t
USING c04_invalid_events AS s
ON t.quarantine_id = s.quarantine_id
WHEN NOT MATCHED THEN INSERT *
"""


@dataclass
class TransactionMergeResult:
    event_history: dict[str, dict[str, Any]]
    current_state: dict[str, dict[str, Any]]
    quarantine: dict[str, dict[str, Any]]
    metrics: dict[str, int]


def _quarantine_id(event: dict[str, Any]) -> str:
    payload = json.dumps(event, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _validation_error(event: dict[str, Any]) -> str | None:
    try:
        validate_event(event)
    except (TypeError, ValueError, KeyError) as exc:
        return str(exc)
    return None


def apply_transaction_batch(
    events: Iterable[dict[str, Any]],
    *,
    event_history: MutableMapping[str, dict[str, Any]] | None = None,
    current_state: MutableMapping[str, dict[str, Any]] | None = None,
    quarantine: MutableMapping[str, dict[str, Any]] | None = None,
) -> TransactionMergeResult:
    """Apply one arrival-ordered batch using the C04 canonical-state rules.

    Inputs are copied so callers can compare before/after values safely. History
    is insert-only by event_id. Current state changes only for a higher sequence.
    """
    history = copy.deepcopy(dict(event_history or {}))
    state = copy.deepcopy(dict(current_state or {}))
    rejected = copy.deepcopy(dict(quarantine or {}))
    metrics = {
        "received": 0,
        "history_inserted": 0,
        "state_changed": 0,
        "technical_duplicates_ignored": 0,
        "out_of_order_ignored": 0,
        "quarantined": 0,
        "rerun_events_ignored": 0,
    }

    for raw_event in events:
        metrics["received"] += 1
        event = copy.deepcopy(raw_event)
        reason = _validation_error(event)
        if reason is not None:
            identifier = _quarantine_id(event)
            if identifier not in rejected:
                rejected[identifier] = {
                    "quarantine_id": identifier,
                    "reason": reason,
                    "raw_event": event,
                }
                metrics["quarantined"] += 1
            continue

        event_id = str(event["event_id"])
        if event_id in history:
            metrics["rerun_events_ignored"] += 1
            continue
        history[event_id] = copy.deepcopy(event)
        metrics["history_inserted"] += 1

        if event["operation"] == "DUPLICATE_DELIVERY":
            metrics["technical_duplicates_ignored"] += 1
            continue

        transaction_id = str(event["transaction_id"])
        existing = state.get(transaction_id)
        if existing is not None and int(event["event_sequence"]) <= int(existing["event_sequence"]):
            metrics["out_of_order_ignored"] += 1
            continue

        canonical = copy.deepcopy(event)
        canonical["is_deleted"] = event["operation"] == "PAYMENT_DELETED"
        state[transaction_id] = canonical
        metrics["state_changed"] += 1

    return TransactionMergeResult(history, state, rejected, metrics)


def run_delta_transaction_merge(
    spark: Any,
    input_paths: str | Sequence[str],
    *,
    catalog: str,
    schema: str,
    history_name: str = "silver_transaction_event_history",
    current_name: str = "silver_transaction_current",
    quarantine_name: str = "silver_transaction_quarantine",
) -> dict[str, int]:
    """Apply JSON/JSONL inputs to three Delta tables using Spark SQL MERGE."""
    from pyspark.sql import Window, functions as F

    paths = [input_paths] if isinstance(input_paths, str) else list(input_paths)
    if not paths:
        raise ValueError("At least one input path is required")
    for identifier in (catalog, schema, history_name, current_name, quarantine_name):
        if not identifier or not identifier.replace("_", "").isalnum():
            raise ValueError(f"Unsafe identifier: {identifier!r}")

    history_table = f"`{catalog}`.`{schema}`.`{history_name}`"
    current_table = f"`{catalog}`.`{schema}`.`{current_name}`"
    quarantine_table = f"`{catalog}`.`{schema}`.`{quarantine_name}`"
    source = spark.read.option("mode", "PERMISSIVE").json(paths)
    required = {
        "event_id": "string",
        "transaction_id": "string",
        "operation": "string",
        "event_sequence": "long",
        "event_timestamp": "string",
        "emitted_at": "string",
        "amount": "string",
        "status": "string",
        "source_system": "string",
    }
    optional = {
        "account_id": "long", "customer_id": "long", "scenario_id": "string",
        "schema_version": "string", "duplicate_of_event_id": "string",
    }
    for column, data_type in {**required, **optional}.items():
        if column not in source.columns:
            source = source.withColumn(column, F.lit(None).cast(data_type))

    uuid_pattern = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
    supported = [
        "PAYMENT_CREATED",
        "PAYMENT_UPDATED",
        "PAYMENT_REVERSED",
        "PAYMENT_DELETED",
        "DUPLICATE_DELIVERY",
        "LATE_ARRIVING_EVENT",
    ]
    reason = (
        F.when(F.col("event_id").isNull(), F.lit("missing event_id"))
        .when(~F.col("event_id").rlike(uuid_pattern), F.lit("invalid event_id"))
        .when(F.col("transaction_id").isNull(), F.lit("missing transaction_id"))
        .when(~F.col("transaction_id").rlike(uuid_pattern), F.lit("invalid transaction_id"))
        .when(~F.col("operation").isin(supported), F.lit("unsupported operation"))
        .when(F.col("event_sequence").isNull() | (F.col("event_sequence") < 1), F.lit("invalid event_sequence"))
        .when(F.to_timestamp("event_timestamp").isNull(), F.lit("invalid event_timestamp"))
        .when(F.to_timestamp("emitted_at").isNull(), F.lit("invalid emitted_at"))
        .when(F.to_timestamp("emitted_at") < F.to_timestamp("event_timestamp"), F.lit("emitted_at precedes event_timestamp"))
        .when(F.col("amount").cast("decimal(18,2)").isNull() | (F.col("amount").cast("decimal(18,2)") <= 0), F.lit("invalid amount"))
        .when(F.col("status").isNull() | (F.length("status") == 0), F.lit("invalid status"))
        .when(F.col("source_system").isNull() | (F.length("source_system") == 0), F.lit("invalid source_system"))
    )
    assessed = source.withColumn("_validation_reason", reason)
    valid = assessed.filter(F.col("_validation_reason").isNull()).select(
        F.col("event_id").cast("string").alias("event_id"),
        F.col("transaction_id").cast("string").alias("transaction_id"),
        F.col("operation").cast("string").alias("operation"),
        F.col("event_sequence").cast("long").alias("event_sequence"),
        F.to_timestamp("event_timestamp").alias("event_timestamp"),
        F.to_timestamp("emitted_at").alias("emitted_at"),
        F.col("amount").cast("decimal(18,2)").alias("amount"),
        F.col("status").cast("string").alias("status"),
        F.col("source_system").cast("string").alias("source_system"),
        F.col("account_id").cast("long").alias("account_id"),
        F.col("customer_id").cast("long").alias("customer_id"),
        F.col("scenario_id").cast("string").alias("scenario_id"),
        F.col("schema_version").cast("string").alias("schema_version"),
        F.col("duplicate_of_event_id").cast("string").alias("duplicate_of_event_id"),
    )
    invalid = (
        assessed.filter(F.col("_validation_reason").isNotNull())
        .select(
            F.col("_validation_reason").alias("reason"),
            F.to_json(F.struct(*[F.col(name) for name in sorted(source.columns)])).alias("raw_event"),
        )
        .withColumn("quarantine_id", F.sha2("raw_event", 256))
        .select("quarantine_id", "reason", "raw_event")
    )

    if not spark.catalog.tableExists(f"{catalog}.{schema}.{history_name}"):
        valid.limit(0).write.format("delta").saveAsTable(f"{catalog}.{schema}.{history_name}")
    valid.createOrReplaceTempView("c04_valid_events")
    spark.sql(HISTORY_MERGE_SQL.format(history_table=history_table))

    if invalid.limit(1).count():
        if not spark.catalog.tableExists(f"{catalog}.{schema}.{quarantine_name}"):
            invalid.limit(0).write.format("delta").saveAsTable(f"{catalog}.{schema}.{quarantine_name}")
        invalid.createOrReplaceTempView("c04_invalid_events")
        spark.sql(QUARANTINE_MERGE_SQL.format(quarantine_table=quarantine_table))

    applicable = valid.filter(F.col("operation") != "DUPLICATE_DELIVERY")
    window = Window.partitionBy("transaction_id").orderBy(
        F.col("event_sequence").desc(), F.to_timestamp("emitted_at").desc(), F.col("event_id").desc()
    )
    candidates = (
        applicable.withColumn("_rank", F.row_number().over(window))
        .filter(F.col("_rank") == 1)
        .drop("_rank")
        .withColumn("is_deleted", F.col("operation") == "PAYMENT_DELETED")
    )
    if not spark.catalog.tableExists(f"{catalog}.{schema}.{current_name}"):
        candidates.limit(0).write.format("delta").saveAsTable(f"{catalog}.{schema}.{current_name}")
    candidates.createOrReplaceTempView("c04_current_candidates")
    spark.sql(CURRENT_STATE_MERGE_SQL.format(current_table=current_table))

    return {
        "history_count": spark.table(f"{catalog}.{schema}.{history_name}").count(),
        "current_count": spark.table(f"{catalog}.{schema}.{current_name}").count(),
        "quarantine_count": (
            spark.table(f"{catalog}.{schema}.{quarantine_name}").count()
            if spark.catalog.tableExists(f"{catalog}.{schema}.{quarantine_name}")
            else 0
        ),
    }
