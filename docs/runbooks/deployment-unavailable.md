# Runbook: Deployment Unavailable

## Diagnosis
    kubectl get deployments -n online-boutique
    kubectl get pods -n online-boutique -o wide
    kubectl describe deployment frontend -n online-boutique
    kubectl get events -n online-boutique --sort-by=.lastTimestamp

For a failing Pod:
    kubectl describe pod POD_NAME -n online-boutique
    kubectl logs POD_NAME -n online-boutique --all-containers

## Recovery
1. Identify the failing container or scheduling issue.
2. Check recent image and configuration changes.
3. Verify CPU, memory and node capacity.
4. Roll back only when the cause is confirmed and rollback approved.
5. Verify desired and available replicas recover.
6. Confirm application requests succeed.

Do not blindly restart all services.

## Closure
Record impact, detection time, recovery time, root cause and preventive action.
