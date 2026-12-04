# ResilienceOps - Three-Phase SRE Resilience Benchmark

Generated: 2026-12-04T03:11:53.774403+00:00

## Test scenarios

1. **Baseline:** Full load without failure injection.
2. **Full Load + Chaos:** Same full-load workload while one frontend Pod is deliberately deleted.
3. **Full Recovery:** Same full-load workload after Kubernetes self-healing restores the frontend.

## Three-phase comparison

| Metric | Baseline | Full Load + Chaos | Full Recovery |
|---|---:|---:|---:|
| Total requests | 1349 | 1406 | 1399 |
| Throughput | 7.48 req/s | 7.80 req/s | 7.73 req/s |
| Average latency | 83.50 ms | 37.66 ms | 44.68 ms |
| p95 latency | 295.19 ms | 111.33 ms | 133.97 ms |
| p99 latency | 1186.11 ms | 346.41 ms | 526.02 ms |
| HTTP failure rate | 0.0000% | 0.0000% | 0.0000% |
| Check pass rate | 100.00% | 100.00% | 100.00% |
| Maximum VUs | 15 | 15 | 15 |
| Available replicas after | 2 | 2 | 2 |
| CPU cores after | 0.08279 | 0.08456 | 0.07593 |
| Memory bytes after | 32305152 | 38813696 | 19660800 |
| Container restarts delta | 0 | N/A (Pod replacement/reset) | 0 |
| Pod recovery duration | N/A | 12.605 s | Verified before load |
| Phase result | PASS | PASS | PASS |

## Recovery verification

- Injected Pod: `frontend-54b9f9678-lpppt`
- Recovery status: **PASS**
- Recovery duration: **12.605 seconds**
- HTTP status after recovery: `200`
- Desired replicas: `2`
- Ready replicas after recovery: `2`
- Automatic remediation: `False`
- Recovery mechanism: Kubernetes self-healing; controller observe-only

## SRE interpretation

- Compare baseline and chaos p95 latency to assess impact.
- Compare HTTP failure rate and check pass rate during chaos.
- Recovery duration measures time from Pod deletion request to full desired replica availability and HTTP health success.
- Full Recovery is a new full-load run after recovery; it tests whether service performance returns under load.
- CPU and memory are point-in-time Prometheus snapshots, not peaks.
- This experiment validates a local single-worker Kind lab, not production or multi-node high availability.
- The controller remains observe-only; Kubernetes performs the Pod self-healing.

## Phase exit statuses

- Baseline k6 exit status: `0`
- Load + Chaos k6 exit status: `0`
- Full Recovery k6 exit status: `0`

## Overall result

**BENCHMARK AND RECOVERY VERIFIED**

Review each phase's `report.md`, `k6.log`, and raw Prometheus snapshots before drawing performance conclusions.
