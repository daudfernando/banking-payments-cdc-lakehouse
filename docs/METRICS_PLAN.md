# Metrics plan

## Measurement status

Targets remain targets. C07 and C09 now contain measured **local** reference-model evidence; the C02 Bronze run and small C04 SQL smoke run have separate Databricks evidence. Full-fixture C04 Spark execution, C05-C09 Databricks runs, p95 event-to-Gold latency, and cloud optimization remain unmeasured. Every result must identify its environment.

## KPI definitions

| KPI | Proposed measurement | Target | Actual result |
| --- | --- | --- | --- |
| Canonical technical duplicates | Count canonical business keys with more than one current state after replay; separately count repeated source event identities | 0 duplicate canonical states | Local C07: 60 current keys, 10 duplicate deliveries ignored, rerun added 0 history rows; full Spark fixture pending |
| Unexplained reconciliation variance | Per source, currency, business date, and cutoff: source expected net amount minus published net amount minus signed explained adjustments | 0 unexplained residual; also reconcile counts | Local C07 source-vs-projection: 0 residual cents separately for EUR, GBP, USD; Gold-to-source cloud boundary pending |
| Customer history correctness | Compare all expected intervals and attributes with actual SCD Type 2 history; assert no overlapping intervals and expected current rows | Every defined change scenario passes | Local C04 tests and small Databricks SQL smoke pass; full Spark fixture pending |
| Processing latency | Gold visibility time minus durable ingestion/landing time, in UTC, for each accepted event in a declared demo window | p95 <= 15 minutes | Not measured |
| Recovery correctness | Compare recovered canonical state, history, reconciliation, and accepted event coverage to an uninterrupted reference run | No data loss or duplicate effects | Local C09 interruption/replay matched exactly; Delta table-version recovery pending |
| Full-refresh versus incremental runtime | Measure both methods to reach the same final logical state from a declared baseline plus identical delta | Report actual comparison; no invented improvement threshold | Latest local C09 five-run medians: full 2.5067 ms, baseline plus delta 2.8183 ms; excludes Spark/Delta/network |
| Invalid-record detection | Known invalid fixtures detected / total known invalid fixtures, with reason and quarantine lineage | All invalid test records detected and recorded | Local C07: 6/6 invalid fixtures quarantined; full Spark fixture pending |

## Definitions to finalize before implementation

- Define source event identity separately from the business transaction key. Count valid similar-looking payments independently; suspicion flags must not silently remove them.
- Freeze the source cutoff, timezone/business-date policy, currency precision, cancellation treatment, and signed adjustment categories before reconciliation. Explained adjustments require traceable event IDs and reasons, not arbitrary balancing entries.
- Define SCD intervals as half-open `[valid_from, valid_to)` and document source ordering and late correction rules. Define expectations for inserts, tracked updates, unchanged repeats, deletes, same-time changes, and late events before testing.
- Record event time, ingestion time, processing time, and visibility time separately. Processing latency excludes source delay; report source delay/freshness separately. Document clock consistency and rejected/late-event handling.
- For latency p95, use nearest rank: sort N measured latencies and select rank `ceil(0.95 * N)` (one-based). Report N and the observation window. No percentile can be reported for an empty sample.

## Baseline and optimization protocol

1. Before optimization, freeze a seeded synthetic workload, schema/version, expected logical output, input hashes, scale, change mix, and late/duplicate/invalid proportions.
2. Record environment, runtime/dependency versions, execution mode, code version (commit when available), cache policy, input/output counts, and UTC start/end times.
3. Measure a full rebuild of baseline plus delta. Measure an incremental update of the same baseline with the same delta. Require equivalent final state; disclose that physical work differs by design.
4. Report baseline-load/setup time separately from incremental-update time. Include end-to-end costs/times where available and never hide prerequisites.
5. Use the same execution resources and documented cold/warm cache policy. Plan at least three comparable measured runs per method; disclose any quota-limited sample and raw durations.
6. Only after baseline evidence exists, apply an explicitly scoped optimization and rerun the same workload/protocol. Report medians, raw values, failures, and limitations. Calculate improvement only from measured comparable results.
7. Inject a controlled failure at a declared processing boundary and compare replay/recovery with an uninterrupted expected run, including quarantined records.

## Future evidence schema

Each measurement should include `run_id`, `checkpoint`, `environment`, `code_version`, `dataset_id`, `seed`, `input_hash`, `source_cutoff_utc`, `started_at_utc`, `finished_at_utc`, input/accepted/quarantined/output counts, metric name, metric value, unit, expected value, and evidence path. Record unavailable fields explicitly; do not fabricate values.

The local raw evidence is in [C07-quality.json](checkpoints/evidence/C07-quality.json) and [C09-baseline.json](checkpoints/evidence/C09-baseline.json). The local dashboard is a snapshot, not a live metric service. Foundation validation is not evidence that cloud KPI targets pass.
