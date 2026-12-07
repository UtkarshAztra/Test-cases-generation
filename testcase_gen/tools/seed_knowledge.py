"""One-time copy of the Phase 0 sources in My_docs into testcase_gen/knowledge.

The agent never reads My_docs at runtime (only seeding and eval do).
Usage:  python -m testcase_gen.tools.seed_knowledge [--check]
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "My_docs"
PKG = REPO / "testcase_gen"
CTX = SRC / "testcase-gen-agent" / "context"
PHASE0 = SRC / "Agent-TestCase-Gen" / "phase0"

COPIES: list[tuple[Path, Path]] = [
    (PHASE0 / "jira-input" / "aurora-jira-stories-real.json", PKG / "knowledge/jira/aurora-jira-stories-real.json"),
    (CTX / "pages" / "login.md", PKG / "knowledge/ui_docs/login/page.md"),
    (CTX / "pages" / "supply-protection.md", PKG / "knowledge/ui_docs/supply-protection/page.md"),
    (PHASE0 / "knowledge/previous_test_cases/aurora-previous-test-cases.json",
     PKG / "knowledge/previous_test_cases/aurora-previous-test-cases.json"),
    (SRC / "qmerty-demo-settings" / "qmetry-demo-settings.json", PKG / "config/qmetry_settings.json"),
    (SRC / "qmerty-demo-settings" / "qmetry-import-template.xlsx", PKG / "config/qmetry-import-template.xlsx"),
] + [(CTX / f"{n}.md", PKG / f"knowledge/ui_common/{n}.md")
     for n in ("app-overview", "pages-index", "ui-patterns", "glossary", "requirements-index", "test-data")]

PAGE_PREFIXES = {"login": "login", "supply-protection": "supply-protection"}


def screenshot_copies() -> list[tuple[Path, Path]]:
    out = []
    for f in sorted((CTX / "screenshots").iterdir()):
        label = next((lab for pre, lab in PAGE_PREFIXES.items() if f.name.startswith(pre + "-")), None)
        dest = PKG / ("knowledge/ui_docs/%s/screens" % label if label else "knowledge/ui_common/screens") / f.name
        if not label:
            print(f"  (no page prefix) {f.name} -> ui_common/screens/")
        out.append((f, dest))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="exit 1 if any destination differs from its source")
    a = ap.parse_args(argv)
    pairs = COPIES + screenshot_copies()
    bad = 0
    for src, dst in pairs:
        if not src.exists():
            print(f"MISSING SOURCE {src.relative_to(REPO)}")
            bad += 1
            continue
        if a.check:
            if not dst.exists() or dst.read_bytes() != src.read_bytes():
                print(f"DIFFERS {dst.relative_to(REPO)}")
                bad += 1
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
    if not a.check:
        print(f"copied {len(pairs) - bad} files")
    else:
        print("OK" if not bad else f"{bad} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
