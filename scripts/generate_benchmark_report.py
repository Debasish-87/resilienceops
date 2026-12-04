#!/usr/bin/env python3

import json
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table,
    TableStyle, Image, PageBreak
)

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "artifacts/benchmarks/resilience-20261204T054228Z"
OUT = BENCH / "python-report"

OUT.mkdir(parents=True, exist_ok=True)

PHASES = {
    "Baseline": "baseline",
    "Chaos": "chaos",
    "Recovery": "recovery",
}

# --------------------------------------------------
# 1. LOAD ACTUAL BENCHMARK DATA
# --------------------------------------------------

data = {}

for phase, folder in PHASES.items():
    path = BENCH / folder / "benchmark.json"

    with path.open() as f:
        raw = json.load(f)

    data[phase] = {
        "k6": raw["k6"],
        "prometheus": raw["prometheus"],
        "created_at": raw["benchmark"]["created_at"],
    }

with (BENCH / "chaos/recovery.json").open() as f:
    recovery = json.load(f)

# --------------------------------------------------
# 2. PREPARE COMPARISON TABLE
# --------------------------------------------------

metrics = [
    ("Requests", "requests_total"),
    ("Throughput (req/s)", "requests_per_second"),
    ("Average latency (ms)", "latency_avg_ms"),
    ("Median latency (ms)", "latency_median_ms"),
    ("p90 latency (ms)", "latency_p90_ms"),
    ("p95 latency (ms)", "latency_p95_ms"),
    ("p99 latency (ms)", "latency_p99_ms"),
    ("Maximum latency (ms)", "latency_max_ms"),
    ("HTTP failure rate", "failed_request_rate"),
    ("Check pass rate", "checks_pass_rate"),
    ("Maximum virtual users", "max_virtual_users"),
]

comparison_rows = []

for label, key in metrics:
    row = {"metric": label}

    for phase in PHASES:
        value = data[phase]["k6"][key]

        if key in ("failed_request_rate", "checks_pass_rate"):
            value = value * 100

        row[phase] = value

    comparison_rows.append(row)

csv_path = OUT / "benchmark-comparison.csv"

with csv_path.open("w", newline="") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=["metric", "Baseline", "Chaos", "Recovery"]
    )
    writer.writeheader()
    writer.writerows(comparison_rows)

# --------------------------------------------------
# 3. GENERATE GRAPHS
# --------------------------------------------------

phases = list(PHASES.keys())
k6 = {p: data[p]["k6"] for p in phases}

def save_bar_chart(filename, title, values, ylabel):
    fig, ax = plt.subplots(figsize=(9, 5))

    bars = ax.bar(phases, values)

    ax.set_title(title, fontsize=15, pad=15)
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", alpha=0.25)

    ax.bar_label(
        bars,
        labels=[f"{v:.2f}" for v in values],
        padding=4
    )

    fig.tight_layout()
    path = OUT / filename
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)

    return path


throughput_chart = save_bar_chart(
    "throughput.png",
    "Throughput by Benchmark Phase",
    [k6[p]["requests_per_second"] for p in phases],
    "Requests per second"
)

average_chart = save_bar_chart(
    "average-latency.png",
    "Average Latency by Benchmark Phase",
    [k6[p]["latency_avg_ms"] for p in phases],
    "Milliseconds"
)

success_chart = save_bar_chart(
    "http-success-rate.png",
    "HTTP Success Rate by Benchmark Phase",
    [(1 - k6[p]["failed_request_rate"]) * 100 for p in phases],
    "Success rate (%)"
)

# Remove the obsolete chart so the report directory has no stale graph.
old_failure_chart = OUT / "http-failure-rate.png"
if old_failure_chart.exists():
    old_failure_chart.unlink()

# Latency percentile comparison
fig, ax = plt.subplots(figsize=(9, 5))

percentiles = ["p90", "p95", "p99"]
keys = ["latency_p90_ms", "latency_p95_ms", "latency_p99_ms"]
x = range(len(percentiles))
width = 0.24

for index, phase in enumerate(phases):
    values = [k6[phase][key] for key in keys]
    positions = [v + (index - 1) * width for v in x]

    bars = ax.bar(
        positions,
        values,
        width,
        label=phase
    )

    ax.bar_label(bars, fmt="%.0f", fontsize=8, padding=2)

ax.set_xticks(list(x))
ax.set_xticklabels(percentiles)
ax.set_ylabel("Milliseconds")
ax.set_title("Latency Percentile Comparison")
ax.legend()
ax.grid(axis="y", alpha=0.25)

fig.tight_layout()
latency_chart = OUT / "latency-percentiles.png"
fig.savefig(latency_chart, dpi=180, bbox_inches="tight")
plt.close(fig)

# --------------------------------------------------
# 4. RECOVERY TABLE
# --------------------------------------------------

prom = data["Chaos"]["prometheus"]

recovery_rows = [
    ["Recovery metric", "Observed value"],
    ["Injected Pod", recovery["injected_pod"]],
    ["Recovery status", recovery["recovery_status"]],
    ["Recovery duration", f'{recovery["recovery_time_seconds"]:.3f} seconds'],
    ["HTTP status after recovery", recovery["http_status_after_recovery"]],
    ["Desired replicas", recovery["desired_replicas"]],
    ["Recovered Ready replicas", recovery["recovered_ready_replicas"]],
    ["Controller incidents delta", prom["controller_incidents_total_delta"]],
    ["Controller recoveries delta", prom["controller_recoveries_total_delta"]],
    ["Recovery verifications delta", prom["controller_recovery_verifications_total_delta"]],
    ["Verification failures delta", prom["controller_recovery_verification_failures_total_delta"]],
    ["Remediation attempts delta", prom["controller_remediation_attempts_total_delta"]],
    ["Controller recovery metric", f'{prom["controller_recovery_duration_sum_delta"]:.3f} seconds'],
    ["Auto remediation enabled", recovery["auto_remediate"]],
    ["Recovery method", recovery["recovery_method"]],
]

