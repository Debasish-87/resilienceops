# ResilienceOps Benchmark Report

- Created: 2026-12-04T03:02:00.587573+00:00
- Environment: kind-sre-lab
- Profile: frontend-load
- Target: http://127.0.0.1:8080
- Notes: baseline

## HTTP performance (k6)

| Metric | Result |
|---|---:|
| Total requests | 1349.0000 |
| Throughput | 7.4839 req/s |
| Failed request rate | 0.0000 |
| Average latency | 83.5009 ms |
| Median latency | 24.7282 ms |
| p90 latency | 188.2730 ms |
| p95 latency | 295.1879 ms |
| p99 latency | 1186.1084 ms |
| Maximum latency | 2752.4800 ms |
| Check pass rate | 1.0000 |
| Maximum virtual users | 15.0000 |

## Infrastructure and SRE metrics

| Metric | Before | After | Delta |
|---|---:|---:|---:|
| frontend_desired_replicas | 2.0000 | 2.0000 | - |
| frontend_available_replicas | 2.0000 | 2.0000 | - |
| frontend_cpu_cores | 0.0005 | 0.0828 | - |
| frontend_memory_bytes | 26763264.0000 | 32305152.0000 | - |
| frontend_container_restarts | 2.0000 | 2.0000 | 0.0000 |
| controller_incidents_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recoveries_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_timeouts_total | 0.0000 | 0.0000 | 0.0000 |
| controller_active_incidents | 0.0000 | 0.0000 | - |
| controller_remediation_attempts_total | 0.0000 | 0.0000 | 0.0000 |
| controller_eviction_requests_total | 0.0000 | 0.0000 | 0.0000 |
| controller_eviction_rejections_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_verifications_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_verification_failures_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_duration_sum | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_duration_count | 0.0000 | 0.0000 | 0.0000 |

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
