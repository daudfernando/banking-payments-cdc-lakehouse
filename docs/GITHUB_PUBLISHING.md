# GitHub publishing guide

This portfolio is tracked in Git. The first public upload of C00-C10 was explicitly authorized on 2026-12-05. [Hosted workflow run 47470660643](https://github.com/daudfernando/banking-payments-cdc-lakehouse/actions/runs/47470660643) passed after a pip cache path correction. Databricks execution must be recorded separately from local and hosted CI checks.

Repository: [daudfernando/banking-payments-cdc-lakehouse](https://github.com/daudfernando/banking-payments-cdc-lakehouse). The first release includes the complete local implementation, checkpoint reports, source code, tests, public-source profiling evidence, and the architecture assets.

## Preflight

From the repository root, run the local checks after installing `requirements-ci.txt` and downloading the public SQL Shed files:

```powershell
python -B -m unittest discover -s tests -v
python -B -m unittest discover -s scripts -p test_check_environment.py -v
python scripts/validate_foundation.py
python -B scripts/audit_reliability.py
python -B scripts/benchmark_recovery.py
python -B scripts/build_control_tower.py
```

Inspect [the architecture SVG](images/architecture.svg), the [2400 × 1350 LinkedIn PNG](images/banking-cdc-linkedin.png), and the locally generated `artifacts/control_tower.html`. The HTML and downloaded Parquet files are intentionally excluded from Git. The PNG is tracked so GitHub can show it directly in the README. The tracked C01/C07/C09 evidence JSON files support the README claims.

## Review before staging

The `.gitignore` excludes `data/`, `artifacts/`, `.venv/`, local logs, credential files, and editor caches. Check for any new secrets or personal exports before staging. The generated CDC fixture uses public-source IDs and synthetic changes; do not replace it with real customer events.

```powershell
git add .
git status --short
git diff --cached --stat
git diff --cached --name-only
```

Verify that no path under `data/`, `artifacts/`, `.venv/`, or a credential file is staged. If a sensitive file appears, remove it from the staging area and update `.gitignore` before committing. Review the full staged diff with `git diff --cached`.

## Create the repository

After the staged review, commit and publish to the authorized repository. Confirm the remote URL and hosted workflow result before describing the public build as verified.

```powershell
git remote -v
git log -1 --oneline
gh run list --limit 5
```

The workflow in `.github/workflows/ci.yml` has a successful hosted run. Its steps download public inputs, regenerate the deterministic fixture, run tests and local audits, and build the offline dashboard. It does not execute Databricks Spark/Delta or create paid resources.

## Portfolio wording

Use the README's measured figures and the [checkpoint ledger](checkpoints/README.md). Describe C01-C03 as technically passing. Describe C04-C10 as implemented with stated local evidence and outstanding cloud checks. Do not present the submitted C04 notebook as a completed full-fixture run or the local timing benchmark as a Databricks performance result.
