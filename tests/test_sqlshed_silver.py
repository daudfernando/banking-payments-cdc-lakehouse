"""C05 source-grain and enrichment contracts over the actual SQL Shed files."""

from __future__ import annotations

import unittest
from decimal import Decimal
from pathlib import Path

import pyarrow.parquet as pq

from lakehouse.silver.sqlshed_snapshot import _qualified, signed_amount


ROOT = Path(__file__).resolve().parents[1] / "data" / "raw" / "sqlshed"


class SqlShedSilverTests(unittest.TestCase):
    def test_signed_amount_preserves_decimal_and_direction(self) -> None:
        self.assertEqual(signed_amount(Decimal("12.34"), "credit"), Decimal("12.34"))
        self.assertEqual(signed_amount(Decimal("12.34"), "debit"), Decimal("-12.34"))
        for direction in ("other", "", None):
            with self.assertRaises(ValueError):
                signed_amount(Decimal("12.34"), direction)
        with self.assertRaises(ValueError):
            signed_amount(Decimal("0.00"), "debit")

    def test_identifiers_are_quoted_and_unsafe_names_refused(self) -> None:
        self.assertEqual(
            _qualified("workspace", "default", "silver_sqlshed_transactions"),
            "`workspace`.`default`.`silver_sqlshed_transactions`",
        )
        with self.assertRaises(ValueError):
            _qualified("workspace", "default; DROP TABLE x", "silver")

    def test_actual_source_joins_preserve_transaction_grain(self) -> None:
        import pandas as pd

        tx = pq.read_table(ROOT / "transactions.parquet", columns=[
            "transaction_id", "account_id", "merchant_id", "posted_at", "direction", "amount"
        ]).to_pandas()
        accounts = pq.read_table(ROOT / "accounts.parquet", columns=[
            "account_id", "customer_id", "currency", "opened_on", "closed_on"
        ]).to_pandas()
        customers = pq.read_table(ROOT / "customers.parquet", columns=[
            "customer_id", "home_branch_id"
        ]).to_pandas()
        merchants = pq.read_table(ROOT / "merchants.parquet", columns=["merchant_id"]).to_pandas()
        branches = pq.read_table(ROOT / "branches.parquet", columns=["branch_id"]).to_pandas()
        result = tx.merge(accounts, on="account_id", how="left", validate="many_to_one")
        result = result.merge(customers, on="customer_id", how="left", validate="many_to_one")
        result = result.merge(merchants, on="merchant_id", how="left", validate="many_to_one", indicator="merchant_join")
        result = result.merge(branches, left_on="home_branch_id", right_on="branch_id", how="left", validate="many_to_one")
        self.assertEqual(len(result), 320000)
        self.assertEqual(result["transaction_id"].nunique(), 320000)
        self.assertEqual(result["merchant_id"].isna().sum(), 124545)
        self.assertEqual(result["merchant_join"].value_counts()["left_only"], 124545)
        self.assertEqual(result["customer_id"].isna().sum(), 0)
        self.assertEqual(result["currency"].isna().sum(), 0)
        self.assertEqual(result["home_branch_id"].isna().sum(), 0)
        self.assertEqual(result["branch_id"].isna().sum(), 0)
        self.assertEqual(set(result["direction"].unique()), {"credit", "debit"})
        self.assertEqual(set(result["currency"].unique()), {"EUR", "GBP", "USD"})
        posted_date = result["posted_at"].dt.date
        lifecycle_warning = (
            (posted_date < result["opened_on"])
            | (result["closed_on"].notna() & (posted_date > result["closed_on"]))
        )
        self.assertEqual(int(lifecycle_warning.sum()), 163900)
        self.assertEqual(len(result.loc[lifecycle_warning]) + len(result.loc[~lifecycle_warning]), 320000)


if __name__ == "__main__":
    unittest.main()
