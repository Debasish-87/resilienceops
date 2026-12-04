# ResilienceOps — EKS Three-Phase Resilience Benchmark

**Result: PASS — all three load-test phases completed successfully.**

## 1. Environment

- Platform: Amazon EKS
- Cluster: `resilienceops-dev`
- AWS region: `ap-southeast-2` (Sydney)
- Kubernetes version: `v1.37.1-eks-9adbfea`
- Worker nodes: 2, both Ready, distributed across two Availability Zones
- Application namespace: `online-boutique`
- Frontend desired replicas: 2
- Observability: Prometheus, Grafana, kube-state-metrics
- Load generator: k6, maximum 15 virtual users, 3-minute test per phase
- Traffic path: local k6 runner through kubectl port-forward to the EKS frontend Service
- Controller mode: `AUTO_REMEDIATE=false` (observe-only)

## 2. Test scenarios and results

| Metric | Baseline | Load + Pod deletion | Post-recovery load |
|---|---:|---:|---:|
| Requests | 989 | 926 | 995 |
| Throughput (requests/sec) | 5.48 | 5.12 | 5.51 |
| Average latency (ms) | 481.37 | 581.65 | 472.88 |
| p95 latency (ms) | 854.75 | 1456.09 | 878.81 |
| p99 latency (ms) | 1350.93 | 2336.29 | 1448.47 |
| HTTP failure rate | 0.00% | 0.00% | 0.00% |
| Check pass rate | 100.00% | 100.00% | 100.00% |
| Maximum virtual users | 15 | 15 | 15 |

## 3. Controlled failure and recovery

- Deleted Pod: `frontend-6949654b5-dqmw6`
- Recovery result: **PASS**
- Recovery duration: **12.953 seconds**
- Health endpoint after recovery: HTTP `200`
- Desired replicas: 2
- Ready replicas after recovery: 2
- Automatic remediation: `False`
- Recovery mechanism: Kubernetes self-healing; controller observe-only

The controller remained in observe-only mode. Kubernetes Deployment/ReplicaSet reconciliation recreated the deleted frontend Pod.

## 4. Prometheus and controller observations

- Prometheus snapshots were captured before and after each phase.
- The runner reported 14 of 16 queried metrics available, with zero query errors.
- During the chaos phase, controller incident, recovery and recovery-verification counters each increased by one.
- Recovery timeout counter did not increase.
- Remediation attempts and eviction requests remained zero.
- Frontend container restart delta was zero.
- CPU and memory values were unavailable (`null`) in the collected benchmark JSON; no CPU/memory conclusion is drawn.

## 5. Performance interpretation

- p95 latency increased from 854.75 ms at baseline to 1456.09 ms during the controlled Pod deletion.
- After recovery, p95 latency was 878.81 ms, close to the baseline measurement.
- All three k6 console summaries reported zero failed HTTP requests and 100% successful HTTP 200 checks.
- Throughput varied slightly between phases; this is a short controlled benchmark, not a capacity limit or production SLO certification.

## 6. Test configuration and evidence

- Workload: `evidence/frontend-load.js`
- k6 logs: `baseline/k6.log`, `chaos/k6.log`, `recovery/k6.log`
- Machine-readable phase results: each phase's `benchmark.json` and `summary.json`
- Phase CSV and Markdown reports: each phase's `benchmark.csv` and `report.md`
- Prometheus before/after snapshots: each phase's `prometheus-before.json` and `prometheus-after.json`
- Recovery record: `chaos/recovery.json`
- Kubernetes and controller evidence: `evidence/`
- Full runner output: `run.log`

## 7. Scope and limitations

- This was an EKS test with two Ready worker nodes, not a local Kind benchmark.
- The experiment deleted one frontend Pod; it did not simulate a complete Availability Zone outage or node failure.
- Load was generated from the local workstation through a Kubernetes port-forward, not through a public production load balancer.
- The test used the Online Boutique frontend, not an AI/GPU inference workload.
- The results demonstrate Kubernetes workload recovery, observability and controlled chaos-testing practices; they do not establish production capacity or an AI inference SLO.

## 8. Final assessment

**PASS:** baseline, chaos and post-recovery load phases completed with k6 exit status 0. The controlled Pod deletion recovered in 12.953 seconds, the frontend returned to 2/2 Ready replicas, and the health endpoint returned HTTP 200. The controller remained observe-only throughout.

Generated from the raw benchmark JSON and recovery evidence in this directory.
