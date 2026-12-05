# Checkpoint index and approval ledger

## Operating rules

C04 through C10 implementation is authorized by the user's 2026-11-28 request to finish the project in one sequence. Each checkpoint still requires scoped work and actual evidence before technical PASS. Cloud checks can remain MANUAL_REQUIRED when access is unavailable.

Technical status and user approval are separate. Do not create PASS reports for future checkpoints. Use `_TEMPLATE.md` when an authorized checkpoint begins.

## Proposed roadmap

| Checkpoint | Proposed scope | Planned acceptance evidence | Execution / approval |
| --- | --- | --- | --- |
| C00 | Checkpoint foundation and local/environment access audit | Local checks, safe auth inventory, manual cloud smoke evidence, access matrix | MANUAL_REQUIRED / cloud evidence pending |
| C01 | SQL Shed downloader, actual source profiling, quality audit, and initial contracts | Five complete files, exact row counts, schema and quality evidence | PASS / approved for progression |
| C02 | SQL Shed Bronze Delta bootstrap | Five tables, exact reconciliation, metadata, null preservation, controlled rerun | PASS / approved for progression |
| C03 | Seeded synthetic transaction change fixtures | Contract tests, reproducibility, sequence rules, immutable output | PASS / user approved C04 progression |
| C04 | Transaction CDC and customer SCD Type 2 | Event history, current state, quarantine, SCD2, replay tests | MANUAL_REQUIRED / cloud integration pending |
| C05 | SQL Shed source-grain Silver enrichment beside C04 CDC state | Complete row preservation, join and currency lineage, lifecycle warning, replay checks | MANUAL_REQUIRED / cloud run pending |
| C06 | Gold dimensional data products | Fact grain, dimension joins, aggregate correctness | MANUAL_REQUIRED / cloud run pending |
| C07 | Data quality, quarantine, reconciliation, observability | Invalid-fixture detection, residual checks, metric lineage | MANUAL_REQUIRED / local audit passed, cloud lineage pending |
| C08 | Orchestration, governance, and CI/CD | Executed job/access/CI checks within available capabilities | MANUAL_REQUIRED / hosted GitHub Actions passed; Lakeflow and access checks pending |
| C09 | Baseline, recovery, and measured optimization | Comparable runtime evidence and controlled recovery tests | MANUAL_REQUIRED / local five-run baseline and replay passed, Delta recovery pending |
| C10 | Reliability Control Tower and portfolio evidence | Dashboard traceability, measured KPI report, honest skill mapping | MANUAL_REQUIRED / local dashboard and evidence tests passed, live cloud monitoring pending |

## Status meanings

- **PASS**: required checks executed and acceptance criteria met within the stated scope.
- **FAIL**: an executed required check failed and remains unresolved.
- **BLOCKED**: a prerequisite prevents required work or testing.
- **MANUAL_REQUIRED**: a required user/account/manual verification step remains outstanding.

A technical PASS can coexist with pending review approval. Pending approval alone does not imply a technical failure.

## Approval ledger

| Checkpoint | Implementation authorization | Review approval | Authorization to continue |
| --- | --- | --- | --- |
| C00 | User request on 2026-11-23: create base project here; supplied instructions restrict it to checkpoint foundation | Pending | None; C01 requires explicit authorization |
| C00 scope expansion | User request on 2026-11-23: "Jalankan CHECKPOINT C0 saja" and audit local environment plus Databricks access; no ETL, connector, or data table | Pending; this is scope authorization, not a claim of prior approval | None; stop after C00 report |
| C01 | User request on 2026-11-24: “Jalankan CHECKPOINT C1 saja” followed by “oke lanjut ke c1” | C00 approved for progression; its technical status remains MANUAL_REQUIRED | None; C02 requires explicit authorization |

| C02 | User request on 2026-11-24: `Jalankan CHECKPOINT C2 saja`, followed by `c1 disetujui` and a direct Databricks execution request | Pending | None; a later checkpoint requires explicit authorization |

| C02 progression | User statement on 2026-11-24: `oke lanjut lagi ke silver goldnya itu disetujui` | Approved for progression; no Silver or Gold work was started because the next explicit scope is C03 | C03 separately authorized below |
| C03 | User request on 2026-11-24: `Jalankan CHECKPOINT C3 saja` and `oke ini adalah lanjutan c3`; continued on 2026-11-27 after a usage-limit interruption | Pending | None; CDC processing and later checkpoints require explicit authorization |
| C04 | User request: `Jalankan CHECKPOINT C4 saja`, followed by `diterima dan lanjut ke c04`, `lanjutin kena limit lagi tadi`, and `itu udah aku buka databrick nya ko` by 2026-11-28 | C03 approved for progression by explicit C04 request | None; C05 requires separate authorization |
| C04-C10 progression | User request on 2026-11-28: `oke langsung beresin aja semua deh biar sekaligus beres projectnya` | Broad implementation authorization; technical status remains independent | C05-C10 scope may proceed in sequence; paid resources and external publication remain outside scope |
| Final continuation | User request on 2026-11-29: `oke lanjutin sampe final dan beres`, followed by `lwat cli aja ga usah pake web nya langsung` | C04-C10 implementation and final reporting confirmed; cloud execution limited to safely available CLI authentication | No later checkpoint; cloud-dependent evidence remains manual |
| First GitHub publication | User request on 2026-12-05 to refine the architecture arrows and upload the project to GitHub; user clarified `Seluruh proyek C00–C10` | Explicit authorization for the complete portfolio's first GitHub upload | Publication only; no Databricks deployment or technical PASS inferred |

Record approval only when received, with date and actual user wording. If scope changes, record the agreed change before implementing it.
