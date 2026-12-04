# ResilienceOps Benchmark Report

- Created: 2026-12-04T05:54:16.530959+00:00
- Environment: arn:aws:eks:ap-southeast-2:058197033046:cluster/resilienceops-dev
- Profile: frontend-load
- Target: http://127.0.0.1:8080
- Notes: recovery

## HTTP performance (k6)

| Metric | Result |
|---|---:|
| Total requests | 995.0000 |
| Throughput | 5.5092 req/s |
| Failed request rate | 0.0000 |
| Average latency | 472.8799 ms |
| Median latency | 423.0015 ms |
| p90 latency | 474.4831 ms |
| p95 latency | 878.8143 ms |
| p99 latency | 1448.4703 ms |
| Maximum latency | 2489.2004 ms |
| Check pass rate | 1.0000 |
| Maximum virtual users | 15.0000 |

## Infrastructure and SRE metrics

| Metric | Before | After | Delta |
|---|---:|---:|---:|
| frontend_desired_replicas | 2.0000 | 2.0000 | - |
| frontend_available_replicas | 2.0000 | 2.0000 | - |
| frontend_cpu_cores | N/A | N/A | - |
| frontend_memory_bytes | N/A | N/A | - |
| frontend_container_restarts | 0.0000 | 0.0000 | 0.0000 |
| controller_incidents_total | 3.0000 | 3.0000 | 0.0000 |
| controller_recoveries_total | 3.0000 | 3.0000 | 0.0000 |
| controller_recovery_timeouts_total | 0.0000 | 0.0000 | 0.0000 |
| controller_active_incidents | 0.0000 | 0.0000 | - |
| controller_remediation_attempts_total | 0.0000 | 0.0000 | 0.0000 |
| controller_eviction_requests_total | 0.0000 | 0.0000 | 0.0000 |
| controller_eviction_rejections_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_verifications_total | 3.0000 | 3.0000 | 0.0000 |
| controller_recovery_verification_failures_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_duration_sum | 34.2881 | 34.2881 | 0.0000 |
| controller_recovery_duration_count | 3.0000 | 3.0000 | 0.0000 |

## Recovery duration

Average during run: N/A

## Interpretation

- HTTP performance values come from k6.
- Infrastructure and controller values come from Prometheus.
- Counter deltas are calculated from before/after snapshots.
- CPU and memory are point-in-time measurements, not peak values.
- N/A means the metric was unavailable, not zero.
- Counter resets can affect deltas if a monitored Pod restarts.
- Compare runs only when workload and environment are equivalent.

Raw inputs: `summary.json`, `prometheus-before.json`, `prometheus-after.json`.
