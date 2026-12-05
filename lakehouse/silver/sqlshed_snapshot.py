"""Preserving SQL Shed Bronze-to-Silver enrichment for the source snapshot."""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def signed_amount(amount: Decimal, direction: str) -> Decimal:
    """Apply the source direction to its unsigned two-decimal magnitude."""
    if amount <= 0:
        raise ValueError("amount must be positive")
    if direction == "credit":
        return amount
    if direction == "debit":
        return -amount
    raise ValueError(f"unsupported direction: {direction}")


def _qualified(catalog: str, schema: str, table: str) -> str:
    for identifier in (catalog, schema, table):
        if not identifier or not identifier.replace("_", "").isalnum():
            raise ValueError(f"unsafe identifier: {identifier!r}")
    return f"`{catalog}`.`{schema}`.`{table}`"


def build_sqlshed_silver(
    spark: Any,
    *,
    catalog: str,
    schema: str,
    target_name: str = "silver_sqlshed_transactions",
) -> dict[str, int | str]:
    """Create a replay-safe Delta snapshot from five SQL Shed Bronze tables.

    Existing targets are never silently replaced. Repeated identical snapshots
    return SKIP; a changed source requires an explicit new snapshot strategy.
    """
    from pyspark.sql import functions as F

    names = {name: _qualified(catalog, schema, f"bronze_{name}") for name in (
        "transactions", "accounts", "customers", "merchants", "branches"
    )}
    target = _qualified(catalog, schema, target_name)
    tx = spark.table(names["transactions"]).alias("tx")
    accounts = spark.table(names["accounts"]).select(
        "account_id", "customer_id", "currency", "account_type", "opened_on", "closed_on"
    ).alias("a")
    customers = spark.table(names["customers"]).select(
        "customer_id", "home_branch_id"
    ).alias("c")
    merchants = spark.table(names["merchants"]).select(
        "merchant_id", "category", "country"
    ).alias("m")
    branches = spark.table(names["branches"]).select(
        "branch_id", "city", "country"
    ).alias("b")
    joined = (
        tx.join(accounts, F.col("tx.account_id") == F.col("a.account_id"), "left")
        .join(customers, F.col("a.customer_id") == F.col("c.customer_id"), "left")
        .join(merchants, F.col("tx.merchant_id") == F.col("m.merchant_id"), "left")
        .join(branches, F.col("c.home_branch_id") == F.col("b.branch_id"), "left")
    )
    silver = joined.select(
        F.col("tx.transaction_id").alias("transaction_id"),
        F.col("tx.account_id").alias("account_id"),
        F.col("a.customer_id").alias("customer_id"),
        F.col("tx.merchant_id").alias("merchant_id"),
        F.col("c.home_branch_id").alias("home_branch_id"),
        F.col("tx.posted_at").alias("posted_at"),
        F.to_date("tx.posted_at").alias("posted_date_unzoned"),
        F.col("tx.transaction_type").alias("transaction_type"),
        F.col("tx.direction").alias("direction"),
        F.col("tx.amount").cast("decimal(18,2)").alias("amount"),
        F.when(F.col("tx.direction") == "credit", F.col("tx.amount"))
        .otherwise(-F.col("tx.amount")).cast("decimal(18,2)").alias("signed_amount"),
        F.col("a.currency").alias("currency"),
        F.col("a.account_type").alias("account_type"),
        F.col("m.category").alias("merchant_category"),
        F.col("m.country").alias("merchant_country"),
        F.col("b.city").alias("home_branch_city"),
        F.col("b.country").alias("home_branch_country"),
        F.col("tx.channel").alias("channel"),
        F.col("tx.description").alias("description"),
        F.col("tx.source_system").alias("source_system"),
        F.col("tx.batch_id").alias("batch_id"),
        F.col("tx.ingested_at").alias("ingested_at"),
        F.col("tx.source_file").alias("source_file"),
        F.col("tx.schema_version").alias("schema_version"),
        (
            (F.to_date("tx.posted_at") < F.col("a.opened_on"))
            | (F.col("a.closed_on").isNotNull() & (F.to_date("tx.posted_at") > F.col("a.closed_on")))
        ).alias("account_lifecycle_warning"),
    )
    source_count = tx.count()
    silver_count = silver.count()
    if silver_count != source_count:
        raise ValueError(f"join changed row count: {source_count} -> {silver_count}")
    if silver.filter(
        F.col("customer_id").isNull() | F.col("currency").isNull()
        | F.col("home_branch_id").isNull()
    ).limit(1).count():
        raise ValueError("missing required account/customer/branch relationship")
    if silver.select("transaction_id").distinct().count() != source_count:
        raise ValueError("transaction_id is not unique")
    if spark.catalog.tableExists(f"{catalog}.{schema}.{target_name}"):
        existing = spark.table(target)
        same = (
            existing.count() == silver_count
            and not existing.exceptAll(silver).limit(1).count()
            and not silver.exceptAll(existing).limit(1).count()
        )
        if not same:
            raise ValueError("Silver target differs from source; explicit snapshot migration required")
        action = "SKIP"
    else:
        silver.write.format("delta").saveAsTable(target)
        action = "CREATE"
    return {
        "action": action,
        "source_count": source_count,
        "silver_count": silver_count,
        "lifecycle_warning_count": silver.filter("account_lifecycle_warning = true").count(),
    }
