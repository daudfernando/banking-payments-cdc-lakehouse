"""Deterministic synthetic transaction change-event generator for checkpoint C03.

This module creates fixtures only. It does not apply, merge, or otherwise process
CDC events into a destination state.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable, Sequence


DEFAULT_SEED = 20261124
DEFAULT_REPETITIONS = 10
DEFAULT_SOURCE_SYSTEM = "synthetic_transaction_cdc"
SCHEMA_VERSION = "1.0.0"
UUID_NAMESPACE = uuid.UUID("dce8a8dd-7206-49b7-9fd4-ef93f36ab899")

OPERATIONS = (
    "PAYMENT_CREATED",
    "PAYMENT_UPDATED",
    "PAYMENT_REVERSED",
    "PAYMENT_DELETED",
    "DUPLICATE_DELIVERY",
    "LATE_ARRIVING_EVENT",
)
REQUIRED_FIELDS = (
    "event_id",
    "transaction_id",
    "operation",
    "event_sequence",
    "event_timestamp",
    "emitted_at",
    "amount",
    "status",
    "source_system",
)


def _uuid(*parts: object) -> str:
    return str(uuid.uuid5(UUID_NAMESPACE, ":".join(str(part) for part in parts)))


def _timestamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_timestamp(value: object, field: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be an ISO-8601 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed


def load_valid_account_customer_pairs(
    accounts_path: Path | str,
    customers_path: Path | str,
) -> list[tuple[int, int]]:
    """Load valid account/customer pairs from the actual SQL Shed Parquet files."""
    import pyarrow.parquet as pq

    accounts = pq.read_table(accounts_path, columns=["account_id", "customer_id"])
    customers = pq.read_table(customers_path, columns=["customer_id"])
    customer_ids = {
        int(value)
        for value in customers.column("customer_id").to_pylist()
        if value is not None
    }
    pairs = {
        (int(row["account_id"]), int(row["customer_id"]))
        for row in accounts.to_pylist()
        if row["account_id"] is not None
        and row["customer_id"] is not None
        and int(row["customer_id"]) in customer_ids
    }
    if not pairs:
        raise ValueError("No valid account/customer pairs were found in SQL Shed inputs")
    return sorted(pairs)


def _event(
    *,
    scenario_id: str,
    transaction_id: str,
    account_id: int,
    customer_id: int,
    operation: str,
    sequence: int,
    event_timestamp: datetime,
    emitted_at: datetime,
    amount: Decimal,
    status: str,
    discriminator: str = "primary",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "event_id": _uuid(scenario_id, operation, sequence, discriminator),
        "transaction_id": transaction_id,
        "operation": operation,
        "event_sequence": sequence,
        "event_timestamp": _timestamp(event_timestamp),
        "emitted_at": _timestamp(emitted_at),
        "amount": format(amount.quantize(Decimal("0.01")), "f"),
        "status": status,
        "source_system": DEFAULT_SOURCE_SYSTEM,
        "account_id": account_id,
        "customer_id": customer_id,
        "scenario_id": scenario_id,
        "schema_version": SCHEMA_VERSION,
    }
    if extra:
        record.update(extra)
    return record


def _expected(
    scenario_id: str,
    scenario_type: str,
    transaction_id: str,
    account_id: int,
    customer_id: int,
    events: Sequence[dict[str, Any]],
    *,
    exists: bool,
    amount: str,
    status: str,
    last_sequence: int,
    ignored_event_ids: Sequence[str] = (),
) -> dict[str, Any]:
    return {
        "scenario_id": scenario_id,
        "scenario_type": scenario_type,
        "transaction_id": transaction_id,
        "account_id": account_id,
        "customer_id": customer_id,
        "event_ids": [event["event_id"] for event in events],
        "expected_state": {
            "exists": exists,
            "amount": amount,
            "status": status,
            "last_event_sequence": last_sequence,
            "ignored_event_ids": list(ignored_event_ids),
        },
    }


def generate_events(
    account_customer_pairs: Sequence[tuple[int, int]],
    *,
    seed: int = DEFAULT_SEED,
    repetitions: int = DEFAULT_REPETITIONS,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return deterministic arrival-ordered events and scenario expected states."""
    if repetitions < 1:
        raise ValueError("repetitions must be at least 1")
    required_pairs = repetitions * 6
    if len(account_customer_pairs) < required_pairs:
        raise ValueError(f"At least {required_pairs} valid account/customer pairs are required")

    rng = random.Random(seed)
    selected_pairs = rng.sample(list(account_customer_pairs), required_pairs)
    base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)
    all_events: list[dict[str, Any]] = []
    expected_states: list[dict[str, Any]] = []
    pair_index = 0

    for repetition in range(repetitions):
        for scenario_number, scenario_type in enumerate(OPERATIONS):
            account_id, customer_id = selected_pairs[pair_index]
            pair_index += 1
            scenario_id = f"{scenario_type.lower()}-{repetition + 1:03d}"
            transaction_id = _uuid("transaction", seed, scenario_id)
            start = base_time + timedelta(days=repetition, hours=scenario_number)
            original_amount = Decimal(rng.randrange(100, 100_000)) / Decimal("100")
            updated_amount = original_amount + Decimal("7.25")

            created = _event(
                scenario_id=scenario_id,
                transaction_id=transaction_id,
                account_id=account_id,
                customer_id=customer_id,
                operation="PAYMENT_CREATED",
                sequence=1,
                event_timestamp=start,
                emitted_at=start + timedelta(seconds=1),
                amount=original_amount,
                status="CREATED",
            )
            events = [created]
            expected_args: dict[str, Any] = {
                "exists": True,
                "amount": created["amount"],
                "status": "CREATED",
                "last_sequence": 1,
            }

            if scenario_type == "PAYMENT_UPDATED":
                updated = _event(
                    scenario_id=scenario_id,
                    transaction_id=transaction_id,
                    account_id=account_id,
                    customer_id=customer_id,
                    operation="PAYMENT_UPDATED",
                    sequence=2,
                    event_timestamp=start + timedelta(minutes=10),
                    emitted_at=start + timedelta(minutes=10, seconds=1),
                    amount=updated_amount,
                    status="UPDATED",
                )
                events.append(updated)
                expected_args.update(amount=updated["amount"], status="UPDATED", last_sequence=2)
            elif scenario_type == "PAYMENT_REVERSED":
                reversed_event = _event(
                    scenario_id=scenario_id,
                    transaction_id=transaction_id,
                    account_id=account_id,
                    customer_id=customer_id,
                    operation="PAYMENT_REVERSED",
                    sequence=2,
                    event_timestamp=start + timedelta(minutes=20),
                    emitted_at=start + timedelta(minutes=20, seconds=1),
                    amount=original_amount,
                    status="REVERSED",
                )
                events.append(reversed_event)
                expected_args.update(status="REVERSED", last_sequence=2)
            elif scenario_type == "PAYMENT_DELETED":
                deleted = _event(
                    scenario_id=scenario_id,
                    transaction_id=transaction_id,
                    account_id=account_id,
                    customer_id=customer_id,
                    operation="PAYMENT_DELETED",
                    sequence=2,
                    event_timestamp=start + timedelta(minutes=20),
                    emitted_at=start + timedelta(minutes=20, seconds=1),
                    amount=original_amount,
                    status="DELETED",
                )
                events.append(deleted)
                expected_args.update(exists=False, status="DELETED", last_sequence=2)
            elif scenario_type == "DUPLICATE_DELIVERY":
                updated = _event(
                    scenario_id=scenario_id,
                    transaction_id=transaction_id,
                    account_id=account_id,
                    customer_id=customer_id,
                    operation="PAYMENT_UPDATED",
                    sequence=2,
                    event_timestamp=start + timedelta(minutes=10),
                    emitted_at=start + timedelta(minutes=10, seconds=1),
                    amount=updated_amount,
                    status="UPDATED",
                )
                duplicate = _event(
                    scenario_id=scenario_id,
                    transaction_id=transaction_id,
                    account_id=account_id,
                    customer_id=customer_id,
                    operation="DUPLICATE_DELIVERY",
                    sequence=2,
                    event_timestamp=start + timedelta(minutes=10),
                    emitted_at=start + timedelta(minutes=12),
                    amount=updated_amount,
                    status="UPDATED",
                    extra={"duplicate_of_event_id": updated["event_id"]},
                )
                events.extend((updated, duplicate))
                expected_args.update(
                    amount=updated["amount"],
                    status="UPDATED",
                    last_sequence=2,
                    ignored_event_ids=[duplicate["event_id"]],
                )
            elif scenario_type == "LATE_ARRIVING_EVENT":
                current = _event(
                    scenario_id=scenario_id,
                    transaction_id=transaction_id,
                    account_id=account_id,
                    customer_id=customer_id,
                    operation="PAYMENT_UPDATED",
                    sequence=3,
                    event_timestamp=start + timedelta(minutes=30),
                    emitted_at=start + timedelta(minutes=31),
                    amount=updated_amount,
                    status="UPDATED",
                )
                late = _event(
                    scenario_id=scenario_id,
                    transaction_id=transaction_id,
                    account_id=account_id,
                    customer_id=customer_id,
                    operation="LATE_ARRIVING_EVENT",
                    sequence=2,
                    event_timestamp=start + timedelta(minutes=10),
                    emitted_at=start + timedelta(minutes=40),
                    amount=original_amount + Decimal("2.50"),
                    status="PENDING",
                )
                events.extend((current, late))
                expected_args.update(
                    amount=current["amount"],
                    status="UPDATED",
                    last_sequence=3,
                    ignored_event_ids=[late["event_id"]],
                )

            all_events.extend(events)
            expected_states.append(
                _expected(
                    scenario_id,
                    scenario_type,
                    transaction_id,
                    account_id,
                    customer_id,
                    events,
                    **expected_args,
                )
            )

    all_events.sort(key=lambda event: (event["emitted_at"], event["event_id"]))
    validate_event_collection(all_events)
    return all_events, expected_states


