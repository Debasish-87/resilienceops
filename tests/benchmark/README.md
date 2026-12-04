# ResilienceOps Benchmark Collection

## Collected data

- k6: requests, throughput, failure rate, latency (avg, median, p90,
  p95, p99, max), check pass rate, maximum virtual users
- Prometheus: frontend replicas, CPU, memory and container restarts
- Controller: incidents, recoveries, timeouts, remediation attempts,
  evictions, recovery verifications and recovery duration

## Requirements

- kubectl, Docker, Python 3, curl
- Running Kind cluster: `kind-sre-lab`
- Frontend Service in `online-boutique`
- Prometheus Service in `sre-observability`
- Ports 8080 and 9090 free

## Run

Smoke benchmark:

    PROFILE=frontend-smoke bash tests/benchmark/run-benchmark.sh

Full load benchmark:

    bash tests/benchmark/run-benchmark.sh

With notes:

    NOTES="baseline" PROFILE=frontend-smoke bash tests/benchmark/run-benchmark.sh

Custom Prometheus Service name (default: `prometheus`):

    PROM_SERVICE=your-service-name bash tests/benchmark/run-benchmark.sh

## Output

Each run creates a timestamped directory under `artifacts/benchmarks/`.

| File | Purpose |
|---|---|
| `summary.json` | Raw k6 summary |
| `prometheus-before.json` | Metrics before the test |
| `prometheus-after.json` | Metrics after the test |
| `benchmark.json` | Combined results |
| `benchmark.csv` | Spreadsheet-friendly results |
| `report.md` | Human-readable report |
| `frontend-port-forward.log` | Frontend port-forward log |
| `prometheus-port-forward.log` | Prometheus port-forward log |

## Safety and interpretation

- Targets the local Kind lab only; creates no AWS resources.
- Does not delete Pods, inject chaos or enable automatic remediation.
- The AUTO_REMEDIATE check reads the manifest, not the live cluster.
- CPU and memory are point-in-time values, not peaks.
- N/A means unavailable, not zero.
- Counter resets can affect deltas.
- Compare runs only when workload and environment are equivalent.

## Three-phase SRE resilience benchmark

Run the complete resilience experiment:

    bash tests/benchmark/run-resilience-benchmark.sh

It executes three full-load phases:

1. Baseline full load, without chaos.
2. Full load with one controlled frontend Pod deletion.
3. Full load again after recovery to verify restored performance.

The chaos phase waits 15 seconds after starting k6 before deleting one
frontend Pod. Set `CHAOS_DELAY_SECONDS` to change this delay.

The runner measures recovery from the deletion request until the frontend
Deployment has all desired replicas available and `/_healthz` returns HTTP 200.

Example:

    CHAOS_DELAY_SECONDS=20 RECOVERY_TIMEOUT=180 \
      bash tests/benchmark/run-resilience-benchmark.sh

The timestamped output contains separate baseline, chaos and recovery
directories, plus:

- `resilience-comparison.md`
- `resilience-comparison.csv`
- `resilience-comparison.json`

Safety:

- Requires the local `kind-sre-lab` context.
- Requires at least two healthy frontend replicas before starting.
- Deletes exactly one selected running frontend Pod in the chaos phase.
- Does not enable controller auto-remediation.
- Does not create AWS resources.
- Full Recovery is a new full-load validation after Kubernetes self-healing.
- This is a single-worker Kind experiment, not a production HA test.
