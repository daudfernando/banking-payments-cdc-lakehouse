"""Audit C00 locally without reading credentials or contacting cloud services.

Exit 0 means the audit completed, not that C00 passed. Cloud evidence is manual.
Use --probe-venv to create, execute, and remove an isolated temporary environment.
"""

import argparse
from datetime import datetime, timezone
from importlib import metadata, util
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "AGENTS.md", "README.md", ".gitignore", "docs/PROJECT_CHARTER.md",
    "docs/PROBLEM_STATEMENT.md", "docs/RECRUITER_SKILL_MAPPING.md",
    "docs/METRICS_PLAN.md", "docs/DECISION_LOG.md",
    "docs/checkpoints/README.md", "docs/checkpoints/_TEMPLATE.md",
    "docs/checkpoints/C00.md", "scripts/validate_foundation.py",
)
AUTH_KEYS = (
    "DATABRICKS_HOST", "DATABRICKS_TOKEN", "DATABRICKS_CLIENT_ID",
    "DATABRICKS_CLIENT_SECRET", "DATABRICKS_AUTH_TYPE",
    "DATABRICKS_CONFIG_PROFILE", "DATABRICKS_CONFIG_FILE",
)


def run_local(arguments, timeout=20):
    """Capture local tool output; never print arbitrary stderr or exception text."""
    try:
        result = subprocess.run(
            arguments, cwd=ROOT, capture_output=True, text=True,
            timeout=timeout, check=False,
        )
        return result.returncode, result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return -1, ""


def package_version(name):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def file_presence(path):
    try:
        return path.is_file()
    except OSError:
        return None


def probe_venv():
    """Use a unique temporary path; never alter a user's existing environment."""
    temp_root = Path(tempfile.gettempdir()).resolve()
    with tempfile.TemporaryDirectory(prefix="banking-c00-", dir=temp_root) as directory:
        target = Path(directory).resolve()
        # Verify the absolute cleanup target is within the intended temp directory.
        if target.parent != temp_root or not target.name.startswith("banking-c00-"):
            raise RuntimeError("Unexpected temporary environment location")
        create_code, _ = run_local([sys.executable, "-m", "venv", str(target)], timeout=45)
        executable = target / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        isolated_code, isolated = run_local([
            str(executable), "-c", "import sys; print(sys.prefix != sys.base_prefix)",
        ]) if create_code == 0 else (-1, "")
        pip_code, _ = run_local([str(executable), "-m", "pip", "--version"]) if create_code == 0 else (-1, "")
        result = {
            "create_exit_code": create_code,
            "interpreter_exit_code": isolated_code,
            "isolated": isolated == "True",
            "pip_exit_code": pip_code,
        }
    result["temporary_directory_removed"] = not target.exists()
    result["passed"] = all((create_code == 0, isolated_code == 0,
                            isolated == "True", pip_code == 0,
                            result["temporary_directory_removed"]))
    return result