def validate_event(event: dict[str, Any]) -> None:
    missing = [field for field in REQUIRED_FIELDS if field not in event]
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(missing)}")
    for field in ("event_id", "transaction_id"):
        try:
            uuid.UUID(str(event[field]))
        except (ValueError, AttributeError) as exc:
            raise ValueError(f"{field} must be a valid UUID") from exc
    if event["operation"] not in OPERATIONS:
        raise ValueError(f"Unsupported operation: {event['operation']}")
    if not isinstance(event["event_sequence"], int) or isinstance(event["event_sequence"], bool):
        raise ValueError("event_sequence must be an integer")
    if event["event_sequence"] < 1:
        raise ValueError("event_sequence must be positive")
    event_time = _parse_timestamp(event["event_timestamp"], "event_timestamp")
    emitted_time = _parse_timestamp(event["emitted_at"], "emitted_at")
    if emitted_time < event_time:
        raise ValueError("emitted_at cannot precede event_timestamp")
    try:
        amount = Decimal(str(event["amount"]))
    except InvalidOperation as exc:
        raise ValueError("amount must be a decimal value") from exc
    if not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -2:
        raise ValueError("amount must be positive with at most two decimal places")
    if not isinstance(event["status"], str) or not event["status"]:
        raise ValueError("status must be a non-empty string")
    if not isinstance(event["source_system"], str) or not event["source_system"]:
        raise ValueError("source_system must be a non-empty string")


