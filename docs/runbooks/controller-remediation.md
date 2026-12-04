# Controller Remediation Runbook

## Scope
The controller watches only the configured frontend Deployment.

## Safety
- AUTO_REMEDIATE defaults to false.
- Only matching Running, NotReady, non-terminating Pods are candidates.
- Maximum one remediation attempt per incident.
- Eviction API is used; Kubernetes PodDisruptionBudget remains enforced.
- A rejected eviction is recorded and is not retried during that incident.
- Healthy Pods are never selected.
- No direct Pod DELETE permission is granted.

## Recovery verification
Deployment availability is observed first. An incident is marked recovered only
after the configured frontend HTTP health endpoint returns a successful response.

Default endpoint:
`http://frontend.online-boutique.svc.cluster.local/_healthz`

## Enablement
Enable AUTO_REMEDIATE only for a controlled lab experiment after reviewing
the PDB, RBAC and current replica health.

## Verification
Inspect controller logs, Pod events, PDB status and Prometheus metrics:
- resilienceops_remediation_attempts_total
- resilienceops_eviction_requests_total
- resilienceops_eviction_rejections_total
- resilienceops_recovery_verifications_total
- resilienceops_recovery_verification_failures_total

An accepted eviction request is not proof of recovery. Verify Deployment
availability and HTTP health separately.
