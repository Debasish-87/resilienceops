#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

NAMESPACE="online-boutique"
DEPLOYMENT="frontend"
SELECTOR="app=frontend"
EXPECTED_CONTEXT="arn:aws:eks:ap-southeast-2:058197033046:cluster/resilienceops-dev"

BASE_URL="http://127.0.0.1:8080"
PROM_URL="http://127.0.0.1:9090"
PROM_SERVICE="${PROM_SERVICE:-prometheus}"
K6_IMAGE="${K6_IMAGE:-grafana/k6:1.5.0}"
PROFILE="frontend-load"
CHAOS_DELAY_SECONDS="${CHAOS_DELAY_SECONDS:-15}"
RECOVERY_TIMEOUT="${RECOVERY_TIMEOUT:-180}"

for tool in kubectl docker python3 curl; do
    command -v "$tool" >/dev/null 2>&1 || {
        echo "ERROR: Missing command: $tool"
        exit 1
    }
done

[[ "$(kubectl config current-context)" == "$EXPECTED_CONTEXT" ]] || {
    echo "ERROR: Expected context $EXPECTED_CONTEXT"
    exit 1
}

[[ -f tests/load/frontend-load.js ]] || {
    echo "ERROR: Full-load k6 script missing."
    exit 1
}

grep -A1 'name: AUTO_REMEDIATE' \
    kubernetes/resources/controller-deployment.yaml |
    grep -q 'value: "false"' || {
        echo "ERROR: AUTO_REMEDIATE must be false."
        exit 1
    }

LIVE_AUTO_REMEDIATE="$(kubectl get deployment resilience-controller \
    -n sre-platform \
    -o jsonpath='{.spec.template.spec.containers[0].env[?(@.name=="AUTO_REMEDIATE")].value}' \
    2>/dev/null || true)"

if [[ "$LIVE_AUTO_REMEDIATE" != "false" ]]; then
    echo "ERROR: Live controller AUTO_REMEDIATE is not explicitly false."
    echo "Observed value: ${LIVE_AUTO_REMEDIATE:-MISSING}"
    exit 1
fi

kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" >/dev/null
kubectl get svc frontend -n "$NAMESPACE" >/dev/null
kubectl get svc "$PROM_SERVICE" -n sre-observability >/dev/null

for port in 8080 9090; do
    if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
        echo "ERROR: Port $port already in use."
        exit 1
    fi
done

DESIRED="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" \
    -o jsonpath='{.spec.replicas}')"

READY="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" \
    -o jsonpath='{.status.readyReplicas}')"

if [[ "$DESIRED" -lt 2 || "$READY" != "$DESIRED" ]]; then
    echo "ERROR: Frontend must start healthy with at least 2 replicas."
    exit 1
fi

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$ROOT/artifacts/benchmarks/resilience-$STAMP"
mkdir -p "$OUT"
mkdir -p "$OUT/evidence"

# Save the complete terminal output for this benchmark run.
exec > >(tee -a "$OUT/run.log") 2>&1

echo "===== CAPTURING PRE-BENCHMARK EVIDENCE ====="
date -u +"%Y-%m-%dT%H:%M:%SZ" > "$OUT/evidence/capture-time-utc.txt"

aws eks describe-cluster \
    --name resilienceops-dev \
    --region ap-southeast-2 \
    --query 'cluster.{name:name,status:status,version:version,endpoint:endpoint,platformVersion:platformVersion}' \
    --output yaml > "$OUT/evidence/eks-cluster.yaml" 2>&1 || true

kubectl version -o yaml > "$OUT/evidence/kubernetes-version.yaml" 2>&1 || true
kubectl get nodes -o wide > "$OUT/evidence/nodes-before.txt" 2>&1 || true
kubectl get pods -A -o wide > "$OUT/evidence/pods-before.txt" 2>&1 || true
kubectl get deployments -A > "$OUT/evidence/deployments-before.txt" 2>&1 || true
kubectl get services -A > "$OUT/evidence/services-before.txt" 2>&1 || true
kubectl get events -A --sort-by=.lastTimestamp > "$OUT/evidence/events-before.txt" 2>&1 || true

kubectl get deployment frontend -n online-boutique -o yaml \
    > "$OUT/evidence/frontend-deployment-before.yaml" 2>&1 || true
kubectl get deployment resilience-controller -n sre-platform -o yaml \
    > "$OUT/evidence/controller-deployment.yaml" 2>&1 || true
kubectl logs deployment/resilience-controller -n sre-platform \
    --all-containers=true --timestamps=true \
    > "$OUT/evidence/controller-logs-before.txt" 2>&1 || true

