"""Local C07 reliability audit with explicit snapshot and CDC boundaries."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lakehouse.cdc.delta_merge import apply_transaction_batch


RAW = ROOT / "data" / "raw" / "sqlshed"
VALID = ROOT / "fixtures" / "generated" / "transaction_events_seed-20261124_n-130_000432acb0fa84be.jsonl"
INVALID = ROOT / "fixtures" / "invalid_transaction_events.jsonl"
EXPECTED = ROOT / "fixtures" / "expected_states.json"
PROFILE = ROOT / "docs" / "checkpoints" / "evidence" / "C01-profile.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def run_audit() -> dict:
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    oracle = json.loads(EXPECTED.read_text(encoding="utf-8"))
    if _sha256(VALID) != oracle["event_sha256"]:
        raise ValueError("C03 fixture hash differs from expected_states.json")

    source_files = {name: RAW / f"{name}.parquet" for name in (
        "branches", "merchants", "customers", "accounts", "transactions"
    )}
    source_counts = {name: pq.ParquetFile(path).metadata.num_rows for name, path in source_files.items()}
    source_hashes = {name: _sha256(path) for name, path in source_files.items()}
    expected_counts = {"branches": 40, "merchants": 800, "customers": 9000,
                       "accounts": 14000, "transactions": 320000}
    if source_counts != expected_counts:
        raise ValueError(f"SQL Shed row counts differ: {source_counts}")
    if any(source_hashes[name] != profile["tables"][name]["sha256"] for name in source_files):
        raise ValueError("SQL Shed source hash differs from the C01 profile")
    if any(fk["orphan_rows"] for fk in profile["audits"]["foreign_keys"].values()):
        raise ValueError("C01 source profile reports an orphan foreign key")

    account_rows = pq.read_table(source_files["accounts"], columns=["account_id", "currency"]).to_pylist()
    account_currency = {row["account_id"]: row["currency"] for row in account_rows}
    if len(account_currency) != 14000:
        raise ValueError("source account key is not unique")
    transactions = pq.read_table(source_files["transactions"], columns=[
        "transaction_id", "account_id", "direction", "amount", "merchant_id"
    ]).to_pylist()
    if len({row["transaction_id"] for row in transactions}) != 320000:
        raise ValueError("source transaction key is not unique")
    source_net_cents: dict[str, int] = defaultdict(int)
    direction_counts: Counter[str] = Counter()
    null_merchant_count = 0
    for row in transactions:
        currency = account_currency[row["account_id"]]
        cents = int(Decimal(row["amount"]) * 100)
        direction = row["direction"]
        if direction not in ("credit", "debit") or cents <= 0:
            raise ValueError("source direction or amount contract violated")
        source_net_cents[currency] += cents if direction == "credit" else -cents
        direction_counts[direction] += 1
        null_merchant_count += row["merchant_id"] is None

    # Independent vectorized projection is the local Gold reconciliation boundary.
    import pandas as pd

    projected = pq.read_table(source_files["transactions"], columns=[
        "account_id", "direction", "amount"
    ]).to_pandas().merge(
        pd.DataFrame(account_rows), on="account_id", how="left", validate="many_to_one"
    )
    projected["cents"] = projected["amount"].map(lambda value: int(value * 100))
    projected.loc[projected["direction"] == "debit", "cents"] *= -1
    projected_net_cents = {key: int(value) for key, value in projected.groupby("currency")["cents"].sum().items()}
    residual_cents = {
        currency: source_net_cents[currency] - projected_net_cents.get(currency, 0)
        for currency in sorted(source_net_cents)
    }
    if any(residual_cents.values()):
        raise ValueError(f"local source-to-projection residual: {residual_cents}")

    events = _read_jsonl(VALID)
    invalid = _read_jsonl(INVALID)
    result = apply_transaction_batch([*events, *invalid])
    if (len(events), len(invalid), len(result.event_history), len(result.current_state), len(result.quarantine)) != (
        130, 6, 130, 60, 6
    ):
        raise ValueError("CDC fixture counts differ")
    state_mismatch = []
    for item in oracle["expected_states"]:
        actual = result.current_state.get(item["transaction_id"])
        expected = item["expected_state"]
        if actual is None or (
            actual["event_sequence"] != expected["last_event_sequence"]
            or actual["status"] != expected["status"]
            or Decimal(actual["amount"]) != Decimal(expected["amount"])
            or actual["is_deleted"] != (not expected["exists"])
        ):
            state_mismatch.append(item["scenario_id"])
    if state_mismatch:
        raise ValueError(f"CDC state mismatches: {state_mismatch}")
    rerun = apply_transaction_batch(
        [*events, *invalid], event_history=result.event_history,
        current_state=result.current_state, quarantine=result.quarantine,
    )
    if rerun.event_history != result.event_history or rerun.current_state != result.current_state:
        raise ValueError("CDC rerun changed canonical state")

    suspected = profile["audits"]["suspected_card_payments"]
    return {
        "status": "LOCAL_RELIABILITY_PASS",
        "environment": "local_windows_pyarrow_pandas_reference_model",
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_counts": source_counts,
        "source_hashes": source_hashes,
        "source_currency_net_cents": dict(sorted(source_net_cents.items())),
        "projected_currency_net_cents": dict(sorted(projected_net_cents.items())),
        "unexplained_local_residual_cents": residual_cents,
        "direction_counts": dict(direction_counts),
        "null_merchant_count": null_merchant_count,
        "source_technical_duplicate_ids": 0,
        "suspected_card_adjacent_pairs_review_only": suspected["adjacent_pair_count"],
        "cdc_fixture_hash": oracle["event_sha256"],
        "cdc_received": len(events) + len(invalid),
        "cdc_history_count": len(result.event_history),
        "cdc_current_count": len(result.current_state),
        "cdc_quarantine_count": len(result.quarantine),
        "cdc_technical_duplicates_ignored": result.metrics["technical_duplicates_ignored"],
        "cdc_out_of_order_ignored": result.metrics["out_of_order_ignored"],
        "cdc_tombstone_count": sum(row["is_deleted"] for row in result.current_state.values()),
        "cdc_expected_states_checked": len(oracle["expected_states"]),
        "cdc_rerun_new_history": rerun.metrics["history_inserted"],
        "cdc_rerun_state_changes": rerun.metrics["state_changed"],
        "boundary": "SQL Shed source snapshot and C03 synthetic CDC state are separate",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/checkpoints/evidence/C07-quality.json")
    args = parser.parse_args()
    report = run_audit()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "output": str(args.output),
                      "source_counts": report["source_counts"],
                      "cdc_history_count": report["cdc_history_count"],
                      "cdc_quarantine_count": report["cdc_quarantine_count"]}))


if __name__ == "__main__":
    main()
