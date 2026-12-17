#!/bin/sh
# Run after deploying each policy. Drift or a failed policy read fails this gate.
set -eu
if [ "$#" -ne 2 ]; then
    echo "usage: sh openshell/check_plan_b_policy.sh WEB_SANDBOX AI_SANDBOX" >&2
    exit 2
fi
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
for name in "$@"; do
    openshell policy get "$name" --base --output json >"$work/base"
    openshell policy get "$name" --full --output json >"$work/full"
    python3 - "$work/base" "$work/full" <<'PY'
import json
import sys
from pathlib import Path

base, full = [json.loads(Path(name).read_text(encoding="utf-8")) for name in sys.argv[1:]]
if base != full:
    raise SystemExit("Effective policy differs from the base policy")
PY
done
