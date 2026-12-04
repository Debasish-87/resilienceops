#!/usr/bin/env python3

import argparse
import csv
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


QUERIES = {
    "frontend_desired_replicas":
        'kube_deployment_spec_replicas{namespace="online-boutique",deployment="frontend"}',
    "frontend_available_replicas":
        'kube_deployment_status_replicas_available{namespace="online-boutique",deployment="frontend"}',
    "frontend_cpu_cores":
        'sum(rate(container_cpu_usage_seconds_total{namespace="online-boutique",pod=~"frontend-.*",container!="",container!="POD"}[2m]))',
    "frontend_memory_bytes":
        'sum(container_memory_working_set_bytes{namespace="online-boutique",pod=~"frontend-.*",container!="",container!="POD"})',
    "frontend_container_restarts":
        'sum(kube_pod_container_status_restarts_total{namespace="online-boutique",pod=~"frontend-.*"})',
    "controller_incidents_total":
        "sum(resilienceops_incidents_total)",
    "controller_recoveries_total":
        "sum(resilienceops_recoveries_total)",
    "controller_recovery_timeouts_total":
        "sum(resilienceops_recovery_timeouts_total)",
    "controller_active_incidents":
        "sum(resilienceops_active_incidents)",
    "controller_remediation_attempts_total":
        "sum(resilienceops_remediation_attempts_total)",
    "controller_eviction_requests_total":
        "sum(resilienceops_eviction_requests_total)",
    "controller_eviction_rejections_total":
        "sum(resilienceops_eviction_rejections_total)",
    "controller_recovery_verifications_total":
        "sum(resilienceops_recovery_verifications_total)",
    "controller_recovery_verification_failures_total":
        "sum(resilienceops_recovery_verification_failures_total)",
    "controller_recovery_duration_sum":
        "sum(resilienceops_recovery_duration_seconds_sum)",
    "controller_recovery_duration_count":
        "sum(resilienceops_recovery_duration_seconds_count)",
}

GAUGE_KEYS = [
    "frontend_desired_replicas",
    "frontend_available_replicas",
    "frontend_cpu_cores",
    "frontend_memory_bytes",
    "controller_active_incidents",
]

COUNTER_KEYS = [key for key in QUERIES if key not in GAUGE_KEYS]


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def query_prometheus(base_url):
    snapshot = {
        "timestamp": utc_now(),
        "prometheus_url": base_url,
        "metrics": {},
        "errors": {},
    }

    for name, expression in QUERIES.items():
        url = (
            base_url.rstrip("/")
            + "/api/v1/query?"
            + urllib.parse.urlencode({"query": expression})
        )

        try:
            request = urllib.request.Request(
                url,
                headers={"Accept": "application/json"},
            )

            with urllib.request.urlopen(request, timeout=10) as response:
                payload = json.loads(response.read().decode())

            if payload.get("status") != "success":
                raise RuntimeError(payload.get("error", "Query failed"))

            results = payload.get("data", {}).get("result", [])

            snapshot["metrics"][name] = (
                float(results[0]["value"][1]) if results else None
            )

        except Exception as exc:
            snapshot["metrics"][name] = None
            snapshot["errors"][name] = str(exc)

    return snapshot


def snapshot_command(args):
    result = query_prometheus(args.prom_url)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n")

    available = sum(
        value is not None for value in result["metrics"].values()
    )

    print(f"Snapshot saved: {output}")
    print(f"Available metrics: {available}/{len(QUERIES)}")
    print(f"Query errors: {len(result['errors'])}")

    return 1 if available == 0 else 0


def get_k6_value(summary, name, *fields):
    metrics = summary.get("metrics")

    if not isinstance(metrics, dict):
        return None

    data = metrics.get(name, {})
    values = data.get("values", data)

    for field in fields:
        if values.get(field) is not None:
            return values[field]

    return None


def calculate_delta(before, after, key):
    first = before.get("metrics", {}).get(key)
    last = after.get("metrics", {}).get(key)

    if first is None or last is None:
        return None

    return last - first


def display(value, suffix=""):
    if value is None:
        return "N/A"
    return f"{value:.4f}{suffix}"


