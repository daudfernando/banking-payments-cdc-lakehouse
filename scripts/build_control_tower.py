"""Build an offline Reliability Control Tower from measured local evidence."""

from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path
from string import Template

import plotly.graph_objects as go


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs/checkpoints/evidence"


def _chart(figure: go.Figure, *, embed_js: bool) -> str:
    figure.update_layout(
        template="plotly_white", height=340,
        margin=dict(l=35, r=25, t=60, b=45),
        font=dict(family="Arial, sans-serif", color="#1b3550"),
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
    )
    return figure.to_html(full_html=False, include_plotlyjs=True if embed_js else False,
                          config={"displaylogo": False, "responsive": True})


def build_dashboard(output: Path) -> dict:
    quality = json.loads((EVIDENCE / "C07-quality.json").read_text(encoding="utf-8"))
    recovery = json.loads((EVIDENCE / "C09-baseline.json").read_text(encoding="utf-8"))
    source_profile = json.loads((EVIDENCE / "C01-profile.json").read_text(encoding="utf-8"))
    if quality["status"] != "LOCAL_RELIABILITY_PASS":
        raise ValueError("C07 measured local audit did not pass")
    if recovery["status"] != "LOCAL_RECOVERY_PASS":
        raise ValueError("C09 measured local recovery did not pass")
    if quality["cdc_fixture_hash"] != recovery["valid_input_sha256"]:
        raise ValueError("C07 and C09 used different CDC fixtures")
    for name, source_hash in quality["source_hashes"].items():
        if source_profile["tables"][name]["sha256"] != source_hash:
            raise ValueError(f"C01 and C07 used different {name} source files")
        if source_profile["tables"][name]["rows"] != quality["source_counts"][name]:
            raise ValueError(f"C01 and C07 disagree on {name} source rows")

    source = quality["source_counts"]
    rows = [source[name] for name in ("branches", "merchants", "customers", "accounts", "transactions")]
    source_fig = go.Figure(go.Bar(
        x=["Branches", "Merchants", "Customers", "Accounts", "Transactions"],
        y=rows, marker_color="#147d86", text=[f"{value:,}" for value in rows],
        textposition="outside", hovertemplate="%{x}: %{y:,} rows<extra></extra>",
    ))
    source_fig.update_layout(title="SQL Shed source snapshot", yaxis_title="Rows", yaxis_type="log")

    currencies = sorted(quality["source_currency_net_cents"])
    currency_fig = go.Figure(go.Bar(
        x=currencies,
        y=[quality["source_currency_net_cents"][key] / 100 for key in currencies],
        marker_color=["#2e749e", "#147d86", "#9a6b22"],
        hovertemplate="%{x}: %{y:,.2f} signed units<extra></extra>",
    ))
    currency_fig.update_layout(title="Local signed net by source account currency", yaxis_title="Currency units")

    cdc_fig = go.Figure(go.Bar(
        x=["Received", "Valid history", "Current keys", "Quarantine", "Duplicate deliveries", "Late ignored", "Tombstones"],
        y=[quality["cdc_received"], quality["cdc_history_count"], quality["cdc_current_count"],
           quality["cdc_quarantine_count"], quality["cdc_technical_duplicates_ignored"],
           quality["cdc_out_of_order_ignored"], quality["cdc_tombstone_count"]],
        marker_color="#3b6394",
        hovertemplate="%{x}: %{y} records<extra></extra>",
    ))
    cdc_fig.update_layout(title="CDC local reference-model measures (not mutually exclusive)", yaxis_title="Records")

    durations = recovery["raw_durations_ms"]
    timing_fig = go.Figure()
    timing_fig.add_trace(go.Scatter(
        x=[row["run"] for row in durations], y=[row["full_rebuild_ms"] for row in durations],
        name="Full rebuild", mode="lines+markers", line=dict(color="#147d86"),
    ))
    timing_fig.add_trace(go.Scatter(
        x=[row["run"] for row in durations], y=[row["incremental_end_to_end_ms"] for row in durations],
        name="Baseline + delta", mode="lines+markers", line=dict(color="#9a6b22"),
    ))
    timing_fig.update_layout(title="Five local in-memory runs", xaxis_title="Run", yaxis_title="Milliseconds")

    checkpoint_rows = []
    for number in range(11):
        name = f"C{number:02d}"
        path = ROOT / "docs/checkpoints" / f"{name}.md"
        if not path.exists():
            status = "NOT_STARTED"
        else:
            match = re.search(r"^Status: (PASS|FAIL|BLOCKED|MANUAL_REQUIRED)$",
                              path.read_text(encoding="utf-8"), re.MULTILINE)
            status = match.group(1) if match else "UNRECORDED"
        checkpoint_rows.append((name, status))
    checkpoint_html = "".join(
        f'<tr><td><a href="../docs/checkpoints/{name}.md">{name}</a></td><td>{html.escape(status)}</td></tr>'
        for name, status in checkpoint_rows
    )

    template = Template("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Banking Data Reliability Control Tower — Local Evidence</title>
<style>
body{margin:0;background:#eef3f6;color:#19334c;font-family:Arial,sans-serif}header{background:#123a52;color:white;padding:28px 5vw}h1{margin:0 0 6px;font-size:28px}header p{margin:0;color:#d7e7ef}main{max-width:1400px;margin:auto;padding:24px}.notice{background:#fff4d9;border-left:5px solid #b97913;padding:16px;margin-bottom:20px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px}.card,.panel{background:white;border:1px solid #dbe5eb;border-radius:8px;padding:16px;box-shadow:0 2px 8px #123a5210}.card strong{display:block;font-size:27px;margin-top:8px;color:#126d77}.card small{color:#587086}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(430px,1fr));gap:16px;margin-top:18px}.panel{overflow:hidden}.panel p{font-size:13px;color:#536b7c}.details{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:18px}table{width:100%;border-collapse:collapse}td,th{padding:8px;border-bottom:1px solid #e2e9ed;text-align:left}a{color:#126d77}footer{padding:24px 5vw;color:#536b7c;font-size:13px}@media(max-width:700px){.grid,.details{grid-template-columns:1fr}}
</style></head><body><header><h1>Banking Data Reliability Control Tower</h1><p>Measured local evidence · SQL Shed public synthetic data · C03 deterministic CDC fixture</p></header><main>
<div class="notice"><strong>Cloud verification pending.</strong> These are local source, reference-model, and in-memory timing results. The submitted C04 PySpark notebook has no observed completion result. C05–C09 Databricks Delta and Lakeflow results are not represented here.</div>
<section class="cards">
<div class="card"><small>SQL Shed transactions</small><strong>$transaction_count</strong><small>Unique source IDs</small></div>
<div class="card"><small>Local net residual</small><strong>$residual</strong><small>Cents across EUR, GBP, USD</small></div>
<div class="card"><small>CDC quarantined</small><strong>$quarantine</strong><small>Of $received fixture records</small></div>
<div class="card"><small>Expected states checked</small><strong>$states</strong><small>Local reference model</small></div>
<div class="card"><small>Recovery comparison</small><strong>$recovery</strong><small>Interrupted replay vs uninterrupted</small></div>
</section>
<section class="grid"><div class="panel">$source_chart</div><div class="panel">$currency_chart<p>Currency totals are kept separate. Source timestamps are timezone-naive.</p></div><div class="panel">$cdc_chart<p>Duplicate and late records remain in immutable history; similar business payments are review-only.</p></div><div class="panel">$timing_chart<p>Python reference reducer only. Five warm in-memory runs; no Databricks speed claim.</p></div></section>
<section class="details"><div class="panel"><h2>Quality watch</h2><p>Account lifecycle warnings: <strong>$lifecycle</strong> source records. Suspected adjacent card-payment pairs: <strong>$suspected</strong>; no rows removed. Technical duplicate source transaction IDs: <strong>0</strong>.</p><p>Source hashes and detailed counts: <a href="../docs/checkpoints/evidence/C07-quality.json">C07 quality evidence</a>. Raw durations and state hashes: <a href="../docs/checkpoints/evidence/C09-baseline.json">C09 recovery evidence</a>.</p></div><div class="panel"><h2>Checkpoint status</h2><table><thead><tr><th>Checkpoint</th><th>Technical status</th></tr></thead><tbody>$checkpoints</tbody></table></div></section>
</main><footer>Generated from evidence observed at $quality_time and $recovery_time (UTC). This local dashboard is a portfolio artifact, not a live banking monitor or compliance certification.</footer></body></html>""")
    output.parent.mkdir(parents=True, exist_ok=True)
    content = template.substitute(
        transaction_count=f"{source['transactions']:,}", residual=str(sum(abs(value) for value in quality["unexplained_local_residual_cents"].values())),
        quarantine=quality["cdc_quarantine_count"], received=quality["cdc_received"],
        states=quality["cdc_expected_states_checked"], recovery="MATCH" if recovery["recovery_matches_uninterrupted"] else "FAIL",
        source_chart=_chart(source_fig, embed_js=True), currency_chart=_chart(currency_fig, embed_js=False),
        cdc_chart=_chart(cdc_fig, embed_js=False), timing_chart=_chart(timing_fig, embed_js=False),
        lifecycle=f"{source_profile['audits']['transaction_account_dates']['before_open_date'] + source_profile['audits']['transaction_account_dates']['after_close_date']:,}",
        suspected=quality["suspected_card_adjacent_pairs_review_only"],
        checkpoints=checkpoint_html, quality_time=html.escape(quality["observed_at_utc"]),
        recovery_time=html.escape(recovery["observed_at_utc"]),
    )
    output.write_text(content, encoding="utf-8")
    return {"status": "LOCAL_DASHBOARD_BUILT", "output": str(output),
            "bytes": output.stat().st_size, "checkpoint_rows": len(checkpoint_rows)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/control_tower.html")
    args = parser.parse_args()
    print(json.dumps(build_dashboard(args.output)))


if __name__ == "__main__":
    main()
