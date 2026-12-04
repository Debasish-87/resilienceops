#!/usr/bin/env python3

import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path


def load_json(path):
    return json.loads(Path(path).read_text())


def value(data, section, key):
    return data.get(section, {}).get(key)


def fmt(number, suffix="", digits=2):
    if number is None:
        return "N/A"
    if isinstance(number, (int, float)):
        return f"{number:.{digits}f}{suffix}"
    return str(number)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--chaos", required=True)
    parser.add_argument("--recovery", required=True)
    parser.add_argument("--recovery-meta", required=True)
    parser.add_argument("--baseline-status", required=True, type=int)
    parser.add_argument("--chaos-status", required=True, type=int)
    parser.add_argument("--recovery-status", required=True, type=int)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    baseline = load_json(args.baseline)
    chaos = load_json(args.chaos)
    recovery = load_json(args.recovery)
    recovery_meta = load_json(args.recovery_meta)

    phases = {
        "Baseline": baseline,
        "Load + Chaos": chaos,
        "Full Recovery": recovery,
    }

    metrics = [
        ("Total requests", "requests_total", "k6", "", 0),
        ("Throughput", "requests_per_second", "k6", " req/s", 2),
        ("Average latency", "latency_avg_ms", "k6", " ms", 2),
        ("p95 latency", "latency_p95_ms", "k6", " ms", 2),
        ("p99 latency", "latency_p99_ms", "k6", " ms", 2),
        ("HTTP failure rate", "failed_request_rate", "k6", "%", 4),
        ("Check pass rate", "checks_pass_rate", "k6", "%", 2),
        ("Maximum VUs", "max_virtual_users", "k6", "", 0),
        ("Available replicas after", "frontend_available_replicas_after",
         "prometheus", "", 0),
        ("CPU cores after", "frontend_cpu_cores_after",
         "prometheus", "", 5),
        ("Memory bytes after", "frontend_memory_bytes_after",
         "prometheus", "", 0),
        ("Container restarts delta", "frontend_container_restarts_delta",
         "prometheus", "", 0),
    ]

    rows = []

    for label, key, section, suffix, digits in metrics:
        row = [label]

        for phase_name, phase in phases.items():
            raw = value(phase, section, key)

            if key in ("failed_request_rate", "checks_pass_rate") and raw is not None:
                raw = raw * 100

            if (
                key == "frontend_container_restarts_delta"
                and raw is not None
                and raw < 0
            ):
                row.append("N/A (Pod replacement/reset)")
            else:
                row.append(fmt(raw, suffix, digits))

        rows.append(row)

    recovery_seconds = recovery_meta.get("recovery_time_seconds")
    recovery_status = recovery_meta.get("recovery_status", "UNKNOWN")

    recovery_row = [
        "Pod recovery duration",
        "N/A",
        fmt(recovery_seconds, " s", 3),
        "Verified before load" if recovery_status == "PASS" else "Not verified",
    ]
    rows.append(recovery_row)

    phase_statuses = {
        "Baseline": args.baseline_status,
        "Load + Chaos": args.chaos_status,
        "Full Recovery": args.recovery_status,
    }

    status_row = [
        "Phase result",
        "PASS" if args.baseline_status == 0 else "FAIL",
        "PASS" if args.chaos_status == 0 and recovery_status == "PASS" else "FAIL",
        "PASS" if args.recovery_status == 0 else "FAIL",
    ]

    benchmark_pass = all(status == 0 for status in phase_statuses.values())
    overall_pass = benchmark_pass and recovery_status == "PASS"
    rows.append(status_row)

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)

    json_result = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "scenario": {
            "baseline": "Full load without chaos",
            "chaos": "Full load with controlled frontend Pod deletion",
            "recovery": "Full load after Kubernetes self-healing",
        },
        "recovery_metadata": recovery_meta,
        "phase_exit_statuses": phase_statuses,
        "benchmark_pass": benchmark_pass,
        "overall_pass": overall_pass,
        "phases": phases,
        "comparison_rows": rows,
    }

    (out / "resilience-comparison.json").write_text(
        json.dumps(json_result, indent=2) + "\n"
    )

    with (out / "resilience-comparison.csv").open(
        "w", newline=""
    ) as handle:
        writer = csv.writer(handle)
        writer.writerow([
            "Metric", "Baseline", "Full Load + Chaos", "Full Recovery"
        ])
        writer.writerows(rows)

    report = [
        "# ResilienceOps - Three-Phase SRE Resilience Benchmark",
        "",
        f"Generated: {json_result['created_at']}",
        "",
        "## Test scenarios",
        "",
        "1. **Baseline:** Full load without failure injection.",
        "2. **Full Load + Chaos:** Same full-load workload while one "
        "frontend Pod is deliberately deleted.",
        "3. **Full Recovery:** Same full-load workload after Kubernetes "
        "self-healing restores the frontend.",
        "",
        "## Three-phase comparison",
        "",
        "| Metric | Baseline | Full Load + Chaos | Full Recovery |",
        "|---|---:|---:|---:|",
    ]

    for row in rows:
        report.append(
            f"| {row[0]} | {row[1]} | {row[2]} | {row[3]} |"
        )

    report += [
        "",
        "## Recovery verification",
        "",
        f"- Injected Pod: `{recovery_meta.get('injected_pod', 'N/A')}`",
        f"- Recovery status: **{recovery_status}**",
        f"- Recovery duration: **{fmt(recovery_seconds, ' seconds', 3)}**",
        f"- HTTP status after recovery: "
        f"`{recovery_meta.get('http_status_after_recovery', 'N/A')}`",
        f"- Desired replicas: `{recovery_meta.get('desired_replicas', 'N/A')}`",
        f"- Ready replicas after recovery: "
        f"`{recovery_meta.get('recovered_ready_replicas', 'N/A')}`",
        f"- Automatic remediation: `{recovery_meta.get('auto_remediate', False)}`",
        f"- Recovery mechanism: "
        f"{recovery_meta.get('recovery_method', 'N/A')}",
        "",
        "## SRE interpretation",
        "",
        "- Compare baseline and chaos p95 latency to assess impact.",
        "- Compare HTTP failure rate and check pass rate during chaos.",
        "- Recovery duration measures time from Pod deletion request "
        "to full desired replica availability and HTTP health success.",
        "- Full Recovery is a new full-load run after recovery; it tests "
        "whether service performance returns under load.",
        "- CPU and memory are point-in-time Prometheus snapshots, not peaks.",
        "- This experiment validates a local single-worker Kind lab, "
        "not production or multi-node high availability.",
        "- The controller remains observe-only; Kubernetes performs "
        "the Pod self-healing.",
        "",
        "## Phase exit statuses",
        "",
        f"- Baseline k6 exit status: `{args.baseline_status}`",
        f"- Load + Chaos k6 exit status: `{args.chaos_status}`",
        f"- Full Recovery k6 exit status: `{args.recovery_status}`",
        "",
        "## Overall result",
        "",
        (
            "**BENCHMARK AND RECOVERY VERIFIED**"
            if overall_pass
            else "**BENCHMARK OR RECOVERY FAILED - REVIEW PHASE REPORTS**"
        ),
        "",
        "Review each phase's `report.md`, `k6.log`, and raw Prometheus "
        "snapshots before drawing performance conclusions.",
        "",
    ]

    (out / "resilience-comparison.md").write_text(
        "\n".join(report)
    )

    print(f"Markdown: {out / 'resilience-comparison.md'}")
    print(f"CSV:      {out / 'resilience-comparison.csv'}")
    print(f"JSON:     {out / 'resilience-comparison.json'}")


if __name__ == "__main__":
    main()
