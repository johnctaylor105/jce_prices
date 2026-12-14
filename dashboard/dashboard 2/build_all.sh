#!/usr/bin/env bash
# Rebuild every data file the JSE heatmap dashboard uses, from this repo's data/ folder.
# Run from the repository root:  bash dashboard/build_all.sh [output_dir]
# Output goes to output_dir (default dashboard/out): 18 JSON files.
# Python 3 standard library only.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-$ROOT/dashboard/out}"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
cd "$ROOT/dashboard/scripts"
python3 -I build_heatmap.py "$ROOT" "$OUT/jse_day.json"
python3 -I build_periods.py "$ROOT" "$OUT"
python3 -I build_ohlc_groups.py "$ROOT" "$OUT"
ls -la "$OUT"
