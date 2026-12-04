# ResilienceOps Architecture

## Purpose

A focused Kubernetes SRE learning project demonstrating incident observation,
guarded remediation design, recovery verification and reliability metrics.

## Components

1. Online Boutique frontend: monitored workload.
2. Kubernetes Deployment and ReplicaSet: maintain desired Pod replicas.
3. ResilienceOps controller: watches the frontend Deployment and tracks incidents.
4. ConfigMap: persists incident and remediation-attempt state.
5. Prometheus: scrapes controller metrics.
6. Grafana: visualizes reliability and Kubernetes metrics.
7. Terraform: infrastructure definitions only; no AWS resources are deployed.

## Incident lifecycle

```text
Frontend degradation
        |
        v
Controller observes state
        |
        v
Incident recorded
        |
        v
Optional guarded remediation
(disabled by default)
        |
        v
Deployment readiness verification
        |
        v
Frontend HTTP health check
        |
        v
Recovery recorded
        |
        v
Prometheus metrics / Grafana
```

## Safety boundaries

- AUTO_REMEDIATE defaults to false.
- Only the configured frontend Deployment is in scope.
- Candidate Pod must be Running, NotReady and non-terminating.
- One remediation attempt is allowed per incident.
- Remediation uses Kubernetes Eviction API and respects the PDB.
- Controller has no direct Pod DELETE permission.
- Accepted eviction does not prove recovery.
- Recovery requires Deployment availability and successful HTTP health verification.

## Lab limitations

- Kind is a local learning cluster, not a multi-AZ environment.
- The lab has one worker node.
- Pod deletion does not demonstrate node or AZ failure recovery.
- Controller watches one Deployment.
- Prometheus storage is ephemeral.
- This is not production-certified software.