def audit(probe=False):
    checks = []

    def add(capability, status, observation):
        checks.append({"capability": capability, "status": status, "observation": observation})

    add("Python interpreter", "AVAILABLE" if sys.version_info >= (3, 10) else "BLOCKED",
        {"version": platform.python_version(), "executable": sys.executable,
         "scope": "C00 standard-library tools only; Spark/SDK compatibility not established"})
    pip_code, _ = run_local([sys.executable, "-m", "pip", "--version"])
    add("pip", "AVAILABLE" if pip_code == 0 else "BLOCKED",
        {"version": package_version("pip"), "exit_code": pip_code})
    add("venv module", "AVAILABLE" if util.find_spec("venv") else "BLOCKED",
        "Module discovery only; temporary creation tested separately when requested")
    project_envs = [name for name in (".venv", "venv") if (ROOT / name / "pyvenv.cfg").is_file()]
    add("Project virtual environment", "AVAILABLE" if project_envs else "LIMITED",
        {"detected_directories": project_envs, "current_interpreter_is_venv": sys.prefix != sys.base_prefix,
         "note": "No persistent environment is created by this audit"})
    venv_result = probe_venv() if probe else None
    add("Temporary venv execution", ("AVAILABLE" if venv_result["passed"] else "BLOCKED")
        if venv_result else "NOT_TESTED", venv_result or "Rerun with --probe-venv")

    git = shutil.which("git")
    git_code, git_output = run_local([git, "--version"]) if git else (-1, "")
    version_match = re.search(r"git version ([\w.]+)", git_output)
    add("Git executable", "AVAILABLE" if git_code == 0 else "BLOCKED",
        {"version": version_match.group(1) if version_match else None, "exit_code": git_code})
    repo_code, repo_top = run_local([git, "rev-parse", "--show-toplevel"]) if git else (-1, "")
    exact_repo = repo_code == 0 and Path(repo_top).resolve() == ROOT
    add("Project Git repository", "AVAILABLE" if exact_repo else "LIMITED",
        {"rev_parse_exit_code": repo_code, "root_matches_project": exact_repo,
         "git_marker_present": (ROOT / ".git").exists(),
         "note": "No init, remote access, commit, push, or merge performed"})
    missing = [name for name in REQUIRED if not (ROOT / name).is_file()]
    add("Repository foundation", "AVAILABLE" if not missing else "BLOCKED",
        {"required_file_count": len(REQUIRED), "missing": missing,
         "top_level_entries": sorted(path.name for path in ROOT.iterdir())})

    cli = shutil.which("databricks")
    cli_code, cli_output = run_local([cli, "--version"]) if cli else (-1, "")
    cli_match = re.search(r"\d+\.\d+(?:\.\d+)?", cli_output)
    add("Databricks CLI installation", "AVAILABLE" if cli_code == 0 else "BLOCKED",
        {"found_on_path": bool(cli), "version": cli_match.group(0) if cli_match else None,
         "version_exit_code": cli_code if cli else None})
    sdk_version = package_version("databricks-sdk")
    add("Databricks SDK installation", "AVAILABLE" if sdk_version else "BLOCKED",
        {"version": sdk_version, "scope": "Current Python environment only"})

    # Presence flags only. Never open credential files, caches, browser stores, or .env files.
    auth_presence = {key: bool(os.environ.get(key)) for key in AUTH_KEYS}
    config_path = Path(os.environ.get("DATABRICKS_CONFIG_FILE") or str(Path.home() / ".databrickscfg"))
    config_present = file_presence(config_path)
    cache_present = file_presence(Path.home() / ".databricks" / "token-cache.json")
    hints = any(auth_presence.values()) or config_present or cache_present
    add("Local Databricks authentication hints", "NOT_TESTED" if hints else "BLOCKED",
        {"environment_presence": auth_presence, "config_file_present": config_present,
         "standard_oauth_cache_present": cache_present,
         "note": "Presence is not authentication validity; other credential stores and browser login not inspected"})
    for capability in (
        "Databricks CLI authenticated request", "Databricks SDK authenticated request",
        "Free Edition workspace login", "Notebook Spark range count",
        "Current catalog and schema SQL", "Unity Catalog schema and managed volume",
        "SQL Editor query execution", "Lakeflow Jobs execution",
    ):
        add(capability, "NOT_TESTED", "Manual evidence required; no cloud request made")

    return {
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": "local", "platform": platform.system(), "workspace": str(ROOT),
        "audit_completed": True, "checkpoint_status": "MANUAL_REQUIRED",
        "exit_code_meaning": "0 = audit completed, not checkpoint PASS; 1 = audit failed to complete",
        "network_requests_made": False,
        "checks": checks,
        "status_counts": {status: sum(row["status"] == status for row in checks)
                          for status in ("AVAILABLE", "LIMITED", "BLOCKED", "NOT_TESTED")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe-venv", action="store_true", help="Test an isolated temporary venv with pip, then remove it")
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.probe_venv), indent=2))
        return 0
    except Exception as error:
        # Deliberately omit exception messages and subprocess stderr from evidence.
        print(json.dumps({"audit_completed": False, "checkpoint_status": "BLOCKED",
                          "error_type": type(error).__name__}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
