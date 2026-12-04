# ResilienceOps Benchmark Report

- Created: 2026-12-04T03:05:02.238622+00:00
- Environment: kind-sre-lab
- Profile: frontend-load
- Target: http://127.0.0.1:8080
- Notes: Full load with controlled frontend Pod deletion

## HTTP performance (k6)

| Metric | Result |
|---|---:|
| Total requests | 1406.0000 |
| Throughput | 7.7994 req/s |
| Failed request rate | 0.0000 |
| Average latency | 37.6615 ms |
| Median latency | 19.1795 ms |
| p90 latency | 86.4923 ms |
| p95 latency | 111.3266 ms |
| p99 latency | 346.4096 ms |
| Maximum latency | 550.2649 ms |
| Check pass rate | 1.0000 |
| Maximum virtual users | 15.0000 |

## Infrastructure and SRE metrics

| Metric | Before | After | Delta |
|---|---:|---:|---:|
| frontend_desired_replicas | 2.0000 | 2.0000 | - |
| frontend_available_replicas | 2.0000 | 2.0000 | - |
| frontend_cpu_cores | 0.0824 | 0.0846 | - |
| frontend_memory_bytes | 32305152.0000 | 38813696.0000 | - |
| frontend_container_restarts | 2.0000 | 1.0000 | -1.0000 |
| controller_incidents_total | 0.0000 | 1.0000 | 1.0000 |
| controller_recoveries_total | 0.0000 | 1.0000 | 1.0000 |
| controller_recovery_timeouts_total | 0.0000 | 0.0000 | 0.0000 |
| controller_active_incidents | 0.0000 | 0.0000 | - |
| controller_remediation_attempts_total | 0.0000 | 0.0000 | 0.0000 |
| controller_eviction_requests_total | 0.0000 | 0.0000 | 0.0000 |
| controller_eviction_rejections_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_verifications_total | 0.0000 | 1.0000 | 1.0000 |
| controller_recovery_verification_failures_total | 0.0000 | 0.0000 | 0.0000 |
| controller_recovery_duration_sum | 0.0000 | 11.7575 | 11.7575 |
| controller_recovery_duration_count | 0.0000 | 1.0000 | 1.0000 |

## Recovery duration

Average during run: 11.7575 s

## Interpretation

- HTTP performance values come from k6.
- Infrastructure and controller values come from Prometheus.
- Counter deltas are calculated from before/after snapshots.
- CPU and memory are point-in-time measurements, not peak values.
- N/A means the metric was unavailable, not zero.
- Counter resets can affect deltas if a monitored Pod restarts.
- Compare runs only when workload and environment are equivalent.

Raw inputs: `summary.json`, `prometheus-before.json`, `prometheus-after.json`.
