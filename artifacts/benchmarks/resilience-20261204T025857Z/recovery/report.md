# ResilienceOps Benchmark Report

- Created: 2026-12-04T03:08:04.356216+00:00
- Environment: kind-sre-lab
- Profile: frontend-load
- Target: http://127.0.0.1:8080
- Notes: recovery

## HTTP performance (k6)

| Metric | Result |
|---|---:|
| Total requests | 1399.0000 |
| Throughput | 7.7325 req/s |
| Failed request rate | 0.0000 |
| Average latency | 44.6776 ms |
| Median latency | 19.6107 ms |
| p90 latency | 90.4839 ms |
| p95 latency | 133.9697 ms |
| p99 latency | 526.0219 ms |
| Maximum latency | 1082.1887 ms |
| Check pass rate | 1.0000 |
| Maximum virtual users | 15.0000 |

## Infrastructure and SRE metrics

| Metric | Before | After | Delta |
|---|---:|---:|---:|
| frontend_desired_replicas | 2.0000 | 2.0000 | - |
| frontend_available_replicas | 2.0000 | 2.0000 | - |
| frontend_cpu_cores | 0.0842 | 0.0759 | - |
| frontend_memory_bytes | 38813696.0000 | 19660800.0000 | - |
| frontend_container_restarts | 1.0000 | 1.0000 | 0.0000 |
| controller_incidents_total | 1.0000 | 1.0000 | 0.0000 |
| controller_recoveries_total | 1.0000 | 1.0000 | 0.0000 |
| controller_recovery_timeouts_total | 0.0000 | 0.0000 | 0.0000 |
| controller_active_incidents | 0.0000 | 0.0000 | - |
| controller_remediation_attempts_total | 0.0000 | 0.0000 | 0.0000 |
| controller_eviction_requests_total | 0.0000 | 0.0000 | 0.0000 |
| controller_eviction_rejections_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_verifications_total | 1.0000 | 1.0000 | 0.0000 |
| controller_recovery_verification_failures_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_duration_sum | 11.7575 | 11.7575 | 0.0000 |
| controller_recovery_duration_count | 1.0000 | 1.0000 | 0.0000 |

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
