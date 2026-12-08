#!/usr/bin/env bash
# Build dist/<skill>.zip for upload to claude.ai / Claude Desktop (Customize > Skills).
# The zip contains the skill folder itself; test cases (evals/) are left out.
# dist/agensi/<skill>.zip is the same skill for Agensi, with SKILL.md at the zip root.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/validate.py
mkdir -p dist
for dir in skills/*/; do
  name="$(basename "$dir")"
  rm -f "dist/$name.zip"
  (cd skills && zip -rq "../dist/$name.zip" "$name" -x "$name/evals/*" "*.DS_Store" "*__pycache__*")
  mkdir -p dist/agensi
  rm -f "dist/agensi/$name.zip"
  # Agensi wants SKILL.md at the zip root, with the licence inside
  (cd "skills/$name" && zip -rq "../../dist/agensi/$name.zip" . -x "evals/*" "*.DS_Store" "*__pycache__*")
  zip -jq "dist/agensi/$name.zip" LICENSE
  echo "built dist/$name.zip and dist/agensi/$name.zip"
done
