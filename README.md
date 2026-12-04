# ResilienceOps

A focused Kubernetes SRE reliability engineering learning project.

## Goal

Demonstrate how Kubernetes SRE workflows observe application degradation,
record incidents, design safe remediation, verify recovery and export reliability metrics.

## Core capabilities

- Kubernetes health checks, Deployment, HPA and PDB.
- Python reliability controller with incident state and audit logs.
- Opt-in guarded remediation through Kubernetes Eviction API.
- Recovery verification using Deployment readiness and HTTP health.
- Prometheus metrics and Grafana visualization.
- SLI, SLO, error budget concepts and incident runbooks.
- Local Kind Pod recovery experiment and controller unit tests.

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Repository

- `infrastructure/terraform`: AWS infrastructure definitions; no deployment.
- `kubernetes/`: Kubernetes and observability manifests.
- `controller/`: Python controller and unit tests.
- `tests/chaos/`: local experiments and remediation preflight.
- `tests/verify-project.sh`: consolidated validation.
- `docs/`: architecture, SLO, runbooks, final status and demo guide.

## Validate

```bash
bash tests/verify-project.sh
```

## Remediation safety

- AUTO_REMEDIATE defaults to false.
- Only the configured frontend Deployment is in scope.
- Only Running, NotReady, non-terminating Pods are eligible.
- One remediation attempt is allowed per incident.
- Eviction uses Kubernetes Eviction API and respects the PDB.
- Controller has no direct Pod DELETE permission.
- Recovery requires Deployment availability and successful HTTP health.
- Live remediation testing requires explicit approval.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [SLO and error budget](docs/SLO-ERROR-BUDGET.md)
- [Final demonstration](docs/FINAL-DEMO.md)
- [Final status](docs/FINAL-STATUS.md)
- [Runbooks](docs/runbooks/)

## Recorded AWS EKS resilience benchmark

In addition to the local Kind experiments described above, this repository
contains evidence from a real, temporary Amazon EKS benchmark executed on
04 December 2026.

### Test methodology

Three phases were executed against the Online Boutique frontend:

1. **Baseline:** Load test without chaos injection.
2. **Chaos:** Load test while exactly one frontend Pod was deliberately deleted.
3. **Recovery:** Full-load validation after Kubernetes recreated the Pod.

The benchmark used k6 for load generation and Prometheus for observability.
The resilience controller remained in observe-only mode
(`AUTO_REMEDIATE=false`). Kubernetes Deployment/ReplicaSet self-healing,
not controller-triggered eviction, restored the frontend replica.

### Measured results

| Metric | Baseline | Pod deletion under load | Post-recovery |
|---|---:|---:|---:|
| Requests | 989 | 926 | 995 |
| Throughput (req/s) | 5.476 | 5.120 | 5.509 |
| Average latency (ms) | 481.37 | 581.65 | 472.88 |
| p95 latency (ms) | 854.75 | 1456.09 | 878.81 |
| p99 latency (ms) | 1350.93 | 2336.29 | 1448.47 |
| HTTP failure rate | 0% | 0% | 0% |
| Check pass rate | 100% | 100% | 100% |

Recorded Pod recovery duration: **12.953 seconds**.
The service returned HTTP 200 after recovery and the frontend Deployment
returned to 2/2 Ready replicas.

### Report and evidence

The complete benchmark evidence and generated report are stored at:

- `artifacts/benchmarks/resilience-20261204T054228Z/FINAL-REPORT.md`
- `artifacts/benchmarks/resilience-20261204T054228Z/python-report/ResilienceOps-Benchmark-Report.pdf`
- `artifacts/benchmarks/resilience-20261204T054228Z/python-report/`
- `artifacts/benchmarks/resilience-20261204T054228Z.zip`

The evidence directory includes phase-specific k6 output, benchmark JSON/CSV,
Prometheus snapshots, recovery data, Kubernetes configuration snapshots,
and a SHA-256 manifest.

### Interpretation and scope

Pod deletion caused p95 latency to rise by approximately 70.4% versus baseline,
while the measured HTTP failure rate remained 0% in all three phases.
Post-recovery throughput and average latency returned close to baseline.

This experiment validates recovery from **one frontend Pod deletion under
load**. It does not establish full Availability Zone failure tolerance,
node-failure tolerance, public load-balancer resilience, or GPU inference
resilience. Although the temporary EKS environment used worker nodes across
two Availability Zones, no AZ outage was injected. CPU and memory results
were not available in the benchmark dataset and are not claimed here.

The temporary AWS infrastructure used for this benchmark was destroyed
after evidence collection. The benchmark artifacts and local Terraform
state backups were retained.

## Supporting Results: Local Kind Benchmark

A separate three-phase benchmark was run on the local `kind-sre-lab`
single-worker Kubernetes cluster on 04 December 2026.

The test used k6 for load generation and Prometheus for observability.
One frontend Pod was deleted during the chaos phase. Kubernetes
self-healing restored the desired replicas while the resilience
controller remained in observe-only mode (`AUTO_REMEDIATE=false`).

| Metric | Baseline | Pod deletion under load | Post-recovery |
|---|---:|---:|---:|
| Requests | 1,349 | 1,406 | 1,399 |
| Throughput (req/s) | 7.48 | 7.80 | 7.73 |
| p95 latency (ms) | 295.19 | 111.33 | 133.97 |
| HTTP failure rate | 0% | 0% | 0% |
| Check pass rate | 100% | 100% | 100% |

Recorded end-to-end Pod recovery duration: **12.605 seconds**.
The frontend returned HTTP 200 and recovered to 2/2 Ready replicas.

This local experiment is supporting development evidence, not a
multi-node or multi-AZ availability test. Its performance results
must not be directly compared with the AWS EKS benchmark because
the environments and test conditions differ.

Evidence:
- `artifacts/benchmarks/resilience-20261204T025857Z/resilience-comparison.md`
- `artifacts/benchmarks/resilience-20261204T025857Z/chaos/recovery.json`
- `artifacts/benchmarks/resilience-20261204T025857Z/`

## Limitations

The local Kind environment is a single-worker development lab and does
not provide real multi-node or multi-AZ availability.

The AWS EKS benchmark used worker nodes across two Availability Zones,
but only one frontend Pod deletion was injected. It did not test a
node failure, complete Availability Zone outage, public load-balancer
resilience, or GPU inference workload.

The resilience controller remained in observe-only mode during the
recorded benchmarks. Prometheus storage is ephemeral. Local CPU and
memory values are point-in-time measurements, not resource peaks.
AWS benchmark CPU and memory results were unavailable and are not claimed.

This is a learning and portfolio project, not production-certified software.

Do not run `terraform apply` or create AWS resources without explicit
authorization.