docker version > "$OUT/evidence/docker-version.txt" 2>&1 || true
docker image inspect "$K6_IMAGE" \
    > "$OUT/evidence/k6-image-inspect.json" 2>&1 || true

echo "Pre-benchmark evidence saved in: $OUT/evidence"

FRONTEND_PF_PID=""
PROM_PF_PID=""
K6_PID=""

cleanup() {
    if [[ -n "$K6_PID" ]]; then
        kill "$K6_PID" 2>/dev/null || true
        wait "$K6_PID" 2>/dev/null || true
    fi

    for pid in "$FRONTEND_PF_PID" "$PROM_PF_PID"; do
        if [[ -n "$pid" ]]; then
            kill "$pid" 2>/dev/null || true
            wait "$pid" 2>/dev/null || true
        fi
    done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "================================================"
echo " RESILIENCEOPS THREE-PHASE SRE BENCHMARK"
echo "================================================"
echo "Context: $EXPECTED_CONTEXT"
echo "Frontend replicas: $READY/$DESIRED"
echo "Profile: $PROFILE"
echo "AUTO_REMEDIATE: false"
echo "Output: $OUT"

kubectl port-forward -n "$NAMESPACE" svc/frontend 8080:80 \
    >"$OUT/frontend-port-forward.log" 2>&1 &
FRONTEND_PF_PID=$!

kubectl port-forward -n sre-observability "svc/$PROM_SERVICE" 9090:9090 \
    >"$OUT/prometheus-port-forward.log" 2>&1 &
PROM_PF_PID=$!

PF_READY=0
for _ in $(seq 1 40); do
    if kill -0 "$FRONTEND_PF_PID" 2>/dev/null &&
       kill -0 "$PROM_PF_PID" 2>/dev/null &&
       curl -fsS --max-time 3 "$BASE_URL/_healthz" -o /dev/null 2>/dev/null &&
       curl -fsS --max-time 3 "$PROM_URL/-/ready" -o /dev/null 2>/dev/null; then
        PF_READY=1
        break
    fi
    sleep 1
done

[[ "$PF_READY" -eq 1 ]] || {
    echo "ERROR: Port-forward or service readiness failed."
    exit 1
}

curl -fsS http://127.0.0.1:9090/api/v1/targets \
    > "$OUT/evidence/prometheus-targets-before.json" 2>&1 || true

cp tests/benchmark/run-eks-resilience-benchmark.sh "$OUT/evidence/"
cp tests/benchmark/collect.py "$OUT/evidence/"
cp tests/benchmark/compare_resilience.py "$OUT/evidence/"
cp tests/load/frontend-load.js "$OUT/evidence/"
cp tests/benchmark/README.md "$OUT/evidence/"

snapshot() {
    local output="$1"
    python3 tests/benchmark/collect.py snapshot \
        --prom-url "$PROM_URL" \
        --output "$output"
}

run_k6() {
    local phase="$1"
    local phase_dir="$OUT/$phase"
    local status=0

    mkdir -p "$phase_dir"

    echo
    echo "===== $phase: PROMETHEUS BEFORE ====="
    snapshot "$phase_dir/prometheus-before.json"

    echo
    echo "===== $phase: FULL LOAD TEST ====="

    docker run --rm --network host \
        --user "$(id -u):$(id -g)" \
        -e BASE_URL="$BASE_URL" \
        -v "$ROOT:/work" \
        -w /work \
        "$K6_IMAGE" run \
        --summary-trend-stats="avg,min,med,max,p(90),p(95),p(99)" \
        --summary-export="/work/artifacts/benchmarks/resilience-$STAMP/$phase/summary.json" \
        "/work/tests/load/frontend-load.js" \
        >"$phase_dir/k6.log" 2>&1 || status=$?

    cat "$phase_dir/k6.log"

    if [[ ! -s "$phase_dir/summary.json" ]]; then
        echo "ERROR: Missing k6 summary for $phase."
        return 1
    fi

    echo
    echo "===== $phase: PROMETHEUS AFTER ====="
    snapshot "$phase_dir/prometheus-after.json" || true

    python3 tests/benchmark/collect.py report \
        --summary "$phase_dir/summary.json" \
        --before "$phase_dir/prometheus-before.json" \
        --after "$phase_dir/prometheus-after.json" \
        --output-dir "$phase_dir" \
        --target-url "$BASE_URL" \
        --profile "$PROFILE" \
        --environment "$EXPECTED_CONTEXT" \
        --notes "$phase"

    printf '%s\n' "$status" > "$phase_dir/k6-exit-status.txt"

    return "$status"
}

# ============================================================
# PHASE 1: BASELINE FULL LOAD
# ============================================================

echo
echo "################################################"
echo "PHASE 1: BASELINE FULL LOAD"
echo "################################################"

BASELINE_STATUS=0
run_k6 baseline || BASELINE_STATUS=$?

# ============================================================
# PHASE 2: FULL LOAD + CONTROLLED CHAOS
# ============================================================

echo
echo "################################################"
echo "PHASE 2: FULL LOAD + CHAOS INJECTION"
echo "################################################"

CHAOS_DIR="$OUT/chaos"
mkdir -p "$CHAOS_DIR"

READY="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" \
    -o jsonpath='{.status.readyReplicas}')"

