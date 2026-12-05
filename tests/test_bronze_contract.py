"""Local contract tests for the C02 Bronze bootstrap control plane."""

from pathlib import Path
import unittest

from lakehouse.bronze.bootstrap import (
    BronzeConfig,
    DATASETS,
    EXPECTED_SOURCE_COUNTS,
    METADATA_COLUMNS,
    decide_bootstrap_action,
)


class BronzeConfigTests(unittest.TestCase):
    def test_configuration_builds_qualified_targets_without_workspace_hardcode(self):
        config = BronzeConfig(
            catalog="portfolio_catalog",
            schema="banking_bronze",
            source_base_path="/Volumes/portfolio_catalog/landing/sqlshed/raw",
            batch_id="sqlshed_bootstrap_20261124",
        )
        self.assertEqual(
            config.quoted_table("transactions"),
            "`portfolio_catalog`.`banking_bronze`.`bronze_transactions`",
        )
        self.assertEqual(
            config.source_path("accounts"),
            "/Volumes/portfolio_catalog/landing/sqlshed/raw/accounts.parquet",
        )

    def test_invalid_or_empty_configuration_fails_before_spark_write(self):
        valid = dict(
            catalog="portfolio_catalog",
            schema="banking_bronze",
            source_base_path="/Volumes/portfolio_catalog/landing/sqlshed/raw",
            batch_id="batch_1",
        )
        for field, value in (
            ("catalog", "bad-name"),
            ("schema", "x; DROP SCHEMA y"),
            ("source_base_path", ""),
            ("source_base_path", "https://sqlshed.com/file.parquet"),
            ("batch_id", ""),
        ):
            candidate = {**valid, field: value}
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                BronzeConfig(**candidate)

    def test_contract_has_five_source_tables_and_required_metadata(self):
        self.assertEqual(DATASETS, ("branches", "merchants", "customers", "accounts", "transactions"))
        self.assertEqual(
            EXPECTED_SOURCE_COUNTS,
            {"branches": 40, "merchants": 800, "customers": 9_000,
             "accounts": 14_000, "transactions": 320_000},
        )
        self.assertEqual(
            METADATA_COLUMNS,
            ("source_system", "batch_id", "ingested_at", "source_file", "schema_version"),
        )


class BootstrapDecisionTests(unittest.TestCase):
    def test_empty_table_writes_and_complete_same_batch_skips(self):
        self.assertEqual(
            decide_bootstrap_action(total_target_rows=0, existing_batch_rows=0, source_rows=40),
            "WRITE",
        )
        self.assertEqual(
            decide_bootstrap_action(total_target_rows=40, existing_batch_rows=40, source_rows=40),
            "SKIP",
        )

    def test_partial_oversized_other_or_mixed_batch_is_refused(self):
        unsafe_states = (
            dict(total_target_rows=20, existing_batch_rows=20, source_rows=40),
            dict(total_target_rows=41, existing_batch_rows=41, source_rows=40),
            dict(total_target_rows=40, existing_batch_rows=0, source_rows=40),
            dict(total_target_rows=80, existing_batch_rows=40, source_rows=40),
        )
        for state in unsafe_states:
            with self.subTest(state=state), self.assertRaises(RuntimeError):
                decide_bootstrap_action(**state)

    def test_negative_counts_are_invalid(self):
        with self.assertRaises(ValueError):
            decide_bootstrap_action(total_target_rows=-1, existing_batch_rows=0, source_rows=40)


class NotebookBoundaryTests(unittest.TestCase):
    def test_notebook_exposes_configuration_and_contains_no_deduplication(self):
        notebook = Path("lakehouse/bronze/01_bootstrap_sqlshed_bronze.py").read_text(encoding="utf-8")
        for parameter in ("catalog", "schema", "source_base_path", "batch_id", "schema_version"):
            self.assertIn(f'dbutils.widgets.text("{parameter}"', notebook)
        forbidden = ("dropDuplicates(", ".distinct(", "silver_", "gold_")
        for token in forbidden:
            self.assertNotIn(token, notebook)


if __name__ == "__main__":
    unittest.main()
