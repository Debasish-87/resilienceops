#!/usr/bin/env bash
set -Eeuo pipefail

EXPECTED_CONTEXT="kind-sre-lab"
NAMESPACE="online-boutique"
DEPLOYMENT="frontend"
SELECTOR="app=frontend"
TIMEOUT=180

if [[ "${1:-}" != "--confirm-remediation" ]]; then
  echo "Refusing to run: this experiment can trigger Pod eviction."
  echo "Run explicitly with: $0 --confirm-remediation"
  exit 2
fi

CONTEXT="$(kubectl config current-context)"
[[ "$CONTEXT" == "$EXPECTED_CONTEXT" ]] || {
  echo "ERROR: Wrong Kubernetes context: $CONTEXT"
  exit 1
}

AUTO="$(kubectl get deployment resilience-controller -n sre-platform   -o jsonpath='{.spec.template.spec.containers[0].env[?(@.name=="AUTO_REMEDIATE")].value}')"

[[ "$AUTO" == "true" ]] || {
  echo "ERROR: Controller AUTO_REMEDIATE is not enabled."
  exit 1
}

DESIRED="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE"   -o jsonpath='{.spec.replicas}')"
READY="$(kubectl get deployment "$DEPLOYMENT" -n "$NAMESPACE"   -o jsonpath='{.status.readyReplicas}')"

[[ "$DESIRED" -ge 2 && "$READY" == "$DESIRED" ]] || {
  echo "ERROR: Frontend must have at least 2 healthy replicas."
  exit 1
}

echo "Preflight passed."
echo "This script does not delete a Pod itself."
echo "Trigger a controlled unhealthy state separately only after reviewing PDB."
echo "Then inspect controller audit events and recovery metrics."
