"""C09 measured local reference-model baseline and replay recovery."""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lakehouse.cdc.delta_merge import apply_transaction_batch  # noqa: E402


VALID = ROOT / "fixtures/generated/transaction_events_seed-20261124_n-130_000432acb0fa84be.jsonl"
INVALID = ROOT / "fixtures/invalid_transaction_events.jsonl"


def _load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _digest(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _same(left, right) -> bool:
    return (
        left.event_history == right.event_history
        and left.current_state == right.current_state
        and left.quarantine == right.quarantine
    )


def _elapsed_ms(call):
    started = time.perf_counter_ns()
    value = call()
    return value, (time.perf_counter_ns() - started) / 1_000_000


def run_benchmark(repetitions: int = 5) -> dict:
    if repetitions < 3:
        raise ValueError("at least three repetitions are required")
    events = _load(VALID)
    invalid = _load(INVALID)
    baseline = [row for row in events if row["operation"] == "PAYMENT_CREATED"]
    delta = [row for row in events if row["operation"] != "PAYMENT_CREATED"] + invalid
    if (len(baseline), len(delta), len(events), len(invalid)) != (60, 76, 130, 6):
        raise ValueError("frozen fixture proportions changed")
    full_input = [*events, *invalid]
    raw_durations: list[dict[str, float]] = []
    reference = None
    for run_number in range(1, repetitions + 1):
        full, full_ms = _elapsed_ms(lambda: apply_transaction_batch(full_input))
        seeded, baseline_ms = _elapsed_ms(lambda: apply_transaction_batch(baseline))
        incremental, delta_ms = _elapsed_ms(lambda: apply_transaction_batch(
            delta, event_history=seeded.event_history,
            current_state=seeded.current_state, quarantine=seeded.quarantine,
        ))
        if not _same(full, incremental):
            raise ValueError(f"incremental final state differs in run {run_number}")
        if reference is not None and not _same(reference, full):
            raise ValueError("full reference changed between repetitions")
        reference = full
        raw_durations.append({
            "run": run_number, "full_rebuild_ms": full_ms,
            "baseline_setup_ms": baseline_ms, "incremental_delta_ms": delta_ms,
            "incremental_end_to_end_ms": baseline_ms + delta_ms,
        })

    assert reference is not None
    seeded = apply_transaction_batch(baseline)
    first_half = delta[:len(delta) // 2]
    second_half = delta[len(delta) // 2:]
    interrupted = apply_transaction_batch(
        first_half, event_history=seeded.event_history,
        current_state=seeded.current_state, quarantine=seeded.quarantine,
    )
    replayed = apply_transaction_batch(
        first_half, event_history=interrupted.event_history,
        current_state=interrupted.current_state, quarantine=interrupted.quarantine,
    )
    recovered = apply_transaction_batch(
        second_half, event_history=replayed.event_history,
        current_state=replayed.current_state, quarantine=replayed.quarantine,
    )
    if not _same(reference, recovered):
        raise ValueError("recovered state differs from uninterrupted reference")
    return {
        "status": "LOCAL_RECOVERY_PASS",
        "environment": "local_windows_python_reference_model",
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "valid_input_sha256": hashlib.sha256(VALID.read_bytes()).hexdigest(),
        "invalid_input_sha256": hashlib.sha256(INVALID.read_bytes()).hexdigest(),
        "baseline_event_count": len(baseline),
        "delta_record_count": len(delta),
        "raw_durations_ms": raw_durations,
        "median_full_rebuild_ms": statistics.median(row["full_rebuild_ms"] for row in raw_durations),
        "median_baseline_setup_ms": statistics.median(row["baseline_setup_ms"] for row in raw_durations),
        "median_incremental_delta_ms": statistics.median(row["incremental_delta_ms"] for row in raw_durations),
        "median_incremental_end_to_end_ms": statistics.median(row["incremental_end_to_end_ms"] for row in raw_durations),
        "final_history_count": len(reference.event_history),
        "final_current_count": len(reference.current_state),
        "final_quarantine_count": len(reference.quarantine),
        "final_state_sha256": _digest(reference.current_state),
        "final_history_sha256": _digest(reference.event_history),
        "final_quarantine_sha256": _digest(reference.quarantine),
        "replay_half_new_history": replayed.metrics["history_inserted"],
        "replay_half_state_changes": replayed.metrics["state_changed"],
        "recovery_matches_uninterrupted": True,
        "timing_scope": "in-memory Python reducer only; excludes source read, Spark, Delta, network, and Gold visibility",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/checkpoints/evidence/C09-baseline.json")
    args = parser.parse_args()
    result = run_benchmark(args.repetitions)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "output": str(args.output),
                      "recovery_matches_uninterrupted": result["recovery_matches_uninterrupted"],
                      "repetitions": args.repetitions}))


if __name__ == "__main__":
    main()
