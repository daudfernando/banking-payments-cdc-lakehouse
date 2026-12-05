"""Contract tests for the checkpoint C03 synthetic transaction generator."""

from __future__ import annotations

import json
import tempfile
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from ingestion.transaction_generator import (
    DEFAULT_REPETITIONS,
    DEFAULT_SEED,
    OPERATIONS,
    REQUIRED_FIELDS,
    generate_events,
    load_valid_account_customer_pairs,
    validate_event,
    validate_event_collection,
    write_event_fixture,
)


ROOT = Path(__file__).resolve().parents[1]
ACCOUNTS = ROOT / "data" / "raw" / "sqlshed" / "accounts.parquet"
CUSTOMERS = ROOT / "data" / "raw" / "sqlshed" / "customers.parquet"
INVALID_FIXTURE = ROOT / "fixtures" / "invalid_transaction_events.jsonl"


class TransactionGeneratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.pairs = load_valid_account_customer_pairs(ACCOUNTS, CUSTOMERS)
        cls.events, cls.expected_states = generate_events(
            cls.pairs, seed=DEFAULT_SEED, repetitions=DEFAULT_REPETITIONS
        )

    def test_uses_actual_valid_sqlshed_account_customer_pairs(self) -> None:
        valid_pairs = set(self.pairs)
        referenced = {(event["account_id"], event["customer_id"]) for event in self.events}
        self.assertTrue(referenced)
        self.assertTrue(referenced.issubset(valid_pairs))
        self.assertEqual(len(referenced), DEFAULT_REPETITIONS * len(OPERATIONS))

    def test_default_output_has_at_least_100_events_and_every_scenario(self) -> None:
        self.assertEqual(len(self.events), 130)
        self.assertGreaterEqual(len(self.events), 100)
        operation_counts = Counter(event["operation"] for event in self.events)
        self.assertEqual(set(operation_counts), set(OPERATIONS))
        self.assertTrue(all(operation_counts[operation] > 0 for operation in OPERATIONS))

    def test_every_event_satisfies_required_contract(self) -> None:
        for event in self.events:
            self.assertTrue(set(REQUIRED_FIELDS).issubset(event))
            validate_event(event)
        validate_event_collection(self.events)

    def test_generation_is_byte_reproducible_for_same_seed(self) -> None:
        second_events, second_expected = generate_events(
            self.pairs, seed=DEFAULT_SEED, repetitions=DEFAULT_REPETITIONS
        )
        first_bytes = json.dumps(self.events, sort_keys=True, separators=(",", ":")).encode()
        second_bytes = json.dumps(second_events, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(first_bytes, second_bytes)
        self.assertEqual(self.expected_states, second_expected)

    def test_different_seed_changes_generated_identity(self) -> None:
        different, _ = generate_events(
            self.pairs, seed=DEFAULT_SEED + 1, repetitions=DEFAULT_REPETITIONS
        )
        self.assertNotEqual(
            [event["transaction_id"] for event in self.events],
            [event["transaction_id"] for event in different],
        )

    def test_sequence_exceptions_are_explicit_and_verifiable(self) -> None:
        grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
        for event in self.events:
            grouped[event["transaction_id"]].append(event)

        for transaction_events in grouped.values():
            arrival_order = sorted(
                transaction_events,
                key=lambda event: (event["emitted_at"], event["event_id"]),
            )
            highest = 0
            for event in arrival_order:
                sequence = int(event["event_sequence"])
                if event["operation"] == "DUPLICATE_DELIVERY":
                    target = next(
                        item
                        for item in arrival_order
                        if item["event_id"] == event["duplicate_of_event_id"]
                    )
                    self.assertEqual(sequence, target["event_sequence"])
                elif event["operation"] == "LATE_ARRIVING_EVENT":
                    self.assertLess(sequence, highest)
                else:
                    self.assertGreater(sequence, highest)
                highest = max(highest, sequence)

    def test_no_unintended_identifier_conflicts(self) -> None:
        event_ids = [event["event_id"] for event in self.events]
        transaction_ids = [state["transaction_id"] for state in self.expected_states]
        scenario_ids = [state["scenario_id"] for state in self.expected_states]
        self.assertEqual(len(event_ids), len(set(event_ids)))
        self.assertEqual(len(transaction_ids), len(set(transaction_ids)))
        self.assertEqual(len(scenario_ids), len(set(scenario_ids)))

    def test_expected_state_exists_for_each_scenario_instance(self) -> None:
        scenario_ids = {event["scenario_id"] for event in self.events}
        expected_ids = {state["scenario_id"] for state in self.expected_states}
        self.assertEqual(scenario_ids, expected_ids)
        self.assertEqual(len(self.expected_states), DEFAULT_REPETITIONS * len(OPERATIONS))
        expected_types = {state["scenario_type"] for state in self.expected_states}
        self.assertEqual(expected_types, set(OPERATIONS))

    def test_content_addressed_fixture_is_idempotent_but_never_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            path, digest = write_event_fixture(self.events, directory, seed=DEFAULT_SEED)
            original = path.read_bytes()
            repeated_path, repeated_digest = write_event_fixture(
                self.events, directory, seed=DEFAULT_SEED
            )
            self.assertEqual(path, repeated_path)
            self.assertEqual(digest, repeated_digest)
            self.assertEqual(path.read_bytes(), original)

            path.write_bytes(b"tampered\n")
            with self.assertRaisesRegex(FileExistsError, "Refusing to overwrite"):
                write_event_fixture(self.events, directory, seed=DEFAULT_SEED)

    def test_invalid_fixture_is_separate_and_every_record_is_rejected(self) -> None:
        invalid_records = [
            json.loads(line)
            for line in INVALID_FIXTURE.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertGreaterEqual(len(invalid_records), 6)
        for record in invalid_records:
            with self.subTest(case=record.get("invalid_case")):
                with self.assertRaises(ValueError):
                    validate_event(record)


if __name__ == "__main__":
    unittest.main()
