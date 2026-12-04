#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

PROFILE="${PROFILE:-frontend-load}"
ENVIRONMENT="${ENVIRONMENT:-kind-sre-lab}"
BASE_URL="${BASE_URL:-http://127.0.0.1:8080}"
PROM_URL="${PROM_URL:-http://127.0.0.1:9090}"
PROM_SERVICE="${PROM_SERVICE:-prometheus}"
K6_IMAGE="${K6_IMAGE:-grafana/k6:1.5.0}"
NOTES="${NOTES:-}"

for tool in kubectl docker python3 curl; do
    command -v "$tool" >/dev/null 2>&1 || {
        echo "ERROR: Missing command: $tool"
        exit 1
    }
done

if [[ "$(kubectl config current-context)" != "kind-sre-lab" ]]; then
    echo "ERROR: Expected kind-sre-lab Kubernetes context."
    exit 1
fi

if [[ "$PROFILE" != "frontend-load" && "$PROFILE" != "frontend-smoke" ]]; then
    echo "ERROR: PROFILE must be frontend-load or frontend-smoke."
    exit 1
fi

if [[ ! -f "tests/load/$PROFILE.js" ]]; then
    echo "ERROR: Missing k6 script: tests/load/$PROFILE.js"
    exit 1
fi

if [[ "$BASE_URL" != "http://127.0.0.1:8080" ||
      "$PROM_URL" != "http://127.0.0.1:9090" ]]; then
    echo "ERROR: This runner currently supports local Kind only."
    exit 1
fi

if ! kubectl get svc frontend -n online-boutique >/dev/null 2>&1; then
    echo "ERROR: frontend Service not found."
    exit 1
fi

if ! kubectl get svc "$PROM_SERVICE" -n sre-observability >/dev/null 2>&1; then
    echo "ERROR: Prometheus Service '$PROM_SERVICE' not found."
    echo "Available services:"
    kubectl get svc -n sre-observability
    exit 1
fi

if ! grep -A1 'name: AUTO_REMEDIATE' \
    kubernetes/resources/controller-deployment.yaml |
    grep -q 'value: "false"'; then
    echo "ERROR: AUTO_REMEDIATE must explicitly be false."
    exit 1
fi

for port in 8080 9090; do
    if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
        echo "ERROR: Port $port is already in use. Stop that process first."
        exit 1
    fi
done

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$ROOT/artifacts/benchmarks/$STAMP"
mkdir -p "$OUT"

FRONTEND_PF_PID=""
PROM_PF_PID=""

cleanup() {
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

echo "===== BENCHMARK CONFIGURATION ====="
echo "Environment: $ENVIRONMENT"
echo "Profile: $PROFILE"
echo "Target: $BASE_URL"
echo "Prometheus: $PROM_URL"
echo "k6 image: $K6_IMAGE"
echo "Output: $OUT"
echo "AUTO_REMEDIATE (manifest): false"

echo
echo "===== START PORT-FORWARDS ====="

kubectl port-forward -n online-boutique svc/frontend 8080:80 \
    >"$OUT/frontend-port-forward.log" 2>&1 &
FRONTEND_PF_PID=$!

kubectl port-forward -n sre-observability "svc/$PROM_SERVICE" 9090:9090 \
    >"$OUT/prometheus-port-forward.log" 2>&1 &
PROM_PF_PID=$!

echo
echo "===== WAIT FOR SERVICES ====="

READY=0

for _ in $(seq 1 30); do
    if kill -0 "$FRONTEND_PF_PID" 2>/dev/null &&
       kill -0 "$PROM_PF_PID" 2>/dev/null &&
       curl -fsS --max-time 5 "$BASE_URL/" -o /dev/null 2>/dev/null &&
       curl -fsS --max-time 5 "$PROM_URL/-/ready" -o /dev/null 2>/dev/null; then
        READY=1
        break
    fi
    sleep 1
done

if [[ "$READY" -ne 1 ]]; then
    echo "ERROR: Frontend or Prometheus is not reachable."
    echo "Frontend port-forward log:"
    cat "$OUT/frontend-port-forward.log" || true
    echo "Prometheus port-forward log:"
    cat "$OUT/prometheus-port-forward.log" || true
    exit 1
fi

echo "Frontend and Prometheus are reachable."

echo
echo "===== PROMETHEUS BEFORE SNAPSHOT ====="

python3 tests/benchmark/collect.py snapshot \
    --prom-url "$PROM_URL" \
    --output "$OUT/prometheus-before.json"

echo
echo "===== RUN K6 PROFILE: $PROFILE ====="

K6_STATUS=0

docker run --rm --network host \
    --user "$(id -u):$(id -g)" \
    -e BASE_URL="$BASE_URL" \
    -v "$ROOT:/work" \
    -w /work \
    "$K6_IMAGE" run \
    --summary-trend-stats="avg,min,med,max,p(90),p(95),p(99)" \
    --summary-export="/work/artifacts/benchmarks/$STAMP/summary.json" \
    "/work/tests/load/$PROFILE.js" || K6_STATUS=$?

echo
echo "===== PROMETHEUS AFTER SNAPSHOT ====="

python3 tests/benchmark/collect.py snapshot \
    --prom-url "$PROM_URL" \
    --output "$OUT/prometheus-after.json" ||
    echo "WARNING: After snapshot returned no metrics."

if [[ ! -s "$OUT/summary.json" ]]; then
    echo "ERROR: k6 summary was not generated."
    echo "k6 exit status: $K6_STATUS"
    exit 1
fi

echo
echo "===== GENERATE BENCHMARK REPORT ====="

python3 tests/benchmark/collect.py report \
    --summary "$OUT/summary.json" \
    --before "$OUT/prometheus-before.json" \
    --after "$OUT/prometheus-after.json" \
    --output-dir "$OUT" \
    --target-url "$BASE_URL" \
    --profile "$PROFILE" \
    --environment "$ENVIRONMENT" \
    --notes "$NOTES"

echo
echo "===== GENERATED BENCHMARK ARTIFACTS ====="

find "$OUT" -maxdepth 1 -type f -printf '%f\n' | sort

echo
if [[ "$K6_STATUS" -ne 0 ]]; then
    echo "WARNING: k6 exited with status $K6_STATUS."
    echo "The report was generated, but k6 thresholds or execution failed."
    exit "$K6_STATUS"
fi

echo "BENCHMARK COMPLETED: $OUT"
