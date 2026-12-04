# ResilienceOps Chaos Tests

## Frontend Pod recovery

Script: `frontend-pod-recovery.sh`

- Requires expected local Kind context.
- Requires at least two healthy frontend replicas.
- Deletes one frontend Pod.
- Waits for Kubernetes to restore desired ready replicas.
- Reports elapsed recovery time.

This tests Deployment/ReplicaSet self-healing after Pod deletion.
It does not test node failure, AZ failure or controller-triggered eviction.

Run only during approved local lab testing:

```bash
bash tests/chaos/frontend-pod-recovery.sh
```

## Guarded remediation preflight

Script: `frontend-remediation.sh`

Requires explicit `--confirm-remediation`, expected Kind context,
AUTO_REMEDIATE=true, and at least two healthy frontend replicas.

This is a preflight only. It does not create an unhealthy Pod,
delete a Pod or invoke the Eviction API.

The controller remediation workflow is covered by
`controller/tests/test_remediation_workflow.py`.

A live eviction experiment requires separate explicit approval.
Never bypass the PDB.
