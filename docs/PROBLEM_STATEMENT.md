# Problem statement

Banking transactions, account/customer changes, and external reference data arrive through different systems. Repeated deliveries, late events, corrections, and cancellations can produce inconsistent balances and reports when ingestion is treated as simple append-only loading.

## Risks and planned controls

| Business risk | Example | Planned control | Evidence required later |
| --- | --- | --- | --- |
| Technical double counting | The same source event is replayed after retry | Stable event identity and idempotent processing | Replay tests and canonical-key assertions |
| Legitimate payments removed | Two valid payments share amount, merchant, and time | Keep business payments; flag suspected duplicates separately | Fixture retaining both payments with a review flag |
| Lost customer history | An address correction overwrites previous values | Explicit SCD Type 2 rules and temporal checks | Expected-versus-actual history fixtures |
| Incorrect corrected/cancelled state | An old event arrives after a correction | Source ordering, deterministic tie-breakers, tombstone/cancellation rules | Out-of-order and cancellation tests |
| Reporting inconsistency | Source totals do not match published totals | Reconciliation at agreed grain and cutoff | Documented residual variance and exception ledger |
| Hidden invalid data | Required identifiers or amounts are malformed | Contract checks, quarantine, and reason codes | Invalid-fixture detection and quarantine counts |
| Stale or stalled reporting | A run succeeds without processing recent records | Freshness and processing-latency monitoring | Run metrics tied to actual data arrival |
| Failed recovery | A retry loses records or applies changes twice | Durable progress and controlled replay | Failure-injection and recovery comparison |

## Boundaries

Technical duplicate events represent repeated delivery of the same source event identity. Suspected duplicate business payments are distinct business records that may warrant investigation. Similar values alone do not establish technical identity.

Customer history, transaction state, monetary reconciliation, and reference enrichment have different grains. Their exact keys and temporal semantics remain to be specified in C01. Amount comparisons must preserve currency and use decimal arithmetic; cross-currency amounts must not be summed without an explicit conversion policy.

All controls above are planned. C00 provides documentation and checkpoint governance only.
