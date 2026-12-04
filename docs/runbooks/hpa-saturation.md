# Runbook: HPA at Maximum Replicas

## Diagnosis
    kubectl get hpa -n online-boutique
    kubectl describe hpa frontend-hpa -n online-boutique
    kubectl top pods -n online-boutique
    kubectl top nodes
    kubectl get pods -n online-boutique -o wide

## Recovery
1. Confirm traffic demand and resource saturation.
2. Check node capacity and pending Pods.
3. Identify application bottlenecks and slow dependencies.
4. Scale only after confirming capacity and cost impact.
5. Verify latency and request success rate improve.

Increasing maxReplicas alone does not create cluster capacity.
