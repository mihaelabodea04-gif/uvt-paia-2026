from __future__ import annotations

import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND / "scripts"))

from check_doc_links import check, iter_markdown  # noqa: E402


def test_documentation_has_no_broken_relative_links():
    """Images and cross-references in docs are the easiest thing to break when files move."""
    problems = check()
    assert problems == [], "Broken documentation links:\n" + "\n".join(problems)


def test_doc_link_checker_actually_sees_the_docs():
    """Guards the guard: an empty file list would make the link check pass vacuously."""
    files = iter_markdown()
    names = {path.name for path in files}
    assert "README.md" in names
    assert "phase1-foundation-auth-analysis.md" in names
    assert any(name == "README.md" for name in names)
