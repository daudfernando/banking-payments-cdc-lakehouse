"""Unit tests for source acquisition and profiling boundaries."""

from datetime import datetime, timedelta
from decimal import Decimal
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import pyarrow as pa
import pyarrow.parquet as pq

from ingestion import sqlshed_loader as loader


class FakeResponse:
    def __init__(self, content, *, url, status=200, content_type="application/octet-stream"):
        self._stream = io.BytesIO(content)
        self._url = url
        self.status = status
        self.headers = {"Content-Length": str(len(content)), "Content-Type": content_type}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, size=-1):
        return self._stream.read(size)

    def geturl(self):
        return self._url


def parquet_bytes():
    target = pa.BufferOutputStream()
    pq.write_table(pa.table({"id": [1, 2]}), target)
    return target.getvalue().to_pybytes()


class DownloadTests(unittest.TestCase):
    def test_transient_network_failure_retries_then_atomically_publishes_parquet(self):
        url = loader.BASE_URL + "branches.parquet"
        calls = []

        def opener(_request, timeout):
            calls.append(timeout)
            if len(calls) == 1:
                raise URLError("temporary")
            return FakeResponse(parquet_bytes(), url=url)

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "branches.parquet"
            result = loader.download_file(url, destination, attempts=2, backoff=0,
                                          opener=opener, sleep=lambda _: None)
            self.assertEqual(result["attempts"], 2)
            self.assertEqual(loader.validate_parquet(destination), 2)
            self.assertEqual(list(Path(directory).glob("*.part")), [])

    def test_permanent_http_error_does_not_overwrite_existing_file_or_retry(self):
        url = loader.BASE_URL + "branches.parquet"
        calls = []

        def opener(_request, timeout):
            calls.append(timeout)
            raise HTTPError(url, 404, "not found", {}, None)

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "branches.parquet"
            destination.write_bytes(b"existing")
            with self.assertRaises(loader.DownloadError):
                loader.download_file(url, destination, attempts=3, backoff=0,
                                     opener=opener, sleep=lambda _: None)
            self.assertEqual(len(calls), 1)
            self.assertEqual(destination.read_bytes(), b"existing")

    def test_invalid_html_response_is_rejected(self):
        url = loader.BASE_URL + "branches.parquet"
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(loader.DownloadError):
                loader.download_file(url, Path(directory) / "branches.parquet",
                                     attempts=1, opener=lambda *_args, **_kwargs:
                                     FakeResponse(b"<html>error</html>", url=url, content_type="text/html"))


class QualityRuleTests(unittest.TestCase):
    def test_technical_duplicate_ids_are_separate_from_suspected_card_pairs(self):
        start = datetime(2026, 1, 1, 10, 0)
        base = {"account_id": 7, "merchant_id": 8, "amount": Decimal("12.34"),
                "direction": "debit", "transaction_type": "card_payment"}
        rows = [
            {**base, "transaction_id": 1, "posted_at": start},
            {**base, "transaction_id": 2, "posted_at": start + timedelta(minutes=3)},
            {**base, "transaction_id": 99, "posted_at": start + timedelta(minutes=5)},
            {**base, "transaction_id": 99, "posted_at": start + timedelta(minutes=6)},
        ]
        technical = loader.key_audit([row["transaction_id"] for row in rows])
        suspected = loader.suspected_card_pairs(rows)
        self.assertEqual(technical["duplicate_id_groups"], 1)
        self.assertEqual(technical["excess_rows"], 1)
        self.assertEqual(suspected["adjacent_pair_count"], 1)
        self.assertEqual(suspected["excluded_technical_duplicate_or_null_id_rows"], 2)
        self.assertEqual(suspected["pairs"][0]["amount"], "12.34")
        self.assertEqual(suspected["action"], "review_only_no_rows_removed")

    def test_foreign_key_nulls_are_not_counted_as_orphans(self):
        result = loader.foreign_key_audit([1, None, 3, 3], [1, 2])
        self.assertEqual(result["null_count"], 1)
        self.assertEqual(result["orphan_rows"], 2)
        self.assertEqual(result["distinct_orphan_keys"], 1)


class CommandTests(unittest.TestCase):
    def test_missing_files_are_blocked_and_manual_links_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "profile.json"
            exit_code = loader.main(["--data-dir", str(Path(directory) / "data"),
                                     "--report", str(report)])
            payload = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(exit_code, 2)
            self.assertEqual(payload["status"], "BLOCKED")
            self.assertEqual(set(payload["manual_downloads"]), set(loader.EXPECTED_ROWS))
            self.assertNotIn("tables", payload)


if __name__ == "__main__":
    unittest.main()