with (OUT / "recovery-metrics.csv").open("w", newline="") as f:
    writer = csv.writer(f)
    writer.writerows(recovery_rows)

# --------------------------------------------------
# 5. PDF REPORT
# --------------------------------------------------

pdf_path = OUT / "ResilienceOps-Benchmark-Report.pdf"

doc = SimpleDocTemplate(
    str(pdf_path),
    pagesize=landscape(A4),
    rightMargin=15 * mm,
    leftMargin=15 * mm,
    topMargin=15 * mm,
    bottomMargin=15 * mm,
)

doc.title = "ResilienceOps — Kubernetes SRE Resilience Benchmark"
doc.author = "ResilienceOps Engineering Team"
doc.subject = "Three-phase EKS benchmark: baseline, Pod deletion under load, and recovery"
doc.creator = "ResilienceOps Python Benchmark Report Generator"

styles = getSampleStyleSheet()

styles.add(ParagraphStyle(
    name="ReportTitle",
    parent=styles["Title"],
    alignment=TA_CENTER,
    fontSize=23,
    leading=28,
    spaceAfter=12,
))

story = []

story.append(Paragraph(
    "ResilienceOps — SRE Benchmark Report",
    styles["ReportTitle"]
))

story.append(Paragraph(
    "Three-phase Kubernetes resilience benchmark | 04 December 2026",
    styles["Heading2"]
))

story.append(Spacer(1, 8))

story.append(Paragraph(
    "Test phases: Baseline load, controlled frontend Pod deletion under load, "
    "and post-recovery load validation.",
    styles["BodyText"]
))

story.append(Spacer(1, 12))

# Main comparison table
table_data = [["Metric", "Baseline", "Chaos", "Recovery"]]

for row in comparison_rows:
    key = row["metric"]

    if key in ("HTTP failure rate", "Check pass rate"):
        values = [f'{row[p]:.2f}%' for p in phases]
    elif key == "Throughput (req/s)":
        values = [f'{row[p]:.3f}' for p in phases]
    else:
        values = [f'{row[p]:.2f}' for p in phases]

    table_data.append([key] + values)

table = Table(
    table_data,
    repeatRows=1,
    colWidths=[75 * mm, 45 * mm, 45 * mm, 45 * mm]
)

table.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#243B53")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1),
     [colors.white, colors.HexColor("#F0F4F8")]),
    ("PADDING", (0, 0), (-1, -1), 7),
    ("FONTSIZE", (0, 0), (-1, -1), 8),
]))

story.append(table)
story.append(PageBreak())

# Graph pages
for title, chart in [
    ("Throughput", throughput_chart),
    ("Average latency", average_chart),
    ("Latency percentiles", latency_chart),
    ("HTTP success rate", success_chart),
]:
    story.append(Paragraph(title, styles["Heading1"]))
    story.append(Image(str(chart), width=245 * mm, height=135 * mm))
    story.append(PageBreak())

# Recovery section
story.append(Paragraph("Chaos Recovery Evidence", styles["Heading1"]))
story.append(Spacer(1, 8))

recovery_table = Table(
    recovery_rows,
    colWidths=[85 * mm, 145 * mm],
    repeatRows=1
)

recovery_table.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#243B53")),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1),
     [colors.white, colors.HexColor("#F0F4F8")]),
    ("PADDING", (0, 0), (-1, -1), 7),
    ("FONTSIZE", (0, 0), (-1, -1), 9),
]))

story.append(recovery_table)
story.append(Spacer(1, 15))

story.append(Paragraph("Engineering Findings", styles["Heading1"]))

findings = [
    "HTTP failure rate remained at 0% across all three benchmark phases.",
    "Chaos injection increased p95 and p99 latency compared with baseline.",
    "Kubernetes self-healing restored the frontend to two Ready replicas.",
    f'Recorded Pod recovery duration: {recovery["recovery_time_seconds"]:.3f} seconds.',
    "Controller operated in observe-only mode; no automated remediation was attempted.",
    "CPU and memory metrics were unavailable and are intentionally not plotted.",
    "This test covers one frontend Pod deletion, not a full Availability Zone failure.",
]

for finding in findings:
    story.append(Paragraph("• " + finding, styles["BodyText"]))
    story.append(Spacer(1, 5))

story.append(Spacer(1, 12))

story.append(Paragraph(
    "Data source: original benchmark.json files, chaos/recovery.json, "
    "and Prometheus metrics captured during the benchmark.",
    styles["Italic"]
))

doc.build(story)

# --------------------------------------------------
# 6. FINAL OUTPUT
# --------------------------------------------------

print("\n===== REPORT GENERATION COMPLETE =====")
print("Output directory:", OUT)
print("PDF:", pdf_path)
print("Comparison CSV:", csv_path)
print("Recovery CSV:", OUT / "recovery-metrics.csv")
print("\nGenerated charts:")

for chart in [
    throughput_chart,
    average_chart,
    latency_chart,
    success_chart,
]:
    print("-", chart.name)

print("\nAll values loaded from original benchmark JSON files.")
