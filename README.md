# ResilienceOps - Distributed Systems Reliability & Autonomous Recovery Platform

**A Kubernetes SRE project for observing degradation, tracking incidents, guarding remediation and verifying recovery, with committed benchmark evidence from Kind and Amazon EKS.**

[![ResilienceOps CI](https://github.com/Debasish-87/resilienceops/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Debasish-87/resilienceops/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-Kind%20%7C%20EKS-326CE5?logo=kubernetes&logoColor=white)
![Terraform >= 1.9](https://img.shields.io/badge/Terraform-%3E%3D1.9-844FBA?logo=terraform&logoColor=white)
![Prometheus 3.5.0](https://img.shields.io/badge/Prometheus-3.5.0-E6522C?logo=prometheus&logoColor=white)
![Grafana 11.5.2](https://img.shields.io/badge/Grafana-11.5.2-F46800?logo=grafana&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-containers-2496ED?logo=docker&logoColor=white)

ResilienceOps watches the `frontend` Deployment of the [Online Boutique](https://github.com/GoogleCloudPlatform/microservices-demo) demo application. A small Python controller records incidents, can optionally request a single PodDisruptionBudget-aware eviction, and marks an incident recovered only after both Deployment availability and an HTTP health check pass. Prometheus and Grafana provide visibility, Terraform defines the AWS environment, and k6 drives a three-phase Pod-deletion experiment.

> **Scope:** this is a learning and portfolio project. It is not production-certified software.

### Headline result (temporary Amazon EKS cluster, 04 December 2026)

| Question | Recorded answer |
|---|---|
| Did Kubernetes replace a deleted frontend Pod? | Yes. 2/2 replicas Ready again after **12.953 s**, health endpoint HTTP 200 |
| Failed requests during the deletion phase? | **0 of 926** |
| p95 latency during the deletion phase vs baseline | 854.75 ms → 1456.09 ms (**+70.4%**) |
| Did the controller remediate anything? | No. It ran observe-only (`AUTO_REMEDIATE=false`) |

> **Read this with the numbers:** load reached the cluster through `kubectl port-forward`, which pins all traffic to **one** Pod. The deleted Pod was not the one serving requests, so the 0% failure rate does **not** demonstrate failover. See [What the results prove](#what-the-results-prove).

## Table of contents

- [Problem statement](#problem-statement)
- [Objectives](#objectives)
- [Capabilities and status](#capabilities-and-status)
- [Architecture](#architecture)
- [Repository layout](#repository-layout)
- [Components](#components)
- [Resilience controller](#resilience-controller)
- [Remediation safety model](#remediation-safety-model)
- [Health checks, autoscaling and disruption budget](#health-checks-autoscaling-and-disruption-budget)
- [Observability](#observability)
- [SLI, SLO, SLA and error budget](#sli-slo-sla-and-error-budget)
- [Getting started on Kind](#getting-started-on-kind)
- [AWS infrastructure](#aws-infrastructure)
- [Chaos benchmark methodology](#chaos-benchmark-methodology)
- [AWS EKS results](#aws-eks-results)
- [Local Kind results](#local-kind-results)
- [What the results prove](#what-the-results-prove)
- [Charts and screenshots](#charts-and-screenshots)
- [Evidence and reports](#evidence-and-reports)
- [CI and testing](#ci-and-testing)
- [Security and operational safeguards](#security-and-operational-safeguards)
- [Known limitations and trade-offs](#known-limitations-and-trade-offs)
- [Roadmap](#roadmap)
- [Engineering skills demonstrated](#engineering-skills-demonstrated)
- [Contributing](#contributing)
- [Author](#author)
- [Summary](#summary)

## Problem statement

Kubernetes restores missing replicas on its own, but a reconciled Deployment does not answer the operational questions that follow a failure:

- When did the degradation start, and how long did it last?
- Is the service answering requests again, or are the Pods merely Ready?
- If automation is allowed to act, what stops it from making things worse?
- What evidence supports the claim that the system recovered?

ResilienceOps is a deliberately small implementation of that loop around one workload, built to be read, tested and criticised.

## Objectives

1. Detect when the target Deployment has fewer available replicas than desired.
2. Persist incident state so a controller restart does not lose the active incident.
3. Keep automated action off by default, narrow in scope and rate-limited.
4. Verify recovery from two signals: replica availability and HTTP health.
5. Export reliability metrics to Prometheus.
6. Measure behaviour under load with a repeatable experiment and keep the raw results.

## Capabilities and status

| Capability | Status |
|---|---|
| Incident detection, lifecycle tracking, JSON audit events | Implemented, unit-tested, exercised in both benchmarks |
| Incident state persisted in a ConfigMap | Implemented, unit-tested |
| HTTP recovery verification | Implemented, unit-tested, exercised in both benchmarks |
| Guarded remediation through the Eviction API | Implemented, **unit-tested only**; no live eviction has been run |
| Controller Prometheus metrics (10 series families) | Implemented, scraped during the EKS run |
| Prometheus alert rules (3) | Defined; no Alertmanager, no notification routing |
| Grafana dashboard | Provisioned, Kubernetes state panels only |
| HPA and PDB for `frontend` | Manifests defined; application on EKS is not shown in the committed evidence |
| Terraform for VPC, IAM, EKS, ECR | Defined; used for a temporary benchmark environment that has since been destroyed |
| SLO and error budget | Documented target; no recording rules or burn-rate alerts |

## Architecture

### Runtime view

```mermaid
flowchart TB
    subgraph WS["Operator workstation"]
        K6["k6 load generator<br/>(Docker, max 15 VUs)"]
        PF["kubectl port-forward"]
        K6 --> PF
    end

    subgraph CL["Kubernetes cluster (Kind or EKS)"]
        API["Kubernetes API server"]

        subgraph OB["namespace: online-boutique"]
            DEP["frontend Deployment"]
            RS["ReplicaSet"]
            P1["frontend Pod A"]
            P2["frontend Pod B"]
            SVC["frontend Service (ClusterIP)"]
            BE["Online Boutique backends"]
            HPA["HPA: 2 to 4 replicas, 70% CPU"]
            PDB["PDB: minAvailable 1"]
        end

        subgraph SP["namespace: sre-platform"]
            CTRL["ResilienceOps controller<br/>1 replica"]
            CM[("ConfigMap<br/>incident state")]
        end

        subgraph SO["namespace: sre-observability"]
            KSM["kube-state-metrics"]
            PROM["Prometheus"]
            GRAF["Grafana"]
        end
    end

    PF -->|"tunnel via API server"| API
    API -->|"to ONE selected Pod"| P1
    DEP --> RS
    RS --> P1
    RS --> P2
    SVC --> P1
    SVC --> P2
    P1 --> BE
    P2 --> BE
    HPA -.->|"scales"| DEP
    PDB -.->|"limits evictions"| P1
    PDB -.->|"limits evictions"| P2

    CTRL -->|"watch Deployment, list Pods"| API
    CTRL -.->|"optional eviction, off by default"| API
    CTRL -->|"read and write via API"| CM
    CTRL -->|"GET /_healthz"| SVC

    PROM -->|"scrape :8000"| CTRL
    PROM -->|"scrape :8080"| KSM
    KSM -->|"list and watch"| API
    GRAF -->|"PromQL"| PROM
```

The diagram shows the benchmark traffic path. There is no end-user path in this project: the EKS overlay deletes the `frontend-external` LoadBalancer Service.

Responsibilities are kept separate:

| Actor | What it does | Active during the recorded benchmarks |
|---|---|---|
| Deployment and ReplicaSet controllers | Recreate missing Pods (self-healing) | Yes. This is what restored the replica |
| ResilienceOps: observation | Detect, record, verify, export metrics | Yes |
| ResilienceOps: remediation | Request one eviction of an unhealthy Pod | **No.** `AUTO_REMEDIATE=false` |

### AWS EKS infrastructure (Terraform)

```mermaid
flowchart TB
    IGW["Internet Gateway"]
    subgraph VPC["VPC 10.20.0.0/16"]
        subgraph AZ1["Availability Zone 1"]
            PUB1["public subnet 10.20.0.0/24<br/>NAT Gateway (default: only one)"]
            PRI1["private subnet 10.20.10.0/24<br/>worker node(s)"]
        end
        subgraph AZ2["Availability Zone 2"]
            PUB2["public subnet 10.20.1.0/24"]
            PRI2["private subnet 10.20.11.0/24<br/>worker node(s)"]
        end
    end
    EKS["EKS control plane<br/>private + CIDR-restricted public endpoint"]
    ECR["ECR repository<br/>scan on push"]

    IGW --- PUB1
    IGW --- PUB2
    PRI1 -->|"egress"| PUB1
    PRI2 -->|"egress"| PUB1
    EKS --- PRI1
    EKS --- PRI2
    PRI1 -.->|"image pull"| ECR
    PRI2 -.->|"image pull"| ECR
```

The node group spans both private subnets with a desired size of 2 (minimum 2, maximum 4, default type `t3.medium`). With the default `nat_gateway_count = 1`, outbound traffic from both zones depends on one zone.

## Repository layout

```text
resilienceops/
├── .github/workflows/ci.yml        # Terraform, unit test and YAML checks
├── controller/
│   ├── app/
│   │   ├── main.py                 # Watch loop, incident lifecycle, remediation
│   │   └── metrics.py              # Prometheus metric definitions
│   ├── tests/                      # 33 unit tests
│   ├── Dockerfile                  # python:3.12-slim, non-root
│   └── requirements.txt
├── kubernetes/
│   ├── namespaces.yaml
│   ├── autoscaling/                # frontend HPA and PDB
│   ├── rbac/                       # Controller roles and bindings
│   ├── resources/                  # Controller Deployment, Service, LimitRange
│   ├── policies/                   # ResourceQuota for sre-platform
│   ├── observability/
│   │   ├── prometheus/             # Scrape config and alert rules
│   │   ├── grafana/                # Datasource, dashboard, secret example
│   │   ├── kube-state-metrics/
│   │   └── metrics-server/
│   └── overlays/eks/online-boutique/  # Kustomize overlay with ECR images
├── infrastructure/
│   ├── kind/kind-config.yaml       # 1 control-plane, 1 worker
│   └── terraform/                  # Root module + vpc/, iam/, eks/, ecr.tf
├── docker/                         # currencyservice and paymentservice Dockerfiles
├── tests/
│   ├── load/                       # k6 smoke and load profiles
│   ├── chaos/                      # Pod recovery test, remediation preflight
│   ├── benchmark/                  # Benchmark runners, collector, comparator
│   └── verify-project.sh           # Local validation entry point
├── scripts/generate_benchmark_report.py  # Charts and PDF from EKS results
├── docs/                           # Architecture, SLO, demo, status, runbooks
├── artifacts/benchmarks/
│   ├── Local-test-result/          # Early single-phase Kind run
│   ├── resilience-20261204T025857Z/  # Three-phase Kind run
│   └── resilience-20261204T054228Z/  # Three-phase EKS run, charts, PDF
└── README.md
```

## Components

| Component | Source | Notes |
|---|---|---|
| Controller | [`controller/app/main.py`](controller/app/main.py) | Single-file reconciliation and incident logic |
| Metrics | [`controller/app/metrics.py`](controller/app/metrics.py) | Private registry, served on port 8000 |
| Controller workload | [`controller-deployment.yaml`](kubernetes/resources/controller-deployment.yaml) | Non-root, read-only root filesystem, all capabilities dropped |
| RBAC | [`kubernetes/rbac/`](kubernetes/rbac/) | Namespaced Roles for workload access and incident state |
| Autoscaling and disruption | [`kubernetes/autoscaling/`](kubernetes/autoscaling/) | HPA and PDB for `frontend` |
| EKS workload overlay | [`overlays/eks/online-boutique/`](kubernetes/overlays/eks/online-boutique/) | Rewrites image names to ECR, removes the public Service |
| Observability | [`kubernetes/observability/`](kubernetes/observability/) | Prometheus, Grafana, kube-state-metrics, metrics-server |
| Infrastructure | [`infrastructure/terraform/`](infrastructure/terraform/) | VPC, IAM, EKS, managed node group, add-ons, ECR |
| Load and chaos | [`tests/`](tests/) | k6 profiles, chaos and benchmark scripts |

## Resilience controller

### Incident lifecycle

```mermaid
flowchart TB
    OBS["Observe Deployment<br/>watch events + periodic re-list"] --> Q1{"available >= desired?"}
    Q1 -->|"no"| NEW["Open or update incident<br/>persist to ConfigMap"]
    NEW --> Q2{"AUTO_REMEDIATE = true?"}
    Q2 -->|"no (default)"| TO["Check recovery timeout (120 s)"]
    Q2 -->|"yes"| Q3{"Eligible Pod and<br/>attempt unused?"}
    Q3 -->|"no"| TO
    Q3 -->|"yes"| EV["Claim attempt, then request<br/>one eviction"]
    EV --> TO
    TO --> OBS
    Q1 -->|"yes"| Q4{"Incident active?"}
    Q4 -->|"no"| OBS
    Q4 -->|"yes"| HC{"GET /_healthz returns 2xx?"}
    HC -->|"no"| PEND["Stay open: verification pending"]
    PEND --> OBS
    HC -->|"yes"| REC["Record RECOVERED + duration<br/>clear incident"]
    REC --> OBS
```

Behaviour worth knowing:

- A Deployment scaled to zero is treated as healthy.
- Deleting the Deployment closes an active incident as `ABORTED`.
- Repeated identical degraded states are logged once.
- A `recovery_timeout` event is emitted once per incident; the incident stays open.
- History is capped at 100 records.
- Because health is defined as `available >= desired`, an HPA scale-up or a rollout can also open an incident.

### Configuration

| Variable | Default | Purpose |
|---|---|---|
| `TARGET_NAMESPACE` | `online-boutique` | Namespace of the watched workload |
| `TARGET_DEPLOYMENT` | `frontend` | The single watched Deployment |
| `AUTO_REMEDIATE` | `false` | Enables eviction |
| `WATCH_TIMEOUT_SECONDS` | `5` | Watch window before re-listing |
| `RECOVERY_TIMEOUT_SECONDS` | `120` | Threshold for the timeout event |
| `HTTP_HEALTH_CHECK_ENABLED` | `true` | Require HTTP success before declaring recovery |
| `FRONTEND_HEALTH_URL` | `http://frontend.online-boutique.svc.cluster.local/_healthz` | Health endpoint |
| `HTTP_HEALTH_TIMEOUT_SECONDS` | `3` | Health request timeout |
| `STATE_NAMESPACE` / `STATE_CONFIGMAP` | `sre-platform` / `resilienceops-incident-state` | State storage |
| `METRICS_PORT` | `8000` | Metrics listener |

### Exported metrics

| Metric | Type |
|---|---|
| `resilienceops_incidents_total` | Counter |
| `resilienceops_recoveries_total` | Counter |
| `resilienceops_recovery_duration_seconds` | Histogram |
| `resilienceops_active_incidents` | Gauge |
| `resilienceops_recovery_timeouts_total` | Counter |
| `resilienceops_remediation_attempts_total` | Counter |
| `resilienceops_eviction_requests_total` | Counter |
| `resilienceops_eviction_rejections_total` | Counter |
| `resilienceops_recovery_verifications_total` | Counter |
| `resilienceops_recovery_verification_failures_total` | Counter |

Counters live in process memory and reset when the controller restarts. Incident state and history survive in the ConfigMap.

## Remediation safety model

| Guardrail | How it is enforced |
|---|---|
| Off by default | `AUTO_REMEDIATE=false` in code and manifest; checked by [`verify-project.sh`](tests/verify-project.sh) |
| One workload | Only the configured Deployment is watched |
| Narrow eligibility | Pod must match the selector, be `Running`, not Ready and not terminating |
| One attempt per incident | Claim is written to the ConfigMap **before** the eviction call |
| Disruption budget respected | Uses the `pods/eviction` subresource; a rejection is recorded and not retried |
| No direct deletion | The controller Role grants no `delete` verb on Pods |
| Recovery is verified | An accepted eviction is not treated as recovery |

> **Known safety gap: do not enable remediation outside a throwaway lab.** There is no minimum unhealthy duration. Remediation runs on the first degraded observation, and a replacement Pod that is `Running` but still inside its readiness delay is eligible. A mocked reproduction of that state results in an eviction request for the starting Pod. `minAvailable: 1` would not necessarily block it while another replica is healthy.

The controller Role also grants `patch` on Deployments and ReplicaSets and read access to Events, which the current code does not use.

[`tests/chaos/frontend-remediation.sh`](tests/chaos/frontend-remediation.sh) is a **preflight check only**. It does not create an unhealthy Pod or call the Eviction API. See the [remediation runbook](docs/runbooks/controller-remediation.md).

## Health checks, autoscaling and disruption budget

| Mechanism | Configuration | Role |
|---|---|---|
| Readiness probe | `GET /_healthz:8080`, initial delay 10 s | Keeps an unready Pod out of Service endpoints |
| Liveness probe | `GET /_healthz:8080`, initial delay 10 s | Restarts a hung container |
| HPA | 2 to 4 replicas, 70% CPU; stabilisation 30 s up, 120 s down | Needs metrics-server |
| PDB | `minAvailable: 1` | Limits **voluntary** disruption through the Eviction API |
| ResourceQuota and LimitRange | `sre-platform` namespace | Bounds platform resource use |

Two details matter when reading the benchmarks:

- The experiment uses `kubectl delete pod`, which **bypasses the PDB**. The PDB was not tested.
- The 10 s readiness delay is a structural floor under the roughly 12 to 13 s recovery times.

The controller Deployment itself has no readiness or liveness probe.

## Observability

- **Prometheus** (`v3.5.0`) scrapes three jobs every 15 s: itself, kube-state-metrics and the controller. Retention is 24 h on an `emptyDir`, so data is lost with the Pod.
- **Grafana** (`11.5.2`) is provisioned with the Prometheus datasource and one dashboard, *ResilienceOps - Kubernetes Overview*: targets up, available replicas, desired replicas, Pods by phase. It has **no panels for the `resilienceops_*` metrics** yet.
- **Audit events** are JSON lines on the controller's stdout.

| Alert | Condition | Severity |
|---|---|---|
| `DeploymentUnavailable` | Desired exceeds available for 2 min | critical |
| `PodCrashLooping` | More than 3 restarts in 5 min, sustained 1 min | warning |
| `HPAAtMaximumReplicas` | Current replicas at maximum for 5 min | warning |

A 13 s recovery is far shorter than the 2 min `DeploymentUnavailable` window, so that alert is not expected to fire for this experiment. Alerts are visible in Prometheus only.

The committed scrape configuration has **no cAdvisor or kubelet job**, so it cannot supply the CPU and memory queries used by the benchmark collector. Those values are `null` in the EKS results. The Kind results do contain values, which indicates the local Prometheus configuration differed from the committed one.

Runbooks: [deployment unavailable](docs/runbooks/deployment-unavailable.md) · [container restart spike](docs/runbooks/container-restart-spike.md) · [HPA saturation](docs/runbooks/hpa-saturation.md) · [controller remediation](docs/runbooks/controller-remediation.md)

## SLI, SLO, SLA and error budget

| Term | Definition used here |
|---|---|
| **SLI** | Successful eligible requests ÷ total eligible requests |
| **SLO** | Project target of 99.9% request success over a rolling 30 days |
| **SLA** | A contractual commitment to customers. This project has none |
| **Error budget** | 1 − SLO = 0.1%; for 5,000,000 eligible requests, 5,000 may fail |

The 99.9% figure is a **target, not a measurement**. A few thousand requests over a few minutes cannot validate a 30-day objective, and no SLO recording rules or burn-rate alerts are implemented. Pod readiness alone is not an availability SLI; it must come from request telemetry. Details: [SLO and error budget](docs/SLO-ERROR-BUDGET.md).

## Getting started on Kind

### Prerequisites

Linux with Docker, [Kind](https://kind.sigs.k8s.io/), `kubectl`, Python 3.12, `curl` and Git.

### Validate the code (no cluster needed)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r controller/requirements.txt PyYAML
bash tests/verify-project.sh
```

### Deploy the lab

The repository has no single bootstrap script, and no Kind-ready copy of Online Boutique: the vendored manifests use placeholder image names for the EKS overlay. Use the upstream release manifest for the application (its version is not pinned by this project).

```bash
# 1. Cluster and namespaces (context becomes kind-sre-lab)
kind create cluster --name sre-lab --config infrastructure/kind/kind-config.yaml
kubectl apply -f kubernetes/namespaces.yaml

# 2. Application, without its built-in load generator
git clone --depth 1 https://github.com/GoogleCloudPlatform/microservices-demo ../microservices-demo
kubectl apply -n online-boutique -f ../microservices-demo/release/kubernetes-manifests.yaml
kubectl delete deployment loadgenerator -n online-boutique

# 3. metrics-server, HPA and PDB
kubectl apply -f kubernetes/observability/metrics-server/components.yaml
# Kind only: kubelet certificates are self-signed. Never use this flag on a real cluster.
kubectl patch deployment metrics-server -n kube-system --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
kubectl apply -f kubernetes/autoscaling/

# 4. Observability (supply your own Grafana password)
read -rs -p "Grafana admin password: " GRAFANA_PASSWORD; echo
kubectl create secret generic grafana-admin -n sre-observability \
  --from-literal=admin-password="$GRAFANA_PASSWORD"
kubectl apply -f kubernetes/observability/kube-state-metrics/
kubectl apply -f kubernetes/observability/prometheus/
kubectl apply -f kubernetes/observability/grafana/

# 5. Controller, using a locally built image
docker build -t resilienceops-controller:local controller/
kind load docker-image resilienceops-controller:local --name sre-lab
kubectl apply -f kubernetes/rbac/ -f kubernetes/resources/ -f kubernetes/policies/
kubectl set image deployment/resilience-controller \
  controller=resilienceops-controller:local -n sre-platform

# 6. Check
kubectl rollout status deployment/frontend -n online-boutique
kubectl rollout status deployment/resilience-controller -n sre-platform
kubectl logs deployment/resilience-controller -n sre-platform --tail=20
```

### Open the dashboards

```bash
kubectl port-forward -n sre-observability svc/grafana 3000:3000      # http://localhost:3000
kubectl port-forward -n sre-observability svc/prometheus 9090:9090   # http://localhost:9090
```

Stop the Prometheus port-forward before running a benchmark; the runners need ports 8080 and 9090 free.

### Run experiments

```bash
# Delete one frontend Pod and time Kubernetes self-healing
bash tests/chaos/frontend-pod-recovery.sh

# Load test without fault injection
PROFILE=frontend-smoke bash tests/benchmark/run-benchmark.sh

# Three-phase resilience benchmark
bash tests/benchmark/run-resilience-benchmark.sh
```

Clean up with `kind delete cluster --name sre-lab`. A walkthrough is in the [demo guide](docs/FINAL-DEMO.md).

## AWS infrastructure

> **Terraform deployment creates billable resources. It requires your own configuration and explicit authorization.** The temporary benchmark infrastructure has been destroyed; nothing in this repository should be assumed to be running.

Static checks that create nothing:

```bash
cd infrastructure/terraform
terraform fmt -check -recursive
terraform init -backend=false -input=false
terraform validate
```

Before any real deployment:

- Set `kubernetes_version` and `endpoint_public_access_cidrs`; neither has a default.
- Set `aws_region`. The default is `ap-south-1`, while the benchmark ran in `ap-southeast-2`.
- Replace the account-specific ECR image references in the overlay and controller manifest.
- Build and push images for every service. Only the `currencyservice` and `paymentservice` Dockerfiles are kept here; application source comes from upstream.
- Configure a state backend. None is defined, so state is local.

## Chaos benchmark methodology

Each run executes the same k6 profile three times.

| Phase | Action |
|---|---|
| 1. Baseline | Load, no fault |
| 2. Chaos | Same load; one frontend Pod deleted 15 s after k6 starts |
| 3. Recovery | Same load again, after health is confirmed |

**Load profile** ([`frontend-load.js`](tests/load/frontend-load.js)): `GET /` with 1 s think time; ramp to 5 virtual users (30 s), 10 (1 min), 15 (1 min), then ramp down (30 s). Thresholds: failure rate below 1%, p95 below 2000 ms. All six recorded phases (three on EKS, three on Kind) passed with k6 exit status 0.

**Recovery time** is measured by the runner from the delete request until ready replicas equal desired replicas **and** `/_healthz` returns 200, polled about once per second.

**Preconditions:** expected kube context, at least two Ready frontend replicas, `AUTO_REMEDIATE=false` in both the manifest and the live Deployment.

**Traffic path:** `k6 (Docker, host network) → kubectl port-forward svc/frontend → one frontend Pod`. Although the command names a Service, [`kubectl port-forward` selects a single Pod, and the session ends if that Pod terminates](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/).

### Sequence of the recorded failure and recovery

```mermaid
sequenceDiagram
    participant K as k6 via port-forward
    participant R as Benchmark runner
    participant A as Kubernetes API
    participant S as Surviving Pod
    participant N as Replacement Pod
    participant C as ResilienceOps controller

    K->>S: Continuous GET / for the whole run
    R->>A: delete one frontend Pod
    Note over K,S: Inferred: the deleted Pod was not serving k6
    A->>N: ReplicaSet creates a replacement
    A-->>C: available 1 of 2
    C->>C: incident_detected, persist state
    Note over C: AUTO_REMEDIATE=false, no eviction
    N-->>A: readiness probe passes
    A-->>C: available 2 of 2
    C->>S: GET /_healthz through the Service
    Note over S,N: The Service may route to either Pod
    C->>C: incident recovered, update metrics
    R->>A: ready replicas equal desired
    R->>S: GET /_healthz through port-forward, 200
    Note over R: recovery time recorded
```

The event names illustrate the controller's code path. The EKS controller log files are empty, so the evidence for controller behaviour is its Prometheus counter deltas.

## AWS EKS results

**Environment:** temporary EKS cluster `resilienceops-dev`, `ap-southeast-2`, Kubernetes 1.37; two worker nodes in two Availability Zones; frontend at 2 replicas; k6 `1.5.0` on a local workstation through `kubectl port-forward`; no public load balancer; controller observe-only.

| Metric | Baseline | Pod deletion under load | Post-recovery |
|---|---:|---:|---:|
| Requests | 989 | 926 | 995 |
| Throughput (req/s) | 5.476 | 5.120 | 5.509 |
| Average latency (ms) | 481.37 | 581.65 | 472.88 |
| Median latency (ms) | 413.60 | 431.05 | 423.00 |
| p90 latency (ms) | 654.25 | 1080.25 | 474.48 |
| p95 latency (ms) | 854.75 | 1456.09 | 878.81 |
| p99 latency (ms) | 1350.93 | 2336.29 | 1448.47 |
| Maximum latency (ms) | 2103.09 | 2796.35 | 2489.20 |
| HTTP failure rate | 0% | 0% | 0% |
| Check pass rate | 100% | 100% | 100% |

| Recovery record | Value |
|---|---:|
| Recovery duration (runner) | **12.953 s** |
| Incident duration (controller metric) | 11.50 s |
| Ready replicas after recovery | 2/2 |
| HTTP status after recovery | 200 |
| Controller incidents / recoveries / verifications | +1 / +1 / +1 |
| Remediation attempts / eviction requests | 0 / 0 |
| CPU and memory | Unavailable |

The two durations differ because they start and stop at different points: the runner from the delete request, the controller from its own detection.

### Interpretation

- **During the Pod deletion phase, p95 latency was 70.4% higher than baseline and the measured HTTP failure rate remained 0%.** p99 was 72.9% higher and the average 20.8% higher.
- The median moved only 4.2%, so the difference is in the tail.
- Post-recovery p95 was within 2.8% of baseline, and average latency and throughput within 2%.
- **The cause of the tail increase is not established.** Traffic stayed on a surviving Pod, each phase ran once, and p90 differed by 27.5% between the two fault-free phases.
- Every phase had a minimum latency of about 393 ms, which points to a long network path between workstation and region. These figures describe that path as much as the application.
- The load model is closed (each virtual user waits for its response), so lower throughput in the chaos phase follows from higher latency.

## Local Kind results

**Environment:** `kind-sre-lab`, single worker node, same k6 profile and `port-forward` path, controller observe-only.

| Metric | Baseline | Pod deletion under load | Post-recovery |
|---|---:|---:|---:|
| Requests | 1,349 | 1,406 | 1,399 |
| Throughput (req/s) | 7.48 | 7.80 | 7.73 |
| Average latency (ms) | 83.50 | 37.66 | 44.68 |
| p95 latency (ms) | 295.19 | 111.33 | 133.97 |
| p99 latency (ms) | 1186.11 | 346.41 | 526.02 |
| HTTP failure rate | 0% | 0% | 0% |
| Check pass rate | 100% | 100% | 100% |

Recovery duration: **12.605 s**, 2/2 Ready, HTTP 200 (controller metric: 11.76 s).

The chaos phase was *faster* than the baseline, which shows that run-to-run variation here is larger than any effect these runs could isolate. **Do not compare these figures with EKS**: environment and network path differ.

## What the results prove

| Supported by the evidence | Not demonstrated |
|---|---|
| The ReplicaSet replaced a deleted frontend Pod and the Deployment returned to 2/2 | Failover of in-flight or new requests away from a deleted Pod |
| Recovery took about 13 s in each environment, once each | A recovery-time distribution or objective |
| The surviving, port-forwarded Pod kept serving with no failed requests | Service-level availability during Pod loss |
| The controller detected and verified one incident without acting | Live controller-triggered eviction |
| Telemetry from three Prometheus targets was collected on EKS | CPU, memory or saturation behaviour on EKS |
| Workers were spread over two Availability Zones | Node failure, AZ outage or multi-AZ disaster recovery |
| Behaviour at up to 15 virtual users | Capacity limits, public load balancer behaviour, GPU or inference workloads |

**Why failover was not tested:** one port-forward session served all three phases and recorded no failures. Had its target Pod been deleted, the session would have ended and later requests would have failed. The deleted Pod therefore did not receive k6 traffic. This is an inference from the runner script and `kubectl` behaviour; port-forward logs are not committed.

## Charts and screenshots

Charts generated from the EKS `benchmark.json` files by [`generate_benchmark_report.py`](scripts/generate_benchmark_report.py). "Chaos" is the Pod deletion phase.

<p align="center">
  <img src="artifacts/benchmarks/resilience-20261204T054228Z/python-report/latency-percentiles.png" alt="EKS p90, p95 and p99 latency for baseline, chaos and recovery phases" width="760"><br>
  <em>Latency percentiles</em>
</p>

<p align="center">
  <img src="artifacts/benchmarks/resilience-20261204T054228Z/python-report/throughput.png" alt="EKS throughput: 5.48, 5.12 and 5.51 requests per second" width="760"><br>
  <em>Throughput</em>
</p>

<p align="center">
  <img src="artifacts/benchmarks/resilience-20261204T054228Z/python-report/average-latency.png" alt="EKS average latency: 481.37, 581.65 and 472.88 milliseconds" width="760"><br>
  <em>Average latency</em>
</p>

<p align="center">
  <img src="artifacts/benchmarks/resilience-20261204T054228Z/python-report/http-success-rate.png" alt="EKS HTTP success rate of 100 percent in all three phases" width="760"><br>
  <em>HTTP success rate (traffic pinned to one Pod)</em>
</p>

To regenerate (this overwrites the committed `python-report/` files):

```bash
pip install matplotlib reportlab
python scripts/generate_benchmark_report.py
```

### Screenshots still to be added

No dashboard or terminal screenshots exist in the repository yet.

| Placeholder | What it should show |
|---|---|
| Grafana dashboard | Replica panels across a Pod deletion |
| Prometheus targets | All three scrape jobs `UP` |
| Prometheus graph | `resilienceops_incidents_total` and `resilienceops_recoveries_total` stepping |
| Controller logs | `incident_detected` followed by `incident_recovered` |

## Evidence and reports

**EKS run** ([`resilience-20261204T054228Z/`](artifacts/benchmarks/resilience-20261204T054228Z/))

- [Final report](artifacts/benchmarks/resilience-20261204T054228Z/FINAL-REPORT.md) · [PDF report](artifacts/benchmarks/resilience-20261204T054228Z/python-report/ResilienceOps-Benchmark-Report.pdf) · [Phase comparison](artifacts/benchmarks/resilience-20261204T054228Z/resilience-comparison.md)
- [Recovery record](artifacts/benchmarks/resilience-20261204T054228Z/chaos/recovery.json) · [Evidence directory](artifacts/benchmarks/resilience-20261204T054228Z/evidence/) · [Checksum manifest](artifacts/benchmarks/resilience-20261204T054228Z/manifest.sha256)

**Kind runs**

- [Three-phase comparison](artifacts/benchmarks/resilience-20261204T025857Z/resilience-comparison.md) · [Recovery record](artifacts/benchmarks/resilience-20261204T025857Z/chaos/recovery.json)
- [Early single-phase run](artifacts/benchmarks/Local-test-result/report.md)

**Gaps in the committed EKS evidence**

- Fifteen files in `evidence/` are empty, including node, deployment, event, controller log and Kubernetes version snapshots.
- The surviving record of the two-node, two-zone layout is [`pods-current-after-benchmark.txt`](artifacts/benchmarks/resilience-20261204T054228Z/evidence/pods-current-after-benchmark.txt), captured after the run: Pods on two nodes in two private subnets.
- The manifest lists six `.log` files that are not committed (`*.log` is ignored by Git). Of 68 entries, 62 verify and 6 are missing.

**Older documents:** [Architecture](docs/ARCHITECTURE.md) and [Final status](docs/FINAL-STATUS.md) predate the EKS run. Their "no AWS resources" statements and check counts are out of date.

## CI and testing

[`ci.yml`](.github/workflows/ci.yml) runs on pushes to `main` or `master`, on pull requests and on demand.

| Job | Checks |
|---|---|
| Terraform validation | `fmt -check`, `init -backend=false`, `validate` |
| Python controller tests | Unit tests on Python 3.12 |
| Shell and YAML validation | Syntax of `frontend-pod-recovery.sh`; parses all YAML under `kubernetes/` |

| Test file | Tests | Covers |
|---|---:|---|
| [`test_controller.py`](controller/tests/test_controller.py) | 20 | Incident lifecycle, persistence, Pod selection, attempt limit |
| [`test_metrics.py`](controller/tests/test_metrics.py) | 6 | Metric updates and exposition |
| [`test_remediation_workflow.py`](controller/tests/test_remediation_workflow.py) | 7 | Eviction workflow and HTTP verification |

[`verify-project.sh`](tests/verify-project.sh) additionally checks Python syntax, every shell script under `tests/` and the `AUTO_REMEDIATE=false` default.

CI does not build images, lint, validate manifests against Kubernetes schemas, or run integration or load tests. There is no continuous deployment.

## Security and operational safeguards

- Controller and observability workloads defined here run as non-root; controller, Prometheus, Grafana and kube-state-metrics also drop all capabilities and use a read-only root filesystem.
- Controller permissions are namespaced. kube-state-metrics uses a read-only (`list`, `watch`) ClusterRole.
- Grafana's admin password comes from a Secret; only a [placeholder example](kubernetes/observability/grafana/secret.yaml.example) is committed.
- `.gitignore` excludes Terraform state, variable files, plans, keys and `.env` files.
- EKS control-plane logging is enabled for five log types; ECR scans on push.
- Benchmark and chaos scripts refuse to run against an unexpected kube context.
- Metrics, Prometheus and Grafana are exposed as `ClusterIP` only.

Review before reuse:

- Manifests and artifacts contain the AWS account ID and endpoint of the destroyed environment. These are identifiers rather than credentials; replace them with your own.
- The node IAM role still carries `AmazonEKS_CNI_Policy`, marked in code as temporary until Pod Identity is verified.
- ECR tags are mutable and `force_delete = true`, which suits a disposable lab only.
- metrics-server's `APIService` sets `insecureSkipTLSVerify: true`.

## Known limitations and trade-offs

| Area | Limitation or trade-off |
|---|---|
| Benchmark validity | `port-forward` pins traffic to one Pod; one run per phase; light load |
| Fault model | A single deliberate Pod deletion; no node, zone, network or dependency faults |
| Remediation | No minimum unhealthy duration; never exercised on a live cluster |
| Controller | One replica, no leader election, no probes, one watched Deployment |
| Detection | Replica counts only; no latency or error-rate signals |
| Observability | Ephemeral storage, no Alertmanager, no controller panels, no container resource metrics |
| Infrastructure | One NAT Gateway by default; local Terraform state |
| Reproducibility | No Kind overlay or bootstrap script; upstream application version unpinned |
| Local cluster | One worker, so no multi-node availability |

## Roadmap

Planned or suggested work; **none of this is implemented**.

1. Generate load inside the cluster against the Service, so traffic reaches both replicas, then delete a Pod that is serving it.
2. Repeat each phase several times and report spread, not single values.
3. Require a minimum unready duration before eviction, with a test for the starting-Pod case.
4. Make evidence capture fail loudly on empty output, and publish run logs.
5. Add a cAdvisor scrape job, controller dashboard panels and screenshots.
6. Add a Kind overlay and one bootstrap script with a pinned application version.
7. Add controller probes and remove unused RBAC verbs.
8. Add SLI recording rules, burn-rate alerts and Alertmanager.
9. Test node drain and node failure.
10. Add a remote Terraform backend and remove the temporary CNI policy.

## Engineering skills demonstrated

| Skill | Where to look |
|---|---|
| Kubernetes controller logic (watch, reconcile, Eviction API) | [`main.py`](controller/app/main.py) |
| Safety-first automation design | [Safety model](#remediation-safety-model) |
| Instrumentation with Prometheus | [`metrics.py`](controller/app/metrics.py), [alert rules](kubernetes/observability/prometheus/configmap.yaml) |
| Least-privilege and workload hardening | [`rbac/`](kubernetes/rbac/), [controller manifest](kubernetes/resources/controller-deployment.yaml) |
| Infrastructure as code on AWS | [`infrastructure/terraform/`](infrastructure/terraform/) |
| Load and chaos experimentation | [`tests/benchmark/`](tests/benchmark/) |
| Evidence-based reporting, including limits | [What the results prove](#what-the-results-prove) |
| Operational documentation | [`docs/runbooks/`](docs/runbooks/) |

## Contributing

Issues and pull requests are welcome.

1. Branch from `main` and keep changes focused.
2. Run `bash tests/verify-project.sh` before opening a pull request.
3. Add tests for controller behaviour changes.
4. Keep `AUTO_REMEDIATE=false` in committed manifests.
5. Never commit credentials, Terraform state or variable files.
6. Add new benchmark results as new directories; do not edit recorded evidence.

**License:** the repository currently has no license file, so no reuse rights are granted by default. The Online Boutique manifests in the EKS overlay retain their upstream Apache 2.0 headers from Google LLC.

## Author

**Debasish Mohanty** · [@Debasish-87](https://github.com/Debasish-87)

## Summary

ResilienceOps implements a compact observe, record, guard and verify loop around one Kubernetes Deployment, with tests, observability, infrastructure code and recorded experiments. The evidence shows Kubernetes restoring a deleted frontend Pod in about 13 seconds while the controller tracked and verified the incident. It does not yet show failover under load, live remediation or tolerance of node or zone failure, and those are the next things to prove.
