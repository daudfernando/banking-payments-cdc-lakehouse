"""TDD contract for C04 transaction CDC and Delta MERGE semantics."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from lakehouse.cdc.delta_merge import (
    HISTORY_MERGE_SQL,
    CURRENT_STATE_MERGE_SQL,
    apply_transaction_batch,
)


ROOT = Path(__file__).resolve().parents[1]
EVENT_FILE = next((ROOT / "fixtures" / "generated").glob("transaction_events_seed-*.jsonl"))
INVALID_FILE = ROOT / "fixtures" / "invalid_transaction_events.jsonl"


def load_jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


class TransactionDeltaMergeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.events = load_jsonl(EVENT_FILE)

    def test_insert_update_reversal_and_tombstone(self) -> None:
        selected = []
        for scenario in (
            "payment_created-001",
            "payment_updated-001",
            "payment_reversed-001",
            "payment_deleted-001",
        ):
            selected.extend(event for event in self.events if event["scenario_id"] == scenario)
        result = apply_transaction_batch(selected)
        by_scenario = {row["scenario_id"]: row for row in result.current_state.values()}
        self.assertEqual(by_scenario["payment_created-001"]["status"], "CREATED")
        self.assertEqual(by_scenario["payment_updated-001"]["status"], "UPDATED")
        self.assertEqual(by_scenario["payment_reversed-001"]["status"], "REVERSED")
        self.assertFalse(by_scenario["payment_reversed-001"]["is_deleted"])
        self.assertEqual(by_scenario["payment_deleted-001"]["status"], "DELETED")
        self.assertTrue(by_scenario["payment_deleted-001"]["is_deleted"])

    def test_rerun_is_idempotent_and_history_is_immutable(self) -> None:
        first = apply_transaction_batch(self.events)
        history_before = copy.deepcopy(first.event_history)
        state_before = copy.deepcopy(first.current_state)
        second = apply_transaction_batch(
            self.events,
            event_history=first.event_history,
            current_state=first.current_state,
            quarantine=first.quarantine,
        )
        self.assertEqual(second.event_history, history_before)
        self.assertEqual(second.current_state, state_before)
        self.assertEqual(second.metrics["history_inserted"], 0)
        self.assertEqual(second.metrics["state_changed"], 0)

    def test_duplicate_and_out_of_order_events_do_not_replace_newer_state(self) -> None:
        selected = [
            event
            for event in self.events
            if event["scenario_id"] in {"duplicate_delivery-001", "late_arriving_event-001"}
        ]
        result = apply_transaction_batch(selected)
        duplicate_state = next(
            row for row in result.current_state.values() if row["scenario_id"] == "duplicate_delivery-001"
        )
        late_state = next(
            row for row in result.current_state.values() if row["scenario_id"] == "late_arriving_event-001"
        )
        self.assertEqual(duplicate_state["event_sequence"], 2)
        self.assertEqual(duplicate_state["operation"], "PAYMENT_UPDATED")
        self.assertEqual(late_state["event_sequence"], 3)
        self.assertEqual(late_state["operation"], "PAYMENT_UPDATED")
        self.assertEqual(result.metrics["technical_duplicates_ignored"], 1)
        self.assertEqual(result.metrics["out_of_order_ignored"], 1)

    def test_invalid_events_are_quarantined(self) -> None:
        invalid = load_jsonl(INVALID_FILE)
        result = apply_transaction_batch(invalid)
        self.assertEqual(len(result.event_history), 0)
        self.assertEqual(len(result.current_state), 0)
        self.assertEqual(len(result.quarantine), len(invalid))
        self.assertTrue(all(row["reason"] for row in result.quarantine.values()))

    def test_technical_duplicate_is_not_business_double_posting(self) -> None:
        created = next(event for event in self.events if event["operation"] == "PAYMENT_CREATED")
        similar = copy.deepcopy(created)
        similar["event_id"] = "d7681d03-785b-5ec8-8774-f16f5625cf6b"
        similar["transaction_id"] = "4af84baf-d7bf-53a5-9f5b-d09db07ced1f"
        similar["scenario_id"] = "suspected-double-posting-kept"
        result = apply_transaction_batch([created, similar])
        self.assertEqual(len(result.current_state), 2)
        self.assertEqual(result.metrics["technical_duplicates_ignored"], 0)

    def test_delta_sql_is_insert_only_for_history_and_sequence_guarded_for_state(self) -> None:
        normalized_history = " ".join(HISTORY_MERGE_SQL.upper().split())
        normalized_state = " ".join(CURRENT_STATE_MERGE_SQL.upper().split())
        self.assertIn("MERGE INTO", normalized_history)
        self.assertIn("WHEN NOT MATCHED THEN INSERT", normalized_history)
        self.assertNotIn("WHEN MATCHED THEN UPDATE", normalized_history)
        self.assertIn("S.EVENT_SEQUENCE > T.EVENT_SEQUENCE", normalized_state)
        self.assertIn("IS_DELETED", normalized_state)


if __name__ == "__main__":
    unittest.main()
