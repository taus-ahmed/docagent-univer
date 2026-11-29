#!/usr/bin/env bash
# RUN T7: the backend suite in batches (one process per batch) - the machine
# ran out of memory running it as one process in T6. Usage:
#   bash tools/run_suite_batches.sh <out-file>
OUT=${1:-local_docs/t7/suite.txt}
PY=backend/.venv/Scripts/python.exe
: > "$OUT"
run() {
  local name=$1; shift
  local line
  line=$(timeout 3000 $PY -m pytest "$@" -q -p no:cacheprovider --no-header -rfE 2>&1 | grep -E "^(FAILED|ERROR)|passed|failed|error|no tests ran" | tail -15)
  printf '### %s\n%s\n' "$name" "$line" >> "$OUT"
}
for d in tests/*/; do
  d=${d%/}
  case $d in tests/__pycache__|tests/fixtures|tests/gold|tests/golden|tests/llm_cache|tests/out|tests/reports|tests/test_pdfs) continue;; esac
  ls $d/test_*.py >/dev/null 2>&1 || ls $d/*/test_*.py >/dev/null 2>&1 || continue
  run "$d" "$d"
done
files=(tests/test_*.py)
n=${#files[@]}
for ((i=0;i<n;i+=30)); do
  run "top-level $((i+1))-$((i+30>n?n:i+30))" "${files[@]:i:30}"
done
echo DONE >> "$OUT"
