# ResilienceOps - Three-Phase SRE Resilience Benchmark

Generated: 2026-12-04T05:54:34.642863+00:00

## Test scenarios

1. **Baseline:** Full load without failure injection.
2. **Full Load + Chaos:** Same full-load workload while one frontend Pod is deliberately deleted.
3. **Full Recovery:** Same full-load workload after Kubernetes self-healing restores the frontend.

## Three-phase comparison

| Metric | Baseline | Full Load + Chaos | Full Recovery |
|---|---:|---:|---:|
| Total requests | 989 | 926 | 995 |
| Throughput | 5.48 req/s | 5.12 req/s | 5.51 req/s |
| Average latency | 481.37 ms | 581.65 ms | 472.88 ms |
| p95 latency | 854.75 ms | 1456.09 ms | 878.81 ms |
| p99 latency | 1350.93 ms | 2336.29 ms | 1448.47 ms |
| HTTP failure rate | 0.0000% | 0.0000% | 0.0000% |
| Check pass rate | 100.00% | 100.00% | 100.00% |
| Maximum VUs | 15 | 15 | 15 |
| Available replicas after | 2 | 2 | 2 |
| CPU cores after | N/A | N/A | N/A |
| Memory bytes after | N/A | N/A | N/A |
| Container restarts delta | 0 | 0 | 0 |
| Pod recovery duration | N/A | 12.953 s | Verified before load |
| Phase result | PASS | PASS | PASS |

## Recovery verification

- Injected Pod: `frontend-6949654b5-dqmw6`
- Recovery status: **PASS**
- Recovery duration: **12.953 seconds**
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
- This experiment ran on Amazon EKS in ap-southeast-2 with two Ready worker nodes across two Availability Zones. It tested one frontend Pod deletion, not a full AZ outage or production-scale availability.
- The controller remains observe-only; Kubernetes performs the Pod self-healing.

## Phase exit statuses

- Baseline k6 exit status: `0`
- Load + Chaos k6 exit status: `0`
- Full Recovery k6 exit status: `0`

## Overall result

**BENCHMARK AND RECOVERY VERIFIED**

Review each phase's `report.md`, `k6.log`, and raw Prometheus snapshots before drawing performance conclusions.
