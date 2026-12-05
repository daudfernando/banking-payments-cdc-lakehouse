"""Databricks C04 integration check against the complete C03 JSONL fixtures.

Run this module from a Databricks Python notebook after adding the C04 code zip
to ``sys.path`` and uploading the fixture files to the configured Volume.
"""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal

from lakehouse.cdc.delta_merge import run_delta_transaction_merge
from lakehouse.silver.customer_scd2 import run_customer_scd2


def verify(spark, *, catalog: str, schema: str, volume_directory: str) -> dict:
    valid_path = f"{volume_directory}/transaction_events_seed-20261124_n-130_000432acb0fa84be.jsonl"
    invalid_path = f"{volume_directory}/invalid_transaction_events.jsonl"
    expected_path = f"{volume_directory}/expected_states.json"
    with open(valid_path, "rb") as handle:
        event_sha256 = hashlib.sha256(handle.read()).hexdigest()
    with open(expected_path, encoding="utf-8") as handle:
        oracle = json.load(handle)
    assert event_sha256 == oracle["event_sha256"]
    assert oracle["event_count"] == 130

    names = {
        "history_name": "c04_fixture_event_history",
        "current_name": "c04_fixture_transaction_current",
        "quarantine_name": "c04_fixture_quarantine",
    }
    paths = [valid_path, invalid_path]
    first = run_delta_transaction_merge(spark, paths, catalog=catalog, schema=schema, **names)
    assert first == {"history_count": 130, "current_count": 60, "quarantine_count": 6}, first

    prefix = f"`{catalog}`.`{schema}`."
    history_rows = spark.table(prefix + f"`{names['history_name']}`").collect()
    current_rows = spark.table(prefix + f"`{names['current_name']}`").collect()
    quarantine_rows = spark.table(prefix + f"`{names['quarantine_name']}`").collect()
    expected_event_ids = {event_id for item in oracle["expected_states"] for event_id in item["event_ids"]}
    assert {row.event_id for row in history_rows} == expected_event_ids
    assert len({row.quarantine_id for row in quarantine_rows}) == 6
    assert all(row.reason and row.raw_event for row in quarantine_rows)

    by_transaction = {row.transaction_id: row for row in current_rows}
    mismatches = []
    for item in oracle["expected_states"]:
        actual = by_transaction.get(item["transaction_id"])
        expected = item["expected_state"]
        if actual is None or (
            actual.scenario_id != item["scenario_id"]
            or actual.account_id != item["account_id"]
            or actual.customer_id != item["customer_id"]
            or actual.event_sequence != expected["last_event_sequence"]
            or actual.status != expected["status"]
            or Decimal(str(actual.amount)) != Decimal(expected["amount"])
            or actual.is_deleted != (not expected["exists"])
        ):
            mismatches.append(item["scenario_id"])
    assert not mismatches, mismatches

    state_before = {row.transaction_id: row.asDict(recursive=True) for row in current_rows}
    second = run_delta_transaction_merge(spark, paths, catalog=catalog, schema=schema, **names)
    state_after = {
        row.transaction_id: row.asDict(recursive=True)
        for row in spark.table(prefix + f"`{names['current_name']}`").collect()
    }
    assert second == first, (first, second)
    assert state_after == state_before

    customer_changes = [
        dict(change_id="customer-101-v1", customer_id=101, event_sequence=1,
             effective_at="2026-01-01T00:00:00Z", first_name="Ayu", last_name="Putri",
             email="ayu.v1@example.test", city="Jakarta", country="ID", risk_band="LOW"),
        dict(change_id="customer-101-v2", customer_id=101, event_sequence=2,
             effective_at="2026-02-01T00:00:00Z", first_name="Ayu", last_name="Putri",
             email="ayu.v2@example.test", city="Bandung", country="ID", risk_band="MEDIUM"),
    ]
    changes = spark.createDataFrame(customer_changes)
    customer_first = run_customer_scd2(
        spark, changes, catalog=catalog, schema=schema,
        table_name="c04_fixture_customer_scd2",
    )
    customer_second = run_customer_scd2(
        spark, changes, catalog=catalog, schema=schema,
        table_name="c04_fixture_customer_scd2",
    )
    versions = sorted(
        spark.table(prefix + "`c04_fixture_customer_scd2`").collect(),
        key=lambda row: row.version,
    )
    assert len(versions) == 2
    assert (versions[0].version, versions[1].version) == (1, 2)
    assert not versions[0].is_current and versions[1].is_current
    assert versions[0].valid_to == versions[1].valid_from
    assert customer_first["history_count"] == customer_second["history_count"] == 2
    assert customer_first["current_count"] == customer_second["current_count"] == 1
    assert customer_second["inserted"] == 0

    return {
        "status": "C04_FULL_FIXTURE_PASS",
        "event_sha256": event_sha256,
        "expected_states_checked": len(oracle["expected_states"]),
        "first_run": first,
        "rerun": second,
        "customer_first_run": customer_first,
        "customer_rerun": customer_second,
        "tables": {**names, "customer_name": "c04_fixture_customer_scd2"},
    }
