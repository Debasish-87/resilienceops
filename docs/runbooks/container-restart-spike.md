# Runbook: Container Restart Spike

## Diagnosis
    kubectl get pods -n online-boutique
    kubectl get events -n online-boutique --sort-by=.lastTimestamp
    kubectl describe pod POD_NAME -n online-boutique
    kubectl logs POD_NAME -n online-boutique --previous

Check:
- Application exceptions
- Failed liveness probes
- Out-of-memory termination
- Missing configuration or secrets
- Dependency connectivity failures

## Recovery
1. Determine the restart cause.
2. Correct application or configuration problems.
3. Check resource requests and limits.
4. Verify dependencies are healthy.
5. Monitor restart counts after recovery.

Do not repeatedly delete Pods without identifying the cause.
