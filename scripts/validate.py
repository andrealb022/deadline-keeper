#!/usr/bin/env python3
"""Validate every skill in skills/ so it loads on Claude Code, claude.ai and other agents.

Checks: frontmatter present, name format, folder == name, description length
(claude.ai limit: 200 chars), only portable frontmatter keys, SKILL.md size,
and that every file referenced as `references/...` exists.
Usage: python3 scripts/validate.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORTABLE_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_DESCRIPTION = 200
MAX_LINES = 500


def top_level_keys(frontmatter: str) -> dict:
    keys = {}
    for line in frontmatter.splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m:
            keys[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return keys


def check(skill_dir: Path) -> list[str]:
    errors = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        return [f"{skill_dir.name}: SKILL.md missing"]
    text = skill_md.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return [f"{skill_dir.name}: frontmatter must start on line 1 between --- markers"]
    keys = top_level_keys(m.group(1))

    name = keys.get("name", "")
    if not NAME_RE.match(name) or len(name) > 64:
        errors.append(f"name '{name}' must be lowercase letters/digits/hyphens, max 64 chars")
    if name != skill_dir.name:
        errors.append(f"name '{name}' must match folder name '{skill_dir.name}'")

    desc = keys.get("description", "")
    if not desc:
        errors.append("description is missing")
    elif len(desc) > MAX_DESCRIPTION:
        errors.append(f"description is {len(desc)} chars; claude.ai allows {MAX_DESCRIPTION}")
    if "<" in desc or ">" in desc:
        errors.append("description must not contain angle brackets")

    extra = set(keys) - PORTABLE_KEYS
    if extra:
        errors.append(f"non-portable frontmatter keys (rejected by claude.ai): {sorted(extra)}")

    lines = text.count("\n") + 1
    if lines > MAX_LINES:
        errors.append(f"SKILL.md has {lines} lines; keep it under {MAX_LINES}")

    for ref in set(re.findall(r"`((?:references|scripts|assets)/[^`]+)`", text)):
        if not (skill_dir / ref).exists():
            errors.append(f"referenced file not found: {ref}")

    return [f"{skill_dir.name}: {e}" for e in errors]


def main() -> int:
    skills = sorted(p for p in (ROOT / "skills").iterdir() if p.is_dir())
    if not skills:
        print("no skills found in skills/")
        return 1
    errors = [e for s in skills for e in check(s)]
    for s in skills:
        if not any(e.startswith(f"{s.name}:") for e in errors):
            print(f"OK  {s.name}")
    for e in errors:
        print(f"ERR {e}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
