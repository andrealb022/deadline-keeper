#!/usr/bin/env bash
# Build dist/<skill>.zip for upload to claude.ai / Claude Desktop (Customize > Skills).
# The zip contains the skill folder itself; test cases (evals/) are left out.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/validate.py
mkdir -p dist
for dir in skills/*/; do
  name="$(basename "$dir")"
  rm -f "dist/$name.zip"
  (cd skills && zip -rq "../dist/$name.zip" "$name" -x "$name/evals/*" "*.DS_Store" "*__pycache__*")
  echo "built dist/$name.zip"
done
