"""Build a self-contained, LinkedIn-sized SVG from locally stored brand paths.

The diagram is a portfolio illustration. Dashed connectors indicate cloud
integration that has not been verified end to end.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ICONS = ROOT / "docs/images/brand_icons.json"
OUTPUT = ROOT / "docs/images/architecture.svg"
BRANDS = json.loads(ICONS.read_text(encoding="utf-8"))
PATHS = {}
for name, item in BRANDS.items():
    root = ET.fromstring(item["svg"])
    paths = [element for element in root.iter() if element.tag.rsplit("}", 1)[-1] == "path"]
    if len(paths) != 1:
        raise ValueError(f"Expected one vector path for {name}")
    PATHS[name] = (paths[0].attrib["d"], int(root.attrib["viewBox"].split()[-1]))


def text(x: int, y: int, value: str, css: str, *, anchor: str = "middle") -> str:
    return f'<text x="{x}" y="{y}" class="{css}" text-anchor="{anchor}">{escape(value)}</text>'


def icon(name: str, x: int, y: int, size: int, color: str) -> str:
    path, units = PATHS[name]
    scale = size / units
    return (f'<g transform="translate({x} {y}) scale({scale:.6f})" fill="{color}">'
            f'<path d="{escape(path, quote=True)}"/></g>')


def arrow(x1: int, x2: int, y: int, label: str = "", *, pending: bool = False) -> str:
    css = "pending" if pending else "arrow"
    result = f'<path class="{css}" d="M{x1} {y} H{x2}"/>'
    if label:
        result += text((x1 + x2) // 2, y - 13, label, "arrow-label")
    return result


def chip(cx: int, y: int, label: str, kind: str) -> str:
    width = max(142, len(label) * 8 + 24)
    return (f'<rect x="{cx-width//2}" y="{y-19}" width="{width}" height="27" rx="13" class="chip-{kind}"/>'
            + text(cx, y, label, f"chip-text-{kind}"))


def panel(y: int, height: int, number: str, title: str, subtitle: str) -> str:
    return (f'<rect x="40" y="{y}" width="1840" height="{height}" class="panel"/>'
            f'<rect x="40" y="{y}" width="1840" height="47" class="panel-head"/>'
            f'<rect x="57" y="{y+16}" width="17" height="17" class="collapse"/>'
            f'<path d="M61 {y+24} H70" stroke="#192d47" stroke-width="2"/>'
            + text(91, y + 31, f"{number}   {title}", "panel-title", anchor="start")
            + text(1853, y + 31, subtitle, "panel-sub", anchor="end"))


def source_logo(cx: int, y: int) -> str:
    return (f'<circle cx="{cx}" cy="{y+37}" r="42" fill="#e7f2fb" stroke="#2d78ac" stroke-width="2"/>'
            f'<path d="M{cx-25} {y+14} L{cx} {y+2} L{cx+25} {y+14} M{cx-29} {y+20} H{cx+29} '
            f'M{cx-21} {y+23} V{y+52} M{cx-7} {y+23} V{y+52} M{cx+7} {y+23} V{y+52} '
            f'M{cx+21} {y+23} V{y+52} M{cx-28} {y+57} H{cx+28}" '
            'fill="none" stroke="#2d78ac" stroke-width="4" stroke-linecap="round"/>')


def file_logo(cx: int, y: int, label: str) -> str:
    return (f'<path d="M{cx-29} {y} H{cx+10} L{cx+30} {y+20} V{y+75} '
            f'Q{cx+30} {y+80} {cx+25} {y+80} H{cx-29} Q{cx-34} {y+80} {cx-34} {y+75} '
            f'V{y+5} Q{cx-34} {y} {cx-29} {y}Z" fill="#eaf1ff" stroke="#3c6ab2" stroke-width="3"/>'
            f'<path d="M{cx+10} {y} V{y+20} H{cx+30}" fill="none" stroke="#3c6ab2" stroke-width="3"/>'
            f'<path d="M{cx-22} {y+40} H{cx+17} M{cx-22} {y+53} H{cx+17}" stroke="#3c6ab2" stroke-width="3"/>'
            + text(cx, y + 71, label, "file-word"))


def history_logo(cx: int, y: int) -> str:
    return (f'<rect x="{cx-36}" y="{y+20}" width="72" height="48" rx="8" fill="#eaf7f6" stroke="#168985" stroke-width="3"/>'
            f'<rect x="{cx-29}" y="{y+11}" width="58" height="16" rx="4" fill="#b8e7e2" stroke="#168985" stroke-width="3"/>'
            f'<path d="M{cx-22} {y+38} H{cx+23} M{cx-22} {y+51} H{cx+12}" stroke="#168985" stroke-width="3"/>'
            f'<circle cx="{cx+31}" cy="{y+66}" r="13" fill="#ffead9" stroke="#cf6d32" stroke-width="3"/>'
            f'<path d="M{cx+24} {y+59} L{cx+38} {y+73} M{cx+38} {y+59} L{cx+24} {y+73}" stroke="#cf6d32" stroke-width="3"/>')


def state_logo(cx: int, y: int) -> str:
    return (f'<circle cx="{cx}" cy="{y+38}" r="38" fill="#eef0fc" stroke="#606fba" stroke-width="3"/>'
            f'<path d="M{cx} {y+15} V{y+38} L{cx+20} {y+51}" fill="none" stroke="#606fba" stroke-width="5" stroke-linecap="round"/>'
            f'<circle cx="{cx}" cy="{y+38}" r="5" fill="#606fba"/>')


def build() -> str:
    parts = ["""<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080" role="img" aria-labelledby="title desc">
