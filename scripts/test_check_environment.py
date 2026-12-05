"""Exercise audit redaction and degraded-tool behavior without cloud access."""

import json
import os
import unittest
from unittest.mock import patch

import check_environment


class EnvironmentAuditTests(unittest.TestCase):
    def test_auth_values_are_not_emitted_and_presence_does_not_prove_access(self):
        marker = "C00_TEST_SECRET_MUST_NEVER_APPEAR"
        with patch.dict(os.environ, {
            "DATABRICKS_TOKEN": marker,
            "DATABRICKS_CLIENT_SECRET": marker,
            "DATABRICKS_HOST": "https://c00-test.invalid",
        }):
            report = check_environment.audit()
        serialized = json.dumps(report)
        self.assertNotIn(marker, serialized)
        self.assertNotIn("https://c00-test.invalid", serialized)
        auth = next(row for row in report["checks"] if row["capability"] == "Local Databricks authentication hints")
        self.assertTrue(auth["observation"]["environment_presence"]["DATABRICKS_TOKEN"])
        self.assertEqual(auth["status"], "NOT_TESTED")
        self.assertEqual(report["checkpoint_status"], "MANUAL_REQUIRED")

    def test_missing_executables_produce_matrix_instead_of_crashing(self):
        with patch.object(check_environment.shutil, "which", return_value=None):
            report = check_environment.audit()
        statuses = {row["capability"]: row["status"] for row in report["checks"]}
        self.assertEqual(statuses["Git executable"], "BLOCKED")
        self.assertEqual(statuses["Databricks CLI installation"], "BLOCKED")
        self.assertTrue(report["audit_completed"])
        self.assertEqual(report["checkpoint_status"], "MANUAL_REQUIRED")

    def test_default_audit_does_not_create_a_virtual_environment(self):
        with patch.object(check_environment, "probe_venv", side_effect=AssertionError("Unexpected mutation")):
            report = check_environment.audit()
        self.assertFalse(report["network_requests_made"])
        self.assertEqual(next(row["status"] for row in report["checks"]
                              if row["capability"] == "Temporary venv execution"), "NOT_TESTED")


if __name__ == "__main__":
    unittest.main()
