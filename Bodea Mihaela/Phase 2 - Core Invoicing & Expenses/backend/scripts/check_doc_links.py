"""Check every relative Markdown link/image in the project actually resolves on disk.

Documentation rot is invisible until someone clicks. This runs in CI/tests so a moved file cannot
silently break the docs.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]  # backend/scripts/check_doc_links.py -> project root
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
SKIP_DIRS = {".venv", "node_modules", ".tools", ".pgdata", ".run", "__pycache__", "dist"}


def iter_markdown() -> list[Path]:
    files = []
    for path in ROOT.rglob("*.md"):
        parts = set(path.relative_to(ROOT).parts)
        if parts & SKIP_DIRS:
            continue
        files.append(path)
    return sorted(files)


def check() -> list[str]:
    problems: list[str] = []
    for doc in iter_markdown():
        text = doc.read_text(encoding="utf-8")
        for raw in LINK.findall(text):
            target = raw.split("#", 1)[0]
            if not target or target.startswith(("http://", "https://", "mailto:", "tel:")):
                continue
            resolved = (doc.parent / unquote(target)).resolve()
            if not resolved.exists():
                problems.append(f"{doc.relative_to(ROOT)} -> {raw}  (resolved: {resolved})")
    return problems


if __name__ == "__main__":
    issues = check()
    if issues:
        print(f"{len(issues)} broken link(s):")
        for issue in issues:
            print(f"  {issue}")
        sys.exit(1)
    print(f"OK: all relative links resolve ({len(iter_markdown())} markdown files)")