def report_command(args):
    summary_path = Path(args.summary)
    before_path = Path(args.before)
    after_path = Path(args.after)

    for path in (summary_path, before_path, after_path):
        if not path.is_file():
            raise FileNotFoundError(f"Missing input file: {path}")

    summary = json.loads(summary_path.read_text())
    before = json.loads(before_path.read_text())
    after = json.loads(after_path.read_text())

    if get_k6_value(summary, "http_reqs", "count") is None:
        raise ValueError(
            "No http_reqs data in summary.json: k6 made no requests "
            "or the summary format is unsupported"
        )

    def k6(name, *fields):
        return get_k6_value(summary, name, *fields)

    k6_metrics = {
        "requests_total": k6("http_reqs", "count"),
        "requests_per_second": k6("http_reqs", "rate"),
        "failed_request_rate": k6("http_req_failed", "value", "rate"),
        "latency_avg_ms": k6("http_req_duration", "avg"),
        "latency_min_ms": k6("http_req_duration", "min"),
        "latency_median_ms": k6("http_req_duration", "med"),
        "latency_p90_ms": k6("http_req_duration", "p(90)"),
        "latency_p95_ms": k6("http_req_duration", "p(95)"),
        "latency_p99_ms": k6("http_req_duration", "p(99)"),
        "latency_max_ms": k6("http_req_duration", "max"),
        "checks_pass_rate": k6("checks", "value", "rate"),
        "max_virtual_users": k6("vus_max", "max", "value"),
    }

    prom_metrics = {}

    for key in after.get("metrics", {}):
        prom_metrics[key + "_before"] = before.get("metrics", {}).get(key)
        prom_metrics[key + "_after"] = after.get("metrics", {}).get(key)

    for key in COUNTER_KEYS:
        prom_metrics[key + "_delta"] = calculate_delta(before, after, key)

    recovery_count = prom_metrics.get(
        "controller_recovery_duration_count_delta"
    )
    recovery_sum = prom_metrics.get(
        "controller_recovery_duration_sum_delta"
    )

    average_recovery = (
        recovery_sum / recovery_count
        if recovery_count is not None
        and recovery_count > 0
        and recovery_sum is not None
        else None
    )

    prom_metrics["controller_recovery_avg_seconds_during_run"] = (
        average_recovery
    )

    result = {
        "benchmark": {
            "created_at": utc_now(),
            "target_url": args.target_url,
            "profile": args.profile,
            "environment": args.environment,
            "notes": args.notes,
            "prometheus_before": before.get("timestamp"),
            "prometheus_after": after.get("timestamp"),
        },
        "k6": k6_metrics,
        "prometheus": prom_metrics,
        "collection_errors": {
            "before": before.get("errors", {}),
            "after": after.get("errors", {}),
        },
    }

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    json_path = output_dir / "benchmark.json"
    csv_path = output_dir / "benchmark.csv"
    report_path = output_dir / "report.md"

    json_path.write_text(json.dumps(result, indent=2) + "\n")

    with csv_path.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["section", "metric", "value"])

        for section in ("k6", "prometheus"):
            for key, value in result[section].items():
                writer.writerow([section, key, value])

    report = [
        "# ResilienceOps Benchmark Report",
        "",
        f"- Created: {result['benchmark']['created_at']}",
        f"- Environment: {args.environment}",
        f"- Profile: {args.profile}",
        f"- Target: {args.target_url}",
        f"- Notes: {args.notes or 'None'}",
        "",
        "## HTTP performance (k6)",
        "",
        "| Metric | Result |",
        "|---|---:|",
        f"| Total requests | {display(k6_metrics['requests_total'])} |",
        f"| Throughput | {display(k6_metrics['requests_per_second'], ' req/s')} |",
        f"| Failed request rate | {display(k6_metrics['failed_request_rate'])} |",
        f"| Average latency | {display(k6_metrics['latency_avg_ms'], ' ms')} |",
        f"| Median latency | {display(k6_metrics['latency_median_ms'], ' ms')} |",
        f"| p90 latency | {display(k6_metrics['latency_p90_ms'], ' ms')} |",
        f"| p95 latency | {display(k6_metrics['latency_p95_ms'], ' ms')} |",
        f"| p99 latency | {display(k6_metrics['latency_p99_ms'], ' ms')} |",
        f"| Maximum latency | {display(k6_metrics['latency_max_ms'], ' ms')} |",
        f"| Check pass rate | {display(k6_metrics['checks_pass_rate'])} |",
        f"| Maximum virtual users | {display(k6_metrics['max_virtual_users'])} |",
        "",
        "## Infrastructure and SRE metrics",
        "",
        "| Metric | Before | After | Delta |",
        "|---|---:|---:|---:|",
    ]

    for key in QUERIES:
        delta = (
            display(prom_metrics.get(key + "_delta"))
            if key in COUNTER_KEYS
            else "-"
        )
        report.append(
            f"| {key} "
            f"| {display(prom_metrics.get(key + '_before'))} "
            f"| {display(prom_metrics.get(key + '_after'))} "
            f"| {delta} |"
        )

    report += [
        "",
        "## Recovery duration",
        "",
        f"Average during run: {display(average_recovery, ' s')}",
        "",
        "## Interpretation",
        "",
        "- HTTP performance values come from k6.",
        "- Infrastructure and controller values come from Prometheus.",
        "- Counter deltas are calculated from before/after snapshots.",
        "- CPU and memory are point-in-time measurements, not peak values.",
        "- N/A means the metric was unavailable, not zero.",
        "- Counter resets can affect deltas if a monitored Pod restarts.",
        "- Compare runs only when workload and environment are equivalent.",
        "",
        "Raw inputs: `summary.json`, `prometheus-before.json`, `prometheus-after.json`.",
    ]

    report_path.write_text("\n".join(report) + "\n")

    print(f"JSON report: {json_path}")
    print(f"CSV report: {csv_path}")
    print(f"Markdown report: {report_path}")


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)

    snapshot = commands.add_parser("snapshot")
    snapshot.add_argument("--prom-url", default="http://127.0.0.1:9090")
    snapshot.add_argument("--output", required=True)
    snapshot.set_defaults(func=snapshot_command)

    report = commands.add_parser("report")
    report.add_argument("--summary", required=True)
    report.add_argument("--before", required=True)
    report.add_argument("--after", required=True)
    report.add_argument("--output-dir", required=True)
    report.add_argument("--target-url", required=True)
    report.add_argument("--profile", default="frontend-load")
    report.add_argument("--environment", default="kind-sre-lab")
    report.add_argument("--notes", default="")
    report.set_defaults(func=report_command)

    args = parser.parse_args()

    try:
        return args.func(args)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
