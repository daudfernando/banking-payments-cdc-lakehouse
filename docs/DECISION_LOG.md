# Decision log

| ID | Date | Decision | Reason and impact | State |
| --- | --- | --- | --- | --- |
| D001 | 2026-11-23 | Limit current implementation to C00 foundation | User requested checkpoint management only; no pipeline components are authorized | Accepted from user instruction |
| D002 | 2026-11-23 | Use two-digit checkpoint reports C00-C10 | Consistent sortable filenames; C0 and C00 refer to the same checkpoint | Foundation convention |
| D003 | 2026-11-23 | Separate technical PASS from user approval | Passing tests does not authorize later work | Accepted from user instruction |
| D004 | 2026-11-23 | Treat cloud features and source access as unverified | Verify at point of use; label local fallback transparently | Accepted constraint |
| D005 | 2026-11-23 | Use a standard-library Python documentation validator | Foundation checks require no package install, account, or network | C00 implementation decision |
| D006 | 2026-11-23 | Leave Git initialization and remote configuration outside C00 | Empty workspace has no existing Git history; no push, merge, or deployment is needed | C00 scope decision |
| D007 | 2026-11-23 | Expand C00 to the requested local/environment access audit | User explicitly requested C0 only, with local audit, manual cloud checks, and no ETL/connectors/tables; preserve the old foundation report | Authorized by current user request |
| D008 | 2026-11-23 | Keep expanded C00 MANUAL_REQUIRED | No CLI/SDK or standard local authentication hints found; required cloud tests have not run | Actual audit outcome |
| D009 | 2026-11-23 | Inspect authentication presence without opening credential stores | No token/config contents in output; cloud tests skipped rather than initiating login | Audit implementation decision |
| D010 | 2026-11-23 | Test venv creation in a temporary directory | Verify interpreter isolation and pip without choosing permanent project dependencies | Tested locally; temporary environment removed |
| D011 | 2026-11-24 | Proceed to C01 while preserving C00 MANUAL_REQUIRED | User explicitly approved progression; approval is separate from technical status | Authorized by user |
| D012 | 2026-11-24 | Treat SQL Shed Parquet downloads as immutable raw local inputs | Preserve source bytes and SHA-256; loader only replaces a file after HTTP and Parquet validation | Implemented in C01 |
| D013 | 2026-11-24 | Keep suspected card double postings as review flags | Same account, merchant, exact amount, direction, and <=15-minute adjacency is suspicion, not identity; remove no rows | Implemented in C01 |
| D014 | 2026-11-24 | Report account-lifecycle inconsistencies as source warnings | 158,889 transactions predate account opening and 5,011 postdate closing; source semantics are unresolved | Observed in C01 |
| D015 | 2026-11-24 | Bootstrap five separate Bronze Delta tables | Preserve the complete source snapshots and add ingestion metadata without business deduplication | Implemented and verified in C02 |
| D016 | 2026-11-24 | Treat a complete same-batch bootstrap rerun as `SKIP` | Prevent duplicate append while refusing partial, mixed, or conflicting target state | Implemented and verified in C02 |
| D017 | 2026-11-24 | Use content-addressed JSONL names and exclusive file creation | A seed plus SHA-256-derived filename makes fixture identity auditable; identical reruns are idempotent and conflicting bytes are never overwritten | Implemented and verified in C03 |
| D018 | 2026-11-24 | Give duplicate and late deliveries unique event IDs with explicit sequence exceptions | Technical delivery duplicates remain distinguishable from business-payment identity; expected state declares which delivery is ignored without implementing CDC processing | Implemented and verified in C03 |
| D019 | 2026-11-28 | Implement C04 as insert-only event history, sequence-guarded current state, quarantine, and customer SCD2 | The user explicitly authorized CDC processing; C03 event identities and order define replay behavior | Local contract tests passed; cloud integration remains manual |
| D020 | 2026-11-28 | Proceed through C04-C10 in sequence under the user's broad project-completion authorization | User wrote `oke langsung beresin aja semua deh biar sekaligus beres projectnya`; individual technical statuses and evidence gates remain separate | Authorized implementation; no paid resources or external publication |
| D021 | 2026-11-29 | Publish an offline local-evidence dashboard with explicit provenance | C07 and C09 JSON hashes agree; static Plotly HTML can be inspected without a live service | Implemented in C10; cloud monitoring remains unverified |
| D022 | 2026-11-29 | Honor CLI-only Databricks preference and retain manual cloud status | User wrote `lwat cli aja ga usah pake web nya langsung`; no CLI executable, SDK, safe authentication variables, or profile file is present | Cloud execution unavailable; no success inferred from a submitted notebook |
| D023 | 2026-12-05 | Publish the complete C00-C10 portfolio after local file and secret review | User requested a GitHub upload and clarified the complete checkpoint scope; evidence boundaries remain visible in README and diagram | Authorized first publication; external CI outcome must be observed separately |

## Open questions for future approved scope

| ID | Question | Resolve by | Current handling |
| --- | --- | --- | --- |
| Q001 | What exactly is SQL Shed, and which endpoint, dataset, license, and access method are intended? | C01 | Resolved to the user-supplied Banking Transactions page and its five complete CC0 Parquet links |
| Q002 | Which Databricks Free Edition capabilities and quotas are available in the user's account? | Expanded C00 manual smoke checks; revisit in C02 | Official constraints documented; actual account access still unverified |
| Q003 | Which source keys, ordering fields, deletes, and cancellation semantics apply? | C01 | No canonical model implemented |
| Q004 | Which job advertisements should anchor employer-specific evidence? | Before role-specific portfolio claims | Map only supplied skill priorities |
| Q005 | What demo data scale, machine capacity, and run window are appropriate? | Before baseline execution | No invented scale or benchmark |

New decisions must include their date, rationale, scope impact, and state. User approval records belong in the checkpoint index and corresponding report; this log must not manufacture approval.
