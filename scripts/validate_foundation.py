"""Validate C00 documentation structure offline; this does not test a pipeline."""

from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "AGENTS.md", "README.md", ".gitignore",
    "docs/PROJECT_CHARTER.md", "docs/PROBLEM_STATEMENT.md",
    "docs/RECRUITER_SKILL_MAPPING.md", "docs/METRICS_PLAN.md",
    "docs/DECISION_LOG.md", "docs/checkpoints/README.md",
    "docs/checkpoints/_TEMPLATE.md", "docs/checkpoints/C00.md",
    "scripts/validate_foundation.py",
)
SECTIONS = (
    "Objective", "Planned scope and acceptance criteria",
    "Files created or modified", "Implementation summary", "Tests executed",
    "Actual results", "Issues and root causes", "Manual verification steps",
    "Evidence", "Status", "Approval and next checkpoint",
)


def main() -> int:
    documents = {
        name: (ROOT / name).read_text(encoding="utf-8")
        if (ROOT / name).is_file() else ""
        for name in REQUIRED
    }
    report = documents["docs/checkpoints/C00.md"]
    agreement = documents["AGENTS.md"]
    roadmap = documents["docs/checkpoints/README.md"]
    metrics = documents["docs/METRICS_PLAN.md"]
    missing_links = []
    for name, content in documents.items():
        if not name.endswith(".md"):
            continue
        for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", content):
            if "://" in target or target.startswith("#"):
                continue
            local = target.split("#", 1)[0]
            if not (ROOT / name).parent.joinpath(local).exists():
                missing_links.append(f"{name}: {target}")

    checks = [
        ("Required foundation files are nonempty", all(text.strip() for text in documents.values())),
        ("Checkpoint template has all required sections", all(
            f"## {section}\n" in documents["docs/checkpoints/_TEMPLATE.md"] for section in SECTIONS)),
        ("C00 report has all required sections", all(f"## {section}\n" in report for section in SECTIONS)),
        ("C00 technical status uses an allowed value", bool(re.search(
            r"^Status: (PASS|FAIL|BLOCKED|MANUAL_REQUIRED)$", report, re.MULTILINE))),
        ("Roadmap identifies C00 through C10", all(f"| C{number:02d} |" in roadmap for number in range(11))),
        ("Approval and cost boundaries are explicit", all(marker in agreement for marker in (
            "then STOP", "explicit user authorization", "Do not push, merge", "Do not create paid resources"))),
        ("Metrics distinguish targets, local evidence, and cloud gaps", all(marker in metrics for marker in (
            "Targets remain targets", "local", "cloud", "Before optimization", "nearest rank"))),
        ("Recruiter mapping limits unverified claims", all(marker in documents[
            "docs/RECRUITER_SKILL_MAPPING.md"] for marker in (
                "No current advertisement or employer requirement has been verified",
                "cloud runs pending", "not a claim of professional banking experience"))),
        ("Local Markdown file links resolve", not missing_links),
        ("C00 report scope excludes pipeline implementation", all(marker in report for marker in (
            "No ETL, source connector, data table, or cloud deployment is included.",
            "No earlier pipeline behavior exists or is changed."))),
    ]
    for label, passed in checks:
        print(f"{'PASS' if passed else 'FAIL'}: {label}")
    for missing in missing_links:
        print(f"Missing link: {missing}")
    count = sum(passed for _, passed in checks)
    print(f"Foundation validation: {count}/{len(checks)} checks passed.")
    return 0 if count == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