def validate_event_collection(events: Iterable[dict[str, Any]]) -> None:
    ordered = list(events)
    if not ordered:
        raise ValueError("Event collection cannot be empty")
    event_ids: set[str] = set()
    by_transaction: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in ordered:
        validate_event(event)
        if event["event_id"] in event_ids:
            raise ValueError(f"Duplicate event_id: {event['event_id']}")
        event_ids.add(event["event_id"])
        by_transaction[event["transaction_id"]].append(event)

    for transaction_id, transaction_events in by_transaction.items():
        seen_ids: set[str] = set()
        highest_sequence = 0
        for event in sorted(transaction_events, key=lambda item: (item["emitted_at"], item["event_id"])):
            operation = event["operation"]
            sequence = event["event_sequence"]
            if operation == "DUPLICATE_DELIVERY":
                original_id = event.get("duplicate_of_event_id")
                if original_id not in seen_ids:
                    raise ValueError(f"Duplicate delivery for {transaction_id} lacks an earlier target")
                target = next(item for item in transaction_events if item["event_id"] == original_id)
                if sequence != target["event_sequence"]:
                    raise ValueError("Duplicate delivery sequence must match its target")
            elif operation == "LATE_ARRIVING_EVENT":
                if sequence >= highest_sequence:
                    raise ValueError("Late-arriving event must arrive behind a higher sequence")
            elif sequence <= highest_sequence:
                raise ValueError(f"Non-increasing event sequence for {transaction_id}")
            highest_sequence = max(highest_sequence, sequence)
            seen_ids.add(event["event_id"])


