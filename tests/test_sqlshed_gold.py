"""C06 fact grain and aggregate reconciliation over the frozen SQL Shed source."""

from __future__ import annotations

import unittest
from pathlib import Path

import pyarrow.parquet as pq


ROOT = Path(__file__).resolve().parents[1] / "data" / "raw" / "sqlshed"


class SqlShedGoldTests(unittest.TestCase):
    def test_dimension_and_fact_grains_match_actual_source(self) -> None:
        expected = {
            "accounts": ("account_id", 14000),
            "customers": ("customer_id", 9000),
            "merchants": ("merchant_id", 800),
            "branches": ("branch_id", 40),
            "transactions": ("transaction_id", 320000),
        }
        for name, (key, count) in expected.items():
            with self.subTest(name=name):
                table = pq.read_table(ROOT / f"{name}.parquet", columns=[key])
                self.assertEqual(table.num_rows, count)
                self.assertEqual(len(set(table.column(key).to_pylist())), count)

    def test_daily_currency_aggregate_reconciles_without_dropping_rows(self) -> None:
        import pandas as pd

        tx = pq.read_table(ROOT / "transactions.parquet", columns=[
            "transaction_id", "account_id", "merchant_id", "posted_at", "direction", "amount"
        ]).to_pandas()
        accounts = pq.read_table(ROOT / "accounts.parquet", columns=[
            "account_id", "currency"
        ]).to_pandas()
        fact = tx.merge(accounts, on="account_id", how="left", validate="many_to_one")
        fact["posted_date_unzoned"] = fact["posted_at"].dt.date
        fact["signed_cents"] = fact["amount"].map(lambda value: int(value * 100))
        fact.loc[fact["direction"] == "debit", "signed_cents"] *= -1
        daily = fact.groupby(["posted_date_unzoned", "currency"], dropna=False).agg(
            transaction_count=("transaction_id", "count"),
            net_signed_cents=("signed_cents", "sum"),
        )
        self.assertEqual(len(fact), 320000)
        self.assertEqual(int(daily["transaction_count"].sum()), 320000)
        self.assertEqual(int(daily["net_signed_cents"].sum()), int(fact["signed_cents"].sum()))
        self.assertEqual(fact["currency"].isna().sum(), 0)
        self.assertEqual(fact["merchant_id"].isna().sum(), 124545)
        self.assertEqual(set(daily.index.get_level_values("currency")), {"EUR", "GBP", "USD"})


if __name__ == "__main__":
    unittest.main()
