# ResilienceOps Benchmark Report

- Created: 2026-12-03T20:53:25.459413+00:00
- Environment: kind-sre-lab
- Profile: frontend-load
- Target: http://127.0.0.1:8080
- Notes: None

## HTTP performance (k6)

| Metric | Result |
|---|---:|
| Total requests | 1359.0000 |
| Throughput | 7.5197 req/s |
| Failed request rate | 0.0000 |
| Average latency | 74.7783 ms |
| Median latency | 23.3787 ms |
| p90 latency | 122.9932 ms |
| p95 latency | 232.3716 ms |
| p99 latency | 1382.0125 ms |
| Maximum latency | 1823.7954 ms |
| Check pass rate | 1.0000 |
| Maximum virtual users | 15.0000 |

## Infrastructure and SRE metrics

| Metric | Before | After | Delta |
|---|---:|---:|---:|
| frontend_desired_replicas | 2.0000 | 2.0000 | - |
| frontend_available_replicas | 2.0000 | 2.0000 | - |
| frontend_cpu_cores | 0.0013 | 0.0795 | - |
| frontend_memory_bytes | 19083264.0000 | 23191552.0000 | - |
| frontend_container_restarts | 0.0000 | 0.0000 | 0.0000 |
| controller_incidents_total | 1.0000 | 1.0000 | 0.0000 |
| controller_recoveries_total | 1.0000 | 1.0000 | 0.0000 |
| controller_recovery_timeouts_total | 0.0000 | 0.0000 | 0.0000 |
| controller_active_incidents | 0.0000 | 0.0000 | - |
| controller_remediation_attempts_total | 0.0000 | 0.0000 | 0.0000 |
| controller_eviction_requests_total | 0.0000 | 0.0000 | 0.0000 |
| controller_eviction_rejections_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_verifications_total | 1.0000 | 1.0000 | 0.0000 |
| controller_recovery_verification_failures_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_duration_sum | 10.9644 | 10.9644 | 0.0000 |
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
