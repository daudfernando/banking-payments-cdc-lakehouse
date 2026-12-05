"""SQL Shed Gold snapshot dimensions, transaction fact, and daily currency metrics."""

from __future__ import annotations

from typing import Any

from lakehouse.silver.sqlshed_snapshot import _qualified


def build_sqlshed_gold(spark: Any, *, catalog: str, schema: str) -> dict[str, dict[str, int | str]]:
    """Publish replay-safe Delta Gold tables without changing source transaction grain."""
    from pyspark.sql import functions as F

    source = {
        name: spark.table(_qualified(catalog, schema, f"bronze_{name}"))
        for name in ("accounts", "customers", "merchants", "branches")
    }
    silver = spark.table(_qualified(catalog, schema, "silver_sqlshed_transactions"))
    products = {
        "gold_dim_account_snapshot": source["accounts"].select(
            "account_id", "customer_id", "account_type", "currency", "opened_on", "closed_on"
        ),
        "gold_dim_customer_snapshot": source["customers"].select(
            "customer_id", "first_name", "last_name", "city", "country", "home_branch_id", "joined_on", "risk_band"
        ),
        "gold_dim_merchant_snapshot": source["merchants"].select(
            "merchant_id", "merchant_name", "category", "country"
        ),
        "gold_dim_branch_snapshot": source["branches"].select(
            "branch_id", "branch_name", "city", "country", "opened_on"
        ),
        "gold_fact_sqlshed_transaction": silver.select(
            "transaction_id", "account_id", "customer_id", "merchant_id", "home_branch_id",
            "posted_at", "posted_date_unzoned", "transaction_type", "direction", "amount",
            "signed_amount", "currency", "channel", "account_lifecycle_warning", "batch_id",
        ),
    }
    fact = products["gold_fact_sqlshed_transaction"]
    products["gold_agg_daily_currency"] = fact.groupBy(
        "posted_date_unzoned", "currency"
    ).agg(
        F.count("transaction_id").alias("transaction_count"),
        F.sum("signed_amount").cast("decimal(24,2)").alias("net_signed_amount"),
        F.sum(F.when(F.col("account_lifecycle_warning"), 1).otherwise(0)).alias("lifecycle_warning_count"),
    )

    expected = {
        "gold_dim_account_snapshot": 14000,
        "gold_dim_customer_snapshot": 9000,
        "gold_dim_merchant_snapshot": 800,
        "gold_dim_branch_snapshot": 40,
        "gold_fact_sqlshed_transaction": 320000,
    }
    results: dict[str, dict[str, int | str]] = {}
    for name, frame in products.items():
        count = frame.count()
        if name in expected and count != expected[name]:
            raise ValueError(f"{name} row count {count} differs from expected {expected[name]}")
        qualified = _qualified(catalog, schema, name)
        if spark.catalog.tableExists(f"{catalog}.{schema}.{name}"):
            existing = spark.table(qualified)
            if (
                existing.count() != count
                or existing.exceptAll(frame).limit(1).count()
                or frame.exceptAll(existing).limit(1).count()
            ):
                raise ValueError(f"{name} differs from the existing Gold snapshot")
            action = "SKIP"
        else:
            frame.write.format("delta").saveAsTable(qualified)
            action = "CREATE"
        results[name] = {"action": action, "count": count}

    if fact.select("transaction_id").distinct().count() != 320000:
        raise ValueError("Gold fact transaction grain is not unique")
    if products["gold_agg_daily_currency"].agg(F.sum("transaction_count")).first()[0] != 320000:
        raise ValueError("daily aggregate transaction count does not reconcile")
    return results
