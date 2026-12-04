#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="$ROOT/.venv/bin/python"
[[ -x "$PYTHON" ]] || PYTHON=python3

echo "===== 1. PYTHON SYNTAX ====="
"$PYTHON" -m py_compile \
  controller/app/main.py \
  controller/app/metrics.py \
  controller/tests/test_controller.py \
  controller/tests/test_metrics.py \
  controller/tests/test_remediation_workflow.py

echo
echo "===== 2. ALL CONTROLLER TESTS ====="
PYTHONPATH=controller "$PYTHON" \
  -m unittest discover -s controller/tests -v

echo
echo "===== 3. SHELL SYNTAX ====="
while IFS= read -r -d '' file; do
  bash -n "$file"
  echo "PASS: $file"
done < <(find tests -name '*.sh' -print0)

echo
echo "===== 4. KUBERNETES YAML SYNTAX ====="
"$PYTHON" - <<'PYTHON'
from pathlib import Path
import yaml

files = sorted(Path("kubernetes").rglob("*.yaml"))

for path in files:
    with path.open() as stream:
        list(yaml.safe_load_all(stream))
    print(f"PASS: {path}")

print(f"Validated {len(files)} YAML files.")
PYTHON

echo
echo "===== 5. REMEDIATION SAFETY DEFAULT ====="
python3 - <<'PYVERIFY'
import yaml
from pathlib import Path

path = Path("kubernetes/resources/controller-deployment.yaml")
document = yaml.safe_load(path.read_text())

containers = document["spec"]["template"]["spec"]["containers"]
env_vars = {
    item["name"]: item.get("value")
    for container in containers
    for item in container.get("env", [])
}

value = env_vars.get("AUTO_REMEDIATE")
if value != "false":
    raise SystemExit(
        f"FAIL: AUTO_REMEDIATE must be false, found {value!r}"
    )

print("PASS: AUTO_REMEDIATE=false")
PYVERIFY

echo
echo "===== VALIDATION COMPLETE ====="
