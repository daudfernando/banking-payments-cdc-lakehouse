"""Evidence and provenance checks for the offline control tower."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build_control_tower


class ControlTowerTests(unittest.TestCase):
    def test_dashboard_uses_measured_evidence_and_checkpoint_statuses(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "tower.html"
            result = build_control_tower.build_dashboard(output)
            content = output.read_text(encoding="utf-8")

        self.assertEqual(result["status"], "LOCAL_DASHBOARD_BUILT")
        self.assertEqual(result["checkpoint_rows"], 11)
        self.assertIn("320,000", content)
        self.assertIn("163,900", content)
        self.assertIn("Cloud verification pending", content)
        self.assertIn("C07 quality evidence", content)
        self.assertIn("C09 recovery evidence", content)
        self.assertIn("MANUAL_REQUIRED", content)
        self.assertEqual(content.count('class="plotly-graph-div"'), 4)

    def test_mismatched_cdc_fixtures_are_rejected(self) -> None:
        original = build_control_tower.EVIDENCE
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            for name in ("C01-profile.json", "C07-quality.json", "C09-baseline.json"):
                data = json.loads((original / name).read_text(encoding="utf-8"))
                if name == "C09-baseline.json":
                    data["valid_input_sha256"] = "different-fixture"
                (temporary / name).write_text(json.dumps(data), encoding="utf-8")
            with patch.object(build_control_tower, "EVIDENCE", temporary):
                with self.assertRaisesRegex(ValueError, "different CDC fixtures"):
                    build_control_tower.build_dashboard(temporary / "output.html")

    def test_mismatched_source_profile_is_rejected(self) -> None:
        original = build_control_tower.EVIDENCE
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            for name in ("C01-profile.json", "C07-quality.json", "C09-baseline.json"):
                data = json.loads((original / name).read_text(encoding="utf-8"))
                if name == "C01-profile.json":
                    data["tables"]["transactions"]["sha256"] = "different-source"
                (temporary / name).write_text(json.dumps(data), encoding="utf-8")
            with patch.object(build_control_tower, "EVIDENCE", temporary):
                with self.assertRaisesRegex(ValueError, "different transactions source files"):
                    build_control_tower.build_dashboard(temporary / "output.html")


if __name__ == "__main__":
    unittest.main()
