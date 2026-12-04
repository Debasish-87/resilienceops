# ResilienceOps Final Demonstration

## 1. Pre-demo checks

```bash
kubectl config current-context
kubectl get deployment frontend -n online-boutique
kubectl get pods -n online-boutique -l app=frontend
kubectl get deployment resilience-controller -n sre-platform
kubectl get pods -n sre-platform
```

Confirm remediation remains disabled:

```bash
kubectl get deployment resilience-controller -n sre-platform \
  -o jsonpath='{.spec.template.spec.containers[0].env[?(@.name=="AUTO_REMEDIATE")].value}{"\n"}'
```

Expected: `false`.

## 2. Automated project validation

```bash
bash tests/verify-project.sh
```

## 3. Observe-only Pod recovery experiment

```bash
bash tests/chaos/frontend-pod-recovery.sh
```

This deletes one frontend Pod and waits for Kubernetes to restore the desired
ready replica count. It does not simulate node/AZ failure or controller eviction.

Inspect:

```bash
kubectl get deployment frontend -n online-boutique
kubectl get pods -n online-boutique -l app=frontend
kubectl logs deployment/resilience-controller -n sre-platform --tail=100
```

## 4. Prometheus verification

```bash
POD=$(kubectl get pods -n sre-platform -l app=resilience-controller \
  --field-selector=status.phase=Running \
  -o jsonpath='{.items[0].metadata.name}')

kubectl exec -i "$POD" -n sre-platform -- python - <<'PYTHON'
import json
import urllib.request

base = "http://prometheus.sre-observability.svc.cluster.local:9090"

queries = [
    "up{job='resilienceops-controller'}",
    "resilienceops_active_incidents",
    "resilienceops_incidents_total",
    "resilienceops_recoveries_total",
    "resilienceops_recovery_duration_seconds_count",
]

for query in queries:
    url = base + "/api/v1/query?query=" + query.replace(" ", "%20")

    with urllib.request.urlopen(url, timeout=10) as response:
        result = json.load(response)

    print(query, json.dumps(result["data"]["result"]))
PYTHON
```

A Prometheus target value of 1 indicates a successful scrape.
Interpret incident and recovery counters alongside controller logs.

## 5. Guarded remediation

The existing `tests/chaos/frontend-remediation.sh` is a preflight guard.
It does not create an unhealthy Pod or trigger eviction.

Before any live attempt:

- Obtain explicit authorization to enable and execute remediation.
- Confirm the Kind context.
- Confirm at least two healthy frontend replicas.
- Review the frontend PDB and disruptionsAllowed.
- Confirm controller eviction RBAC.
- Enable remediation only for the approved test window.
- Keep a recovery plan available.

Controller remediation behavior is covered by unit tests.
Do not treat preflight as proof of a successful live eviction.

## 6. Interview explanation

Be prepared to explain:

1. Readiness vs liveness probes.
2. Kubernetes Deployment self-healing.
3. Controller incident detection and state.
4. Why remediation is opt-in and limited to one attempt.
5. Why Eviction API is safer than direct Pod deletion.
6. How a PDB limits voluntary disruption.
7. Why accepted eviction is not verified recovery.
8. Prometheus metrics and scraping.
9. Why Kind Pod recovery does not prove node/AZ high availability.

## Honest project claims

Demonstrated:

- Local Kubernetes Pod recovery.
- Controller observe-only deployment.
- Controller metrics and Prometheus scraping.
- Controller remediation workflow unit tests.
- Guarded remediation design.

Not yet demonstrated:

- Live controller-triggered eviction and recovery.
- Multi-node or multi-AZ recovery.
- Production-grade persistent monitoring or incident state.