<title id="title">Banking Data Reliability and CDC Lakehouse data flow</title>
<desc id="desc">LinkedIn landscape diagram with real technology logos. SQL Shed data flows through Python, Parquet, Databricks Bronze, Apache Spark Silver, and Delta Lake Gold. Synthetic CDC fixtures flow through validation, history, canonical state, and customer SCD Type 2. Local quality and recovery evidence feed an offline Plotly dashboard and a GitHub-ready portfolio. Dashed arrows indicate pending full cloud runs.</desc>
<defs>
<pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse"><path d="M28 0H0V28" fill="none" stroke="#e9eef3" stroke-width="1"/></pattern>
<marker id="head" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M1 1L9 5L1 9Z" fill="#243951"/></marker>
<style>
.title{font:700 48px Arial,sans-serif;fill:#102540}.subtitle{font:20px Arial,sans-serif;fill:#52657b}.panel{fill:#fff;stroke:#1f334a;stroke-width:2}.panel-head{fill:#eaf1f7;stroke:#1f334a;stroke-width:2}.collapse{fill:#fff;stroke:#1f334a;stroke-width:1.5}.panel-title{font:700 26px Arial,sans-serif;fill:#102540}.panel-sub{font:16px Arial,sans-serif;fill:#52657b}.brand-word{font:700 22px Arial,sans-serif;fill:#2d78ac}.file-word{font:700 15px Arial,sans-serif;fill:#3c6ab2}.node-title{font:700 21px Arial,sans-serif;fill:#102540}.node-sub{font:16px Arial,sans-serif;fill:#52657b}.tiny{font:14px Arial,sans-serif;fill:#61758b}.arrow,.pending{fill:none;stroke:#243951;stroke-width:2.3;marker-end:url(#head);stroke-linecap:round;stroke-linejoin:round}.pending{stroke-dasharray:8 7;stroke:#6c8297}.arrow-label{font:14px Arial,sans-serif;fill:#52657b}.chip-cloud{fill:#d8f2e9}.chip-local{fill:#e2edff}.chip-pending{fill:#fff0d6}.chip-text-cloud{font:700 13px Arial,sans-serif;fill:#146d56}.chip-text-local{font:700 13px Arial,sans-serif;fill:#2b5c9d}.chip-text-pending{font:700 13px Arial,sans-serif;fill:#986018}.platform{font:700 19px Arial,sans-serif;fill:#253b55}.platform-sub{font:14px Arial,sans-serif;fill:#61758b}.footer{font:16px Arial,sans-serif;fill:#4f6479}
</style></defs>
<rect width="1920" height="1080" fill="#fbfcfe"/><rect width="1920" height="1080" fill="url(#grid)"/>
"""]
    parts += [text(960, 62, "Banking Data Reliability & CDC Lakehouse", "title"),
              text(960, 94, "Public banking transactions  |  Delta architecture  |  measured local reliability", "subtitle")]

    parts += [icon("databricks", 625, 118, 53, "#ff3621"),
              text(691, 144, "Databricks Free Edition", "platform", anchor="start"),
              text(691, 166, "Bronze observed; full CDC fixture pending", "platform-sub", anchor="start"),
              icon("githubactions", 1290, 118, 53, "#2088ff"),
              text(1357, 144, "GitHub Actions", "platform", anchor="start"),
              text(1357, 166, "Workflow defined; hosted run pending", "platform-sub", anchor="start")]

    parts.append(panel(220, 252, "01", "SOURCE SNAPSHOT / BATCH", "C01-C02 verified  ·  C05-C06 cloud run pending"))
    parts.append('<path class="arrow" d="M966 177 V199 Q966 209 976 209 H1108 Q1118 209 1118 219 V287"/>')
    centers = [170, 486, 802, 1118, 1434, 1750]
    logos = [source_logo(centers[0], 301),
             icon("python", centers[1] - 43, 299, 86, "#3776ab"),
             icon("apacheparquet", centers[2] - 43, 299, 86, "#4f6f9a"),
             icon("databricks", centers[3] - 43, 299, 86, "#ff3621"),
             icon("apachespark", centers[4] - 43, 299, 86, "#e25a1c"),
             icon("deltalake", centers[5] - 43, 299, 86, "#ff5f46")]
    parts += logos
    snapshot = [
        ("SQL Shed Banking", "320,000 transactions", "C01 SOURCE PASS", "local"),
        ("Python acquisition", "HTTP checks + profiling", "C01 LOCAL PASS", "local"),
        ("Parquet raw files", "5 immutable source files", "C01 LOCAL PASS", "local"),
        ("Bronze Delta", "5 tables + metadata", "C02 CLOUD PASS", "cloud"),
        ("Silver enrichment", "Source grain preserved", "C05 CLOUD PENDING", "pending"),
        ("Gold products", "Fact + dims + daily net", "C06 CLOUD PENDING", "pending"),
    ]
    for cx, (title, detail, status, kind) in zip(centers, snapshot):
        parts += [text(cx, 406, title, "node-title"), text(cx, 429, detail, "node-sub"), chip(cx, 458, status, kind)]
    for index, label in enumerate(("download", "validate", "bootstrap", "enrich", "publish")):
        parts.append(arrow(centers[index] + 86, centers[index + 1] - 89, 342, label, pending=index >= 3))

    parts.append(panel(492, 250, "02", "DETERMINISTIC CDC REPLAY", "C03 fixture complete  ·  C04 full Spark fixture pending"))
    cdc = [205, 580, 955, 1330, 1705]
    parts += [icon("python", cdc[0] - 42, 569, 84, "#3776ab"),
              file_logo(cdc[1], 568, "JSONL"),
              icon("apachespark", cdc[2] - 42, 569, 84, "#e25a1c"),
              history_logo(cdc[3], 569),
              state_logo(cdc[4], 569)]
    cdc_nodes = [
        ("Python generator", "Fixed seed · valid source IDs", "C03 LOCAL PASS", "local"),
        ("Immutable events", "130 valid + 6 invalid", "C03 LOCAL PASS", "local"),
        ("Delta MERGE", "Insert / update / tombstone", "FULL RUN PENDING", "pending"),
        ("History + quarantine", "130 history / 6 rejected local", "C04 LOCAL TESTED", "local"),
        ("Current + SCD Type 2", "60 states / customer versions", "C04 LOCAL TESTED", "local"),
    ]
    for cx, (title, detail, status, kind) in zip(cdc, cdc_nodes):
        parts += [text(cx, 675, title, "node-title"), text(cx, 698, detail, "node-sub"), chip(cx, 727, status, kind)]
    for index, label in enumerate(("emit", "validate", "retain", "materialize")):
        parts.append(arrow(cdc[index] + 82, cdc[index + 1] - 86, 611, label, pending=index >= 1))
    parts.append(panel(762, 262, "03", "RELIABILITY / DASHBOARD / PORTFOLIO", "C07-C10 local evidence  ·  hosted CI pending"))
    parts += [icon("pandas", 116, 842, 56, "#150458"),
              text(204, 865, "C07 quality audit", "node-title", anchor="start"),
              text(204, 889, "0 local currency residual", "node-sub", anchor="start"),
              icon("python", 116, 936, 56, "#3776ab"),
              text(204, 959, "C09 replay recovery", "node-title", anchor="start"),
              text(204, 983, "5 runs · state match", "node-sub", anchor="start")]
    parts += ['<path d="M425 866 H476 Q495 866 495 885 V913 M425 960 H476 Q495 960 495 941 V913" fill="none" stroke="#243951" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>',
              '<circle cx="495" cy="913" r="4" fill="#243951"/>',
              '<path class="arrow" d="M495 913 H531"/>',
              file_logo(620, 848, "JSON"),
              text(620, 955, "Evidence ledger", "node-title"),
              text(620, 979, "C01 / C07 / C09", "node-sub"),
              arrow(706, 872, 913, "render"),
              icon("plotly", 945, 844, 70, "#3f4f75"),
              text(980, 955, "Plotly Control Tower", "node-title"),
              text(980, 979, "C10 offline HTML", "node-sub"),
              arrow(1110, 1291, 913, "document"),
              icon("github", 1407, 844, 70, "#24292f"),
              text(1442, 955, "GitHub-ready portfolio", "node-title"),
              text(1442, 979, "README + tests + diagram", "node-sub")]
    parts += [text(1880, 1055, "Solid: observed local/cloud step   ·   Dashed: full cloud or hosted execution pending   ·   No live bank data", "footer", anchor="end")]
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    content = build()
    ET.fromstring(content)
    OUTPUT.write_text(content, encoding="utf-8")
    print(f"ARCHITECTURE_SVG_BUILT {OUTPUT} {len(content.encode('utf-8'))} bytes")


if __name__ == "__main__":
    main()