if [[ "$READY" != "$DESIRED" ]]; then
    echo "ERROR: Frontend is not healthy before chaos phase."
    exit 1
fi

snapshot "$CHAOS_DIR/prometheus-before.json"

echo "Starting full-load k6 in background..."

docker run --rm --network host \
    --user "$(id -u):$(id -g)" \
    -e BASE_URL="$BASE_URL" \
    -v "$ROOT:/work" \
    -w /work \
    "$K6_IMAGE" run \
    --summary-trend-stats="avg,min,med,max,p(90),p(95),p(99)" \
    --summary-export="/work/artifacts/benchmarks/resilience-$STAMP/chaos/summary.json" \
    "/work/tests/load/frontend-load.js" \
    >"$CHAOS_DIR/k6.log" 2>&1 &

K6_PID=$!

echo "Waiting ${CHAOS_DELAY_SECONDS}s before chaos injection..."
sleep "$CHAOS_DELAY_SECONDS"

kill -0 "$K6_PID" 2>/dev/null || {
    echo "ERROR: k6 exited before chaos injection."
    wait "$K6_PID" || true
    exit 1
}

POD="$(kubectl get pods -n "$NAMESPACE" -l "$SELECTOR" \
    --field-selector=status.phase=Running \
    -o jsonpath='{.items[0].metadata.name}')"

[[ -n "$POD" ]] || {
    echo "ERROR: No running frontend Pod found."
    exit 1
}

echo "Selected Pod: $POD"
echo "Injecting controlled Pod deletion..."

CHAOS_START="$(date +%s%3N)"

kubectl delete pod "$POD" -n "$NAMESPACE" --wait=false

echo "Waiting for Kubernetes self-healing and HTTP recovery..."

RECOVERY_STATUS="FAILED"
RECOVERY_SECONDS=""
RECOVERY_HTTP_STATUS=""

while true; do
    NOW="$(date +%s%3N)"
    ELAPSED=$((NOW - CHAOS_START))

    CURRENT_READY="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" \
        -o jsonpath='{.status.readyReplicas}' 2>/dev/null || echo 0)"

    HTTP_CODE="$(curl -sS --max-time 3 \
        -o /dev/null -w '%{http_code}' \
        "$BASE_URL/_healthz" 2>/dev/null || true)"

    if [[ "$CURRENT_READY" == "$DESIRED" && "$HTTP_CODE" == "200" ]]; then
        RECOVERY_STATUS="PASS"
        RECOVERY_SECONDS="$(awk "BEGIN {printf \"%.3f\", $ELAPSED/1000}")"
        RECOVERY_HTTP_STATUS="$HTTP_CODE"
        break
    fi

    if (( ELAPSED >= RECOVERY_TIMEOUT * 1000 )); then
        RECOVERY_SECONDS="$(awk "BEGIN {printf \"%.3f\", $ELAPSED/1000}")"
        RECOVERY_HTTP_STATUS="${HTTP_CODE:-unknown}"
        break
    fi

    sleep 1
done