def _canonical_jsonl(events: Sequence[dict[str, Any]]) -> bytes:
    lines = [json.dumps(event, sort_keys=True, separators=(",", ":")) for event in events]
    return ("\n".join(lines) + "\n").encode("utf-8")


def write_immutable_bytes(path: Path, content: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    except FileExistsError:
        if path.read_bytes() != content:
            raise FileExistsError(f"Refusing to overwrite immutable artifact: {path}")
        return path
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    return path


def write_event_fixture(
    events: Sequence[dict[str, Any]], output_dir: Path | str, *, seed: int
) -> tuple[Path, str]:
    validate_event_collection(events)
    content = _canonical_jsonl(events)
    digest = hashlib.sha256(content).hexdigest()
    filename = f"transaction_events_seed-{seed}_n-{len(events)}_{digest[:16]}.jsonl"
    return write_immutable_bytes(Path(output_dir) / filename, content), digest


def write_expected_states(
    path: Path | str,
    expected_states: Sequence[dict[str, Any]],
    *,
    seed: int,
    event_path: Path,
    event_sha256: str,
    events: Sequence[dict[str, Any]],
) -> Path:
    operation_counts = Counter(event["operation"] for event in events)
    document = {
        "schema_version": SCHEMA_VERSION,
        "generator_seed": seed,
        "event_file": event_path.name,
        "event_sha256": event_sha256,
        "event_count": len(events),
        "scenario_count": len(expected_states),
        "operation_counts": dict(sorted(operation_counts.items())),
        "sequence_policy": {
            "normal": "strictly increasing per transaction",
            "duplicate_delivery": "reuses the target sequence and is ignored",
            "late_arriving_event": "arrives after a higher sequence and is ignored",
        },
        "expected_states": list(expected_states),
    }
    content = (json.dumps(document, indent=2, sort_keys=True) + "\n").encode("utf-8")
    return write_immutable_bytes(Path(path), content)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accounts", type=Path, default=Path("data/raw/sqlshed/accounts.parquet"))
    parser.add_argument("--customers", type=Path, default=Path("data/raw/sqlshed/customers.parquet"))
    parser.add_argument("--output-dir", type=Path, default=Path("fixtures/generated"))
    parser.add_argument("--expected-states", type=Path, default=Path("fixtures/expected_states.json"))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--repetitions", type=int, default=DEFAULT_REPETITIONS)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    pairs = load_valid_account_customer_pairs(args.accounts, args.customers)
    events, expected_states = generate_events(pairs, seed=args.seed, repetitions=args.repetitions)
    event_path, digest = write_event_fixture(events, args.output_dir, seed=args.seed)
    expected_path = write_expected_states(
        args.expected_states,
        expected_states,
        seed=args.seed,
        event_path=event_path,
        event_sha256=digest,
        events=events,
    )
    print(
        json.dumps(
            {
                "status": "PASS",
                "seed": args.seed,
                "events": len(events),
                "scenarios": len(expected_states),
                "event_file": str(event_path),
                "event_sha256": digest,
                "expected_states": str(expected_path),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
