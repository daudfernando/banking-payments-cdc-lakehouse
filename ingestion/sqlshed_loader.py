"""Download and profile the complete public SQL Shed banking dataset locally.

No transformed data is written. Exit codes: 0 audited, 1 validation failed,
2 blocked (missing downloads, dependency, or network). Test fixtures are never
used as a substitute for the downloaded source data.
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PAGE = "https://sqlshed.com/practice-datasets/banking-transactions/"
BASE_URL = "https://sqlshed.com/datasets/banking_transactions/"
EXPECTED_ROWS = {"branches": 40, "merchants": 800, "customers": 9000,
                 "accounts": 14000, "transactions": 320000}
PRIMARY_KEYS = {name: name[:-1] + "_id" for name in EXPECTED_ROWS}
PRIMARY_KEYS["branches"] = "branch_id"
FOREIGN_KEYS = [("customers", "home_branch_id", "branches", "branch_id"),
                ("accounts", "customer_id", "customers", "customer_id"),
                ("transactions", "account_id", "accounts", "account_id"),
                ("transactions", "merchant_id", "merchants", "merchant_id")]
RETRY_HTTP = {408, 429, 500, 502, 503, 504}


class DownloadError(RuntimeError):
    pass


def validate_parquet(path):
    import pyarrow.parquet as pq
    if path.stat().st_size < 12:
        raise DownloadError("File too short for Parquet")
    with path.open("rb") as stream:
        first = stream.read(4)
        stream.seek(-4, 2)
        last = stream.read(4)
    if first != b"PAR1" or last != b"PAR1":
        raise DownloadError("Invalid Parquet magic (possibly an HTML/error response)")
    try:
        with pq.ParquetFile(path) as parquet:
            return parquet.metadata.num_rows
    except Exception as error:
        raise DownloadError("Unreadable Parquet metadata") from error


def download_file(url, destination, *, timeout=30.0, attempts=3, backoff=1.0,
                  max_bytes=128 * 1024 * 1024, opener=urlopen, sleep=time.sleep):
    """Stream into a unique sibling temp file; publish atomically after validation.

    timeout is per socket operation. Each attempt also checks an elapsed deadline
    of 4 * timeout between reads. Only transient HTTP/network/integrity failures
    retry; permanent HTTP errors fail immediately. TLS verification stays enabled.
    """
    if timeout <= 0 or attempts < 1 or backoff < 0 or max_bytes < 12:
        raise ValueError("Invalid download limits")
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    failures = []
    started = time.perf_counter()
    for attempt in range(1, attempts + 1):
        temporary = None
        try:
            request = Request(url, headers={"User-Agent": "BankingReliability-C01/1.0",
                                           "Accept-Encoding": "identity"})
            attempt_started = time.perf_counter()
            with opener(request, timeout=timeout) as response:
                if response.status != 200:
                    raise HTTPError(url, response.status, "Expected HTTP 200", response.headers, None)
                final_url = response.geturl()
                if not final_url.startswith(BASE_URL):
                    raise DownloadError("Unexpected redirect outside source dataset directory")
                raw_length = response.headers.get("Content-Length")
                length = int(raw_length) if raw_length is not None else None
                if length is not None and (length < 12 or length > max_bytes):
                    raise DownloadError("Invalid or oversized Content-Length")
                if "text/html" in response.headers.get("Content-Type", "").lower():
                    raise DownloadError("HTML response instead of Parquet")
                size = 0
                with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=destination.name + ".",
                                                 suffix=".part", delete=False) as stream:
                    temporary = Path(stream.name)
                    while True:
                        if time.perf_counter() - attempt_started > 4 * timeout:
                            raise TimeoutError("Per-attempt elapsed deadline exceeded")
                        chunk = response.read(1024 * 1024)
                        if not chunk:
                            break
                        size += len(chunk)
                        if size > max_bytes:
                            raise DownloadError("Response exceeded maximum file size")
                        stream.write(chunk)
                if length is not None and size != length:
                    raise DownloadError("Content-Length mismatch (truncated response)")
                validate_parquet(temporary)
                os.replace(temporary, destination)
                return {"url": url, "final_url": final_url, "http_status": 200,
                        "attempts": attempt, "previous_failures": failures,
                        "bytes": size, "download_seconds": time.perf_counter() - started,
                        "retrieved_at_utc": datetime.now(timezone.utc).isoformat()}
        except (HTTPError, URLError, OSError, DownloadError, ValueError) as error:
            failures.append({"attempt": attempt, "error_type": type(error).__name__,
                             "http_status": error.code if isinstance(error, HTTPError) else None,
                             "message": str(error)[:400]})
            if isinstance(error, HTTPError):
                error.close()
            if isinstance(error, HTTPError) and error.code not in RETRY_HTTP:
                raise DownloadError(json.dumps(failures)) from error
            if attempt == attempts:
                raise DownloadError(json.dumps(failures)) from error
            sleep(min(backoff * 2 ** (attempt - 1), 10))
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


def key_audit(values):
    counts = Counter(value for value in values if value is not None)
    duplicated = {key: count for key, count in counts.items() if count > 1}
    return {"null_count": sum(value is None for value in values),
            "distinct_non_null": len(counts), "duplicate_id_groups": len(duplicated),
            "excess_rows": sum(count - 1 for count in duplicated.values()),
            "sample_duplicate_ids": list(duplicated)[:10]}


def foreign_key_audit(values, parents):
    parent_set = {value for value in parents if value is not None}
    orphans = [value for value in values if value is not None and value not in parent_set]
    return {"null_count": sum(value is None for value in values),
            "orphan_rows": len(orphans), "distinct_orphan_keys": len(set(orphans)),
            "sample_orphan_keys": sorted(set(orphans))[:10]}


def suspected_card_pairs(rows, window_seconds=900):
    """Flag adjacent distinct-ID card payments in a matching partition; never drop.

    Includes same-time pairs. Exact source float equality is deliberate: no
    rounding-based merging. Groups include direction, and technical duplicate
    IDs are excluded entirely so they cannot inflate business-suspicion counts.
    """
    ids = Counter(row["transaction_id"] for row in rows)
    groups = {}
    excluded = 0
    for row in rows:
        if ids[row["transaction_id"]] != 1 or row["transaction_id"] is None:
            excluded += 1
            continue
        if (row["transaction_type"] != "card_payment" or row["merchant_id"] is None
                or row["account_id"] is None or row["posted_at"] is None
                or row["amount"] is None or not math.isfinite(row["amount"])):
            continue
        key = (row["account_id"], row["merchant_id"], row["amount"], row["direction"])
        groups.setdefault(key, []).append(row)
    pairs = []
    for group in groups.values():
        group.sort(key=lambda row: (row["posted_at"], row["transaction_id"]))
        for previous, current in zip(group, group[1:]):
            elapsed = (current["posted_at"] - previous["posted_at"]).total_seconds()
            if 0 <= elapsed <= window_seconds:
                pairs.append({"previous_id": previous["transaction_id"],
                              "current_id": current["transaction_id"],
                              "account_id": current["account_id"],
                              "merchant_id": current["merchant_id"],
                              "amount": str(current["amount"]), "direction": current["direction"],
                              "previous_posted_at": previous["posted_at"].isoformat(),
                              "posted_at": current["posted_at"].isoformat(),
                              "elapsed_seconds": elapsed})
    pairs.sort(key=lambda pair: (pair["account_id"], pair["posted_at"], pair["current_id"]))
    return {"window_seconds": window_seconds, "adjacent_pair_count": len(pairs),
            "unique_flagged_transaction_ids": len({pair[key] for pair in pairs for key in ("previous_id", "current_id")}),
            "excluded_technical_duplicate_or_null_id_rows": excluded,
            "action": "review_only_no_rows_removed", "pairs": pairs}


def profile_files(data_dir):
    import pyarrow as pa
    import pyarrow.parquet as pq
    profiles, tables, issues = {}, {}, []
    for name, expected in EXPECTED_ROWS.items():
        path = data_dir / (name + ".parquet")
        metadata_rows = validate_parquet(path)
        started = time.perf_counter()
        table = pq.read_table(path, use_threads=False)
        read_seconds = time.perf_counter() - started
        values = table.to_pydict()
        tables[name] = values
        columns = []
        for field in table.schema:
            column = values[field.name]
            present = [value for value in column if value is not None]
            info = {"name": field.name, "arrow_type": str(field.type),
                    "parquet_nullable": field.nullable,
                    "null_count": len(column) - len(present)}
            if pa.types.is_date(field.type) or pa.types.is_timestamp(field.type):
                info["min"] = min(present).isoformat() if present else None
                info["max"] = max(present).isoformat() if present else None
            if pa.types.is_string(field.type) and len(set(present)) <= 50:
                info["value_counts"] = dict(sorted(Counter(present).items()))
            columns.append(info)
        pk = PRIMARY_KEYS[name]
        if pk not in values:
            issues.append(f"{name}: missing primary key column {pk}")
        pk_result = key_audit(values[pk]) if pk in values else None
        if table.num_rows != expected or metadata_rows != expected:
            issues.append(f"{name}: row count {table.num_rows}, expected {expected}")
        if pk_result and (pk_result["null_count"] or pk_result["duplicate_id_groups"]):
            issues.append(f"{name}: primary key {pk} has null or duplicate values")
        with path.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        profiles[name] = {"file": path.name, "file_bytes": path.stat().st_size,
                          "sha256": digest,
                          "expected_rows": expected, "rows": table.num_rows,
                          "parquet_metadata_rows": metadata_rows,
                          "read_seconds": read_seconds, "arrow_in_memory_bytes": table.nbytes,
                          "primary_key": pk, "primary_key_audit": pk_result, "columns": columns}
    fks = {}
    for child, column, parent, pk in FOREIGN_KEYS:
        if column not in tables[child] or pk not in tables[parent]:
            issues.append(f"Missing FK audit columns: {child}.{column} -> {parent}.{pk}")
            continue
        fks[f"{child}.{column} -> {parent}.{pk}"] = foreign_key_audit(tables[child][column], tables[parent][pk])
        if fks[f"{child}.{column} -> {parent}.{pk}"]["orphan_rows"]:
            issues.append(f"{child}.{column}: orphan foreign-key rows found")
    tx = tables["transactions"]
    accounts = tables["accounts"]
    required_tx = {"transaction_id", "account_id", "merchant_id", "posted_at", "amount", "direction", "transaction_type"}
    required_accounts = {"account_id", "currency", "opened_on", "closed_on"}
    audits = {"foreign_keys": fks}
    if required_tx <= tx.keys() and required_accounts <= accounts.keys():
        rows = [dict(zip(tx, row)) for row in zip(*tx.values())]
        audits["suspected_card_payments"] = suspected_card_pairs(rows)
        account_index = {row[0]: row[1:] for row in zip(accounts["account_id"], accounts["currency"], accounts["opened_on"], accounts["closed_on"])}
        transaction_dates = [value.date() for value in tx["posted_at"] if value is not None]
        dataset_end = max(transaction_dates) if transaction_dates else None
        status = Counter("open_no_close_date" if value is None else "has_close_date"
                         for value in accounts["closed_on"])
        as_of_status = Counter(
            "open_as_of_transaction_max" if closed is None or (dataset_end is not None and closed > dataset_end)
            else "closed_as_of_transaction_max" for closed in accounts["closed_on"]
        )
        audits["account_status"] = {
            "physical_status_column": False,
            "source_rule_counts": dict(status),
            "as_of_date": dataset_end.isoformat() if dataset_end else None,
            "as_of_counts": dict(as_of_status),
            "note": "Derived from closed_on; this is not a stored or independently verified status"
        }
        account_date_order_violations = sum(
            closed is not None and opened is not None and closed < opened
            for opened, closed in zip(accounts["opened_on"], accounts["closed_on"])
        )
        audits["account_date_order_violations"] = account_date_order_violations
        if account_date_order_violations:
            issues.append("accounts: closed_on occurs before opened_on")
        currency_counts, before_open, after_close = Counter(), 0, 0
        for row in rows:
            if row["account_id"] not in account_index:
                continue
            currency, opened, closed = account_index[row["account_id"]]
            currency_counts[str(currency)] += 1
            posted = row["posted_at"].date() if row["posted_at"] is not None else None
            before_open += bool(posted is not None and opened is not None and posted < opened)
            after_close += bool(posted is not None and closed is not None and posted > closed)
        audits["transaction_currency_via_account"] = dict(currency_counts)
        audits["transaction_account_dates"] = {"before_open_date": before_open, "after_close_date": after_close,
                                               "comparison": "calendar date; close date inclusive; timestamps have no timezone assigned"}
        audits["merchant_nulls_by_transaction_type"] = {
            kind: {"rows": sum(value == kind for value in tx["transaction_type"]),
                   "null_merchant_rows": sum(value == kind and merchant is None for value, merchant in zip(tx["transaction_type"], tx["merchant_id"]))}
            for kind in sorted(set(tx["transaction_type"]) - {None})}
        audits["amount"] = {"negative_rows": sum(value is not None and value < 0 for value in tx["amount"]),
                            "zero_rows": sum(value == 0 for value in tx["amount"]),
                            "non_finite_rows": sum(value is not None and not math.isfinite(value) for value in tx["amount"])}
    else:
        issues.append("Schema lacks columns needed for transaction/account audits")
    return profiles, audits, issues


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data/raw/sqlshed")
    parser.add_argument("--report", type=Path, default=ROOT / "docs/checkpoints/evidence/C01-profile.json")
    parser.add_argument("--download", action="store_true", help="Fetch missing files; otherwise use local files only")
    parser.add_argument("--refresh", action="store_true", help="Explicitly replace files after successful validated downloads")
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--attempts", type=int, default=3)
    args = parser.parse_args(argv)
    if args.timeout <= 0 or args.attempts < 1 or (args.refresh and not args.download):
        parser.error("Use positive timeout/attempts; --refresh requires --download")
    report = {"source_page": SOURCE_PAGE, "environment": "local", "python": platform.python_version(),
              "observed_at_utc": datetime.now(timezone.utc).isoformat(),
              "manual_downloads": {name: BASE_URL + name + ".parquet" for name in EXPECTED_ROWS},
              "downloads": {}, "status": "BLOCKED",
              "measurement_protocol": "One full single-thread PyArrow read per file; includes read/decode; excludes conversion, hashing and audits. OS cache uncontrolled; freshly downloaded files may be warm. No optimization comparison."}
    try:
        import pyarrow
        report["pyarrow"] = pyarrow.__version__
        for name in EXPECTED_ROWS:
            path = args.data_dir / (name + ".parquet")
            if args.download and (args.refresh or not path.exists()):
                report["downloads"][name] = download_file(BASE_URL + name + ".parquet", path,
                                                           timeout=args.timeout, attempts=args.attempts)
            else:
                report["downloads"][name] = {"mode": "existing_local_file", "network_request": False}
            if not path.is_file():
                raise DownloadError(f"Missing {path.name}; use --download or the manual links")
        started = time.perf_counter()
        profiles, audits, issues = profile_files(args.data_dir)
        warnings = []
        lifecycle = audits.get("transaction_account_dates", {})
        if lifecycle.get("before_open_date") or lifecycle.get("after_close_date"):
            warnings.append(
                "Transactions occur outside the referenced account open/close dates; retained as a source-quality finding pending source semantics."
            )
        report.update({"tables": profiles, "audits": audits, "validation_errors": issues,
                       "audit_warnings": warnings,
                       "profile_and_audit_seconds": time.perf_counter() - started,
                       "status": "FAIL" if issues else "PASS"})
    except (DownloadError, ImportError, OSError) as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)}
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = {"type": type(error).__name__, "message": str(error)}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    print(f"C01 data audit: {report['status']}")
    print(f"Report: {args.report}")
    for name, profile in report.get("tables", {}).items():
        print(f"{name}: rows={profile['rows']}, bytes={profile['file_bytes']}, read_seconds={profile['read_seconds']:.6f}")
    if report["status"] == "BLOCKED":
        print(report.get("error", {}).get("message", ""))
        print("Manual downloads (no substitute data will be generated):")
        for name, url in report["manual_downloads"].items():
            print(f"{name}: {url}")
    return {"PASS": 0, "FAIL": 1, "BLOCKED": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