cat > "$CHAOS_DIR/recovery.json" <<EOF
{
  "injected_pod": "$POD",
  "recovery_status": "$RECOVERY_STATUS",
  "recovery_time_seconds": ${RECOVERY_SECONDS:-null},
  "http_status_after_recovery": "$RECOVERY_HTTP_STATUS",
  "desired_replicas": $DESIRED,
  "recovered_ready_replicas": $(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" -o jsonpath='{.status.readyReplicas}' 2>/dev/null || echo 0),
  "auto_remediate": false,
  "recovery_method": "Kubernetes self-healing; controller observe-only"
}
EOF

echo
echo "Chaos recovery status: $RECOVERY_STATUS"
echo "Recovery duration: ${RECOVERY_SECONDS:-N/A} seconds"

# Wait for the chaos load test to finish.
CHAOS_K6_STATUS=0
wait "$K6_PID" || CHAOS_K6_STATUS=$?
K6_PID=""

cat "$CHAOS_DIR/k6.log"

[[ -s "$CHAOS_DIR/summary.json" ]] || {
    echo "ERROR: Chaos k6 summary missing."
    exit 1
}

snapshot "$CHAOS_DIR/prometheus-after.json" || true

python3 tests/benchmark/collect.py report \
    --summary "$CHAOS_DIR/summary.json" \
    --before "$CHAOS_DIR/prometheus-before.json" \
    --after "$CHAOS_DIR/prometheus-after.json" \
    --output-dir "$CHAOS_DIR" \
    --target-url "$BASE_URL" \
    --profile "$PROFILE" \
    --environment "$EXPECTED_CONTEXT" \
    --notes "Full load with controlled frontend Pod deletion"

printf '%s\n' "$CHAOS_K6_STATUS" > "$CHAOS_DIR/k6-exit-status.txt"

# ============================================================
# PHASE 3: FULL LOAD AFTER RECOVERY
# ============================================================

echo
echo "################################################"
echo "PHASE 3: FULL RECOVERY - POST-RECOVERY FULL LOAD"
echo "################################################"

CURRENT_READY="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" \
    -o jsonpath='{.status.readyReplicas}')"

if [[ "$CURRENT_READY" != "$DESIRED" ]] ||
   ! curl -fsS --max-time 5 "$BASE_URL/_healthz" -o /dev/null; then
    echo "ERROR: Service is not healthy. Cannot run recovery validation."
    exit 1
fi

RECOVERY_LOAD_STATUS=0
run_k6 recovery || RECOVERY_LOAD_STATUS=$?

echo
echo "===== CAPTURING POST-BENCHMARK EVIDENCE ====="
kubectl get nodes -o wide > "$OUT/evidence/nodes-after.txt" 2>&1 || true
kubectl get pods -A -o wide > "$OUT/evidence/pods-after.txt" 2>&1 || true
kubectl get deployments -A > "$OUT/evidence/deployments-after.txt" 2>&1 || true
kubectl get events -A --sort-by=.lastTimestamp > "$OUT/evidence/events-after.txt" 2>&1 || true

kubectl logs deployment/resilience-controller -n sre-platform \
    --all-containers=true --timestamps=true \
    > "$OUT/evidence/controller-logs-after.txt" 2>&1 || true

curl -fsS http://127.0.0.1:9090/api/v1/targets \
    > "$OUT/evidence/prometheus-targets-after.json" 2>&1 || true

kubectl get deployment frontend -n online-boutique -o yaml \
    > "$OUT/evidence/frontend-deployment-after.yaml" 2>&1 || true

echo "Post-benchmark evidence saved."

# ============================================================
# FINAL COMPARISON
# ============================================================

echo
echo "################################################"
echo "GENERATING THREE-PHASE COMPARISON"
echo "################################################"

python3 tests/benchmark/compare_resilience.py \
    --baseline "$OUT/baseline/benchmark.json" \
    --chaos "$OUT/chaos/benchmark.json" \
    --recovery "$OUT/recovery/benchmark.json" \
    --recovery-meta "$OUT/chaos/recovery.json" \
    --baseline-status "$BASELINE_STATUS" \
    --chaos-status "$CHAOS_K6_STATUS" \
    --recovery-status "$RECOVERY_LOAD_STATUS" \
    --output-dir "$OUT"

echo
echo "===== FINAL ARTIFACTS ====="
find "$OUT" -maxdepth 2 -type f -printf '%P\n' | sort

echo
echo "===== FINAL RESULT ====="
echo "Baseline k6 status: $BASELINE_STATUS"
echo "Chaos k6 status: $CHAOS_K6_STATUS"
echo "Recovery k6 status: $RECOVERY_LOAD_STATUS"
echo "Chaos recovery: $RECOVERY_STATUS"
echo "Report: $OUT/resilience-comparison.md"

if [[ "$BASELINE_STATUS" -ne 0 ||
      "$CHAOS_K6_STATUS" -ne 0 ||
      "$RECOVERY_LOAD_STATUS" -ne 0 ||
      "$RECOVERY_STATUS" != "PASS" ]]; then
    echo "WARNING: One or more benchmark phases did not pass."
    exit 1
fi

echo "RESILIENCE BENCHMARK COMPLETED SUCCESSFULLY"
