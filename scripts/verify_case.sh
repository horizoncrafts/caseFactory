#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 || (${2:-} != "" && ${2:-} != --compose) ]]; then
  echo "Usage: bash scripts/verify_case.sh CASE [--compose]" >&2
  exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
case_dir=$(cd -- "$1" 2>/dev/null && pwd) || case_dir=$(cd -- "$root/cases/$1" && pwd)
python="$root/.venv/bin/python"
cd -- "$root"
CASE_DIR="$case_dir" "$python" -m pytest -q tests/test_cases.py

for mockup in "$case_dir"/mockups/*/; do
  service=$(basename "$mockup")
  (cd -- "$mockup" && MOCKUP_DATA_DIR="$case_dir/data/$service" "$python" -m pytest -q)
done

if [[ ${2:-} == --compose ]]; then
  compose=(docker compose --project-directory "$case_dir" -f "$case_dir/compose.yaml" -p "case-check-$$-$RANDOM")
  "${compose[@]}" config --quiet
  trap '"${compose[@]}" down' EXIT
  if ! "${compose[@]}" up --build --wait --wait-timeout 90; then
    "${compose[@]}" logs --no-color --tail 60
    exit 1
  fi
  CASE_DIR="$case_dir" CASE_COMPOSE_RUNNING=1 "$python" -m pytest -q tests/test_cases.py::test_cases
else
  echo "Native checks passed. Use --compose to also verify container startup."
fi
