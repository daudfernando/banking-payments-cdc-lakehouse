"""TDD contract for C04 customer SCD Type 2 semantics."""

from __future__ import annotations

import copy
import unittest

from lakehouse.silver.customer_scd2 import CUSTOMER_CLOSE_SQL, apply_customer_changes


CHANGES = [
    {
        "change_id": "customer-101-v1",
        "customer_id": 101,
        "event_sequence": 1,
        "effective_at": "2026-01-01T00:00:00Z",
        "first_name": "Ayu",
        "last_name": "Putri",
        "email": "ayu.v1@example.test",
        "city": "Jakarta",
        "country": "ID",
        "risk_band": "LOW",
    },
    {
        "change_id": "customer-101-v2",
        "customer_id": 101,
        "event_sequence": 2,
        "effective_at": "2026-02-01T00:00:00Z",
        "first_name": "Ayu",
        "last_name": "Putri",
        "email": "ayu.v2@example.test",
        "city": "Bandung",
        "country": "ID",
        "risk_band": "MEDIUM",
    },
]


class CustomerScd2Tests(unittest.TestCase):
    def test_history_is_traceable_with_required_scd2_columns(self) -> None:
        result = apply_customer_changes(CHANGES)
        history = sorted(result.history, key=lambda row: row["version"])
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["valid_from"], "2026-01-01T00:00:00Z")
        self.assertEqual(history[0]["valid_to"], "2026-02-01T00:00:00Z")
        self.assertFalse(history[0]["is_current"])
        self.assertEqual(history[0]["version"], 1)
        self.assertEqual(history[1]["valid_from"], "2026-02-01T00:00:00Z")
        self.assertIsNone(history[1]["valid_to"])
        self.assertTrue(history[1]["is_current"])
        self.assertEqual(history[1]["version"], 2)

    def test_rerun_is_idempotent(self) -> None:
        first = apply_customer_changes(CHANGES)
        before = copy.deepcopy(first.history)
        second = apply_customer_changes(CHANGES, history=first.history)
        self.assertEqual(second.history, before)
        self.assertEqual(second.metrics["inserted"], 0)

    def test_old_customer_change_cannot_replace_current_version(self) -> None:
        first = apply_customer_changes(CHANGES)
        stale = dict(CHANGES[0], change_id="customer-101-stale", email="stale@example.test")
        second = apply_customer_changes([stale], history=first.history)
        current = next(row for row in second.history if row["is_current"])
        self.assertEqual(current["email"], "ayu.v2@example.test")
        self.assertEqual(current["event_sequence"], 2)
        self.assertEqual(second.metrics["stale_ignored"], 1)

    def test_customer_close_sql_is_sequence_guarded(self) -> None:
        normalized = " ".join(CUSTOMER_CLOSE_SQL.upper().split())
        self.assertIn("MERGE INTO", normalized)
        self.assertIn("T.IS_CURRENT = TRUE", normalized)
        self.assertIn("S.EVENT_SEQUENCE > T.EVENT_SEQUENCE", normalized)
        self.assertIn("VALID_TO", normalized)
        self.assertIn("IS_CURRENT = FALSE", normalized)


if __name__ == "__main__":
    unittest.main()
