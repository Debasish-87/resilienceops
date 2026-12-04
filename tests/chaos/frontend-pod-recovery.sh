#!/usr/bin/env bash
set -Eeuo pipefail

NAMESPACE="online-boutique"
DEPLOYMENT="frontend"
SELECTOR="app=frontend"
EXPECTED_CONTEXT="kind-sre-lab"
TIMEOUT=180

CONTEXT="$(kubectl config current-context)"
[[ "$CONTEXT" == "$EXPECTED_CONTEXT" ]] || {
  echo "ERROR: Wrong Kubernetes context: $CONTEXT"
  exit 1
}

DESIRED="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" \
  -o jsonpath='{.spec.replicas}')"

READY="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" \
  -o jsonpath='{.status.readyReplicas}')"

if [[ "$DESIRED" -lt 2 || "$READY" != "$DESIRED" ]]; then
  echo "ERROR: Frontend must be fully healthy with at least 2 replicas."
  exit 1
fi

POD="$(kubectl get pods -n "$NAMESPACE" -l "$SELECTOR" \
  --field-selector=status.phase=Running \
  -o jsonpath='{.items[0].metadata.name}')"

[[ -n "$POD" ]] || {
  echo "ERROR: No running frontend pod found."
  exit 1
}

echo "===== CHAOS EXPERIMENT ====="
echo "Context: $CONTEXT"
echo "Deployment: $DEPLOYMENT"
echo "Desired replicas: $DESIRED"
echo "Original pod: $POD"

START_MS="$(date +%s%3N)"

kubectl delete pod "$POD" -n "$NAMESPACE" --wait=false

echo
echo "Waiting for automatic Kubernetes recovery..."

while true; do
  NOW_MS="$(date +%s%3N)"
  ELAPSED_MS=$((NOW_MS - START_MS))

  READY="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE" \
    -o jsonpath='{.status.readyReplicas}' 2>/dev/null || echo 0)"

  OLD_POD="$(kubectl get pod "$POD" -n "$NAMESPACE" \
    --ignore-not-found -o name 2>/dev/null || true)"

  if [[ "$READY" == "$DESIRED" && -z "$OLD_POD" ]]; then
    echo
    echo "SUCCESS: Frontend recovered."
    echo "Recovery time: ${ELAPSED_MS} ms"
    kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE"
    kubectl get pods -n "$NAMESPACE" -l "$SELECTOR" -o wide
    exit 0
  fi

  if (( ELAPSED_MS >= TIMEOUT * 1000 )); then
    echo "FAILURE: Recovery exceeded ${TIMEOUT}s."
    kubectl get pods -n "$NAMESPACE" -l "$SELECTOR"
    exit 1
  fi

  sleep 1
done
