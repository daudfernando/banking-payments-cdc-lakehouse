# Recruiter skill mapping

This maps repository evidence to general Data Engineer skills. No current advertisement or employer requirement has been verified. It is portfolio evidence, not a claim of professional banking experience.

| Skill area | Implemented evidence | Limit of the claim |
| --- | --- | --- |
| Python and public-source ingestion | [SQL Shed downloader and profile](checkpoints/C01.md), [deterministic CDC generator](checkpoints/C03.md) | Public synthetic data; no production connector |
| SQL and PySpark | [Bronze Delta bootstrap](checkpoints/C02.md), [Silver enrichment](checkpoints/C05.md), [Gold model](checkpoints/C06.md) | Bronze cloud run observed; Silver/Gold cloud runs pending |
| Databricks and Delta Lake | [C02 cloud result](checkpoints/C02.md), [C04 small SQL Delta smoke result](checkpoints/C04.md) | Full C04 Spark fixture and later cloud integration pending |
| Incremental processing | [C04 MERGE helper and replay tests](checkpoints/C04.md), [C09 benchmark](checkpoints/C09.md) | Local reference replay and small SQL smoke; no full cloud benchmark |
| Dimensional modeling | [Gold fact and dimension contracts](checkpoints/C06.md), [customer SCD Type 2](checkpoints/C04.md) | Local contracts pass; cloud Gold output pending |
| Data quality and reconciliation | [C07 local audit](checkpoints/C07.md) with [raw JSON evidence](checkpoints/evidence/C07-quality.json) | Local source-vs-projection comparison; cloud Gold reconciliation pending |
| Governance | [C00 access matrix](checkpoints/C00.md), [C02 Unity Catalog Bronze](checkpoints/C02.md) | No broad access-policy test or production governance claim |
| Reliability and troubleshooting | [C09 recovery experiment](checkpoints/C09.md) with five raw timings | In-memory reference model; Delta transaction recovery pending |
| Observability and communication | [Offline Control Tower](checkpoints/C10.md) and checkpoint evidence reports | Static local dashboard; no live alerts or SLA claim |
| Git and CI/CD | [GitHub Actions workflow definition](../.github/workflows/ci.yml), [C08 runbook](checkpoints/C08.md) | Repository has no Git history or hosted workflow execution |

Use exact run IDs and outputs before claiming a cloud end-to-end pipeline. Do not claim AWS, Azure DevOps, Microsoft Fabric, production deployment, or quantified business impact from this project.
