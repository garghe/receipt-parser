#!/usr/bin/env bash
# Build the submission zip and check it before you upload.
#
#   ./package.sh
#
# Produces dist/receipt-parser.zip with SKILL.md at the root, excluding the
# virtualenv, git history, databases and your .env.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
[ -x .venv/bin/python ] && PYTHON=.venv/bin/python

exec "$PYTHON" - "$@" <<'PYEOF'
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path.cwd()
OUT = ROOT / "dist" / "receipt-parser.zip"
LIMIT_MB = 50

# Never ship: local state, secrets, build leftovers, the packaging script itself.
EXCLUDED_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "dist", ".idea", ".vscode",
                 "logo"}  # the logo goes in the listing form, not in the skill
EXCLUDED_NAMES = {".env", ".DS_Store", "package.sh"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".db", ".db-wal", ".db-shm", ".db-journal", ".zip"}


def included(path: Path) -> bool:
    relative = path.relative_to(ROOT)
    if any(part in EXCLUDED_DIRS for part in relative.parts):
        return False
    if path.name in EXCLUDED_NAMES or path.suffix in EXCLUDED_SUFFIXES:
        return False
    return True


def check_skill_md() -> list[str]:
    """The upload is rejected without SKILL.md and valid frontmatter."""
    problems = []
    skill = ROOT / "SKILL.md"
    if not skill.exists():
        return ["SKILL.md is missing from the repository root."]

    text = skill.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return ["SKILL.md has no YAML frontmatter block (--- ... --- at the very top)."]

    frontmatter = match.group(1)
    fields = {}
    for line in frontmatter.splitlines():
        if ":" in line and not line.startswith((" ", "\t", "#")):
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()

    name = fields.get("name", "")
    description = fields.get("description", "")

    if not name:
        problems.append("Frontmatter has no 'name'.")
    elif not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
        problems.append(f"Frontmatter name {name!r} should be lowercase words joined by hyphens.")

    if not description:
        problems.append("Frontmatter has no 'description'.")
    elif len(description) < 40:
        problems.append("The description is very short; it is what a buyer reads to decide.")
    elif len(description) > 1024:
        problems.append(f"The description is {len(description)} characters; keep it under 1024.")

    return problems


problems = check_skill_md()

files = sorted(p for p in ROOT.rglob("*") if p.is_file() and included(p))
if not files:
    problems.append("No files to package.")

OUT.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as archive:
    for path in files:
        archive.write(path, path.relative_to(ROOT).as_posix())

size_mb = OUT.stat().st_size / 1024 / 1024
if size_mb > LIMIT_MB:
    problems.append(f"The zip is {size_mb:.1f} MB, over the {LIMIT_MB} MB upload limit.")

with zipfile.ZipFile(OUT) as archive:
    names = archive.namelist()
if "SKILL.md" not in names:
    problems.append("SKILL.md is not at the root of the zip.")

print(f"{OUT.relative_to(ROOT)}  -  {len(names)} files, {size_mb:.2f} MB")
print()
for name in names:
    print(f"  {name}")
print()

leaked = [n for n in names if n.endswith((".env", ".db")) or n.startswith((".git/", ".venv/"))]
if leaked:
    problems.append(f"These should not be in the zip: {', '.join(leaked)}")

if problems:
    print("NOT READY TO UPLOAD:")
    for problem in problems:
        print(f"  - {problem}")
    sys.exit(1)

print("Ready to upload.")
PYEOF
