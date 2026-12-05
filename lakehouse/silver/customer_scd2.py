"""Customer SCD Type 2 reference semantics and Delta helper."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Iterable, Sequence


CUSTOMER_CLOSE_SQL = """
MERGE INTO {customer_table} AS t
USING c04_customer_change AS s
ON t.customer_id = s.customer_id AND t.is_current = true
WHEN MATCHED AND s.event_sequence > t.event_sequence THEN UPDATE SET
  t.valid_to = s.effective_at,
  t.is_current = false
"""

REQUIRED_CUSTOMER_FIELDS = (
    "change_id",
    "customer_id",
    "event_sequence",
    "effective_at",
    "first_name",
    "last_name",
    "email",
    "city",
    "country",
    "risk_band",
)


@dataclass
class CustomerScd2Result:
    history: list[dict[str, Any]]
    metrics: dict[str, int]


def apply_customer_changes(
    changes: Iterable[dict[str, Any]],
    *,
    history: Sequence[dict[str, Any]] | None = None,
) -> CustomerScd2Result:
    """Apply deterministic customer changes to an SCD Type 2 history."""
    rows = copy.deepcopy(list(history or []))
    known_change_ids = {row["change_id"] for row in rows}
    metrics = {"received": 0, "inserted": 0, "closed": 0, "stale_ignored": 0, "rerun_ignored": 0}
    ordered = sorted(changes, key=lambda row: (row.get("customer_id", -1), row.get("event_sequence", -1)))

    for raw_change in ordered:
        metrics["received"] += 1
        missing = [field for field in REQUIRED_CUSTOMER_FIELDS if field not in raw_change]
        if missing:
            raise ValueError(f"Missing customer change fields: {', '.join(missing)}")
        change = copy.deepcopy(raw_change)
        if change["change_id"] in known_change_ids:
            metrics["rerun_ignored"] += 1
            continue
        current = next(
            (row for row in rows if row["customer_id"] == change["customer_id"] and row["is_current"]),
            None,
        )
        if current is not None and int(change["event_sequence"]) <= int(current["event_sequence"]):
            metrics["stale_ignored"] += 1
            continue
        version = 1
        if current is not None:
            current["valid_to"] = change["effective_at"]
            current["is_current"] = False
            version = int(current["version"]) + 1
            metrics["closed"] += 1
        change.update(valid_from=change["effective_at"], valid_to=None, is_current=True, version=version)
        rows.append(change)
        known_change_ids.add(change["change_id"])
        metrics["inserted"] += 1

    return CustomerScd2Result(rows, metrics)


def run_customer_scd2(
    spark: Any,
    changes: Any,
    *,
    catalog: str,
    schema: str,
    table_name: str = "silver_customer_scd2",
) -> dict[str, int]:
    """Apply a small ordered customer-change DataFrame to a Delta SCD2 table."""
    from pyspark.sql import functions as F

    for identifier in (catalog, schema, table_name):
        if not identifier or not identifier.replace("_", "").isalnum():
            raise ValueError(f"Unsafe identifier: {identifier!r}")
    qualified = f"{catalog}.{schema}.{table_name}"
    quoted = f"`{catalog}`.`{schema}`.`{table_name}`"
    enriched = (
        changes.withColumn("effective_at", F.to_timestamp("effective_at"))
        .withColumn("valid_from", F.col("effective_at"))
        .withColumn("valid_to", F.lit(None).cast("timestamp"))
        .withColumn("is_current", F.lit(True))
        .withColumn("version", F.lit(1).cast("long"))
    )
    if not spark.catalog.tableExists(qualified):
        enriched.limit(0).write.format("delta").saveAsTable(qualified)

    inserted = closed = stale = rerun = 0
    ordered = changes.orderBy("customer_id", "event_sequence", "effective_at").collect()
    for row in ordered:
        if spark.table(qualified).filter(F.col("change_id") == row.change_id).limit(1).count():
            rerun += 1
            continue
        current_rows = (
            spark.table(qualified)
            .filter((F.col("customer_id") == row.customer_id) & F.col("is_current"))
            .select("event_sequence", "version")
            .limit(1)
            .collect()
        )
        if current_rows and row.event_sequence <= current_rows[0].event_sequence:
            stale += 1
            continue
        next_version = 1 if not current_rows else current_rows[0].version + 1
        one = spark.createDataFrame([row.asDict()]).withColumn("effective_at", F.to_timestamp("effective_at"))
        one.createOrReplaceTempView("c04_customer_change")
        if current_rows:
            spark.sql(CUSTOMER_CLOSE_SQL.format(customer_table=quoted))
            closed += 1
        new_row = (
            one.withColumn("valid_from", F.col("effective_at"))
            .withColumn("valid_to", F.lit(None).cast("timestamp"))
            .withColumn("is_current", F.lit(True))
            .withColumn("version", F.lit(next_version).cast("long"))
        )
        new_row.write.format("delta").mode("append").saveAsTable(qualified)
        inserted += 1
    return {
        "inserted": inserted,
        "closed": closed,
        "stale_ignored": stale,
        "rerun_ignored": rerun,
        "history_count": spark.table(qualified).count(),
        "current_count": spark.table(qualified).filter("is_current = true").count(),
    }
