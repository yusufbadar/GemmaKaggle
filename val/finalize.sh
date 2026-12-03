#!/bin/bash
# Usage: finalize.sh <bundle_dir> <out_dir>
# Validates with the real compiler, builds a deterministic submission.zip, re-validates the
# extracted zip, and runs the three mock dry runs through the real agent loop.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/val/.venv/bin/python"
B="$1"; OUT="$2"
mkdir -p "$OUT"
rc=0
echo "##### validate + zip"
"$PY" "$ROOT/val/validate_bundle.py" "$B" --zip "$OUT/submission.zip" > "$OUT/validate.log" 2>&1 || rc=1
tail -12 "$OUT/validate.log"
for mode in happy silent noedit; do
  echo "##### dryrun $mode"
  "$PY" "$ROOT/val/dryrun.py" "$B" --mode "$mode" > "$OUT/dryrun_$mode.log" 2>&1
  code=$?
  grep -E "^=== mode|^DRYRUN" "$OUT/dryrun_$mode.log"
  if [ "$mode" = "happy" ] && [ $code -ne 0 ]; then rc=1; fi
done
echo "##### zip listing"
unzip -l "$OUT/submission.zip"
shasum -a 256 "$OUT/submission.zip"
echo "FINALIZE_RC=$rc"
exit $rc
