# SLI, SLO and Error Budget

## SLI
Successful eligible requests divided by total eligible requests.

Success Rate = Successful Requests / Total Eligible Requests * 100

Define exclusions explicitly. Do not silently exclude failed requests.

## SLO
Initial project target: 99.9% request success over a rolling 30-day window.
This is a target, not a measured production result.

## SLA
A customer-facing contractual commitment. It may differ from the internal SLO.

## Error Budget
Error Budget = 1 - SLO

For a 99.9% SLO:
- Error budget: 0.1%
- 5,000,000 eligible requests allow 5,000 failures.

Remaining Budget = Allowed Failures - Actual Failures

## Operational Policy
1. Investigate incidents and recent deployments.
2. Prioritize reliability fixes when budget is low.
3. Review capacity, saturation and dependency failures.
4. Track recovery time and recurring failure patterns.
5. Resume normal release risk after reliability improves.

Kubernetes Pod readiness alone does not prove end-user availability.
Measure SLIs from real request telemetry.
