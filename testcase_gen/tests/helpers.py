"""Shared test helpers: fake LLM client, gold loaders, story inputs."""
from __future__ import annotations

import contextlib
import json
from pathlib import Path

from testcase_gen.agent.config import load_config
from testcase_gen.agent.llm import FakeAdapter, LLMClient
from testcase_gen.agent.trace import Trace
from testcase_gen.tests.conftest import GOLD_DIR, PKG

GOLD_EVAL = PKG / "eval" / "gold"


def fake_client(tmp_path, adapter: FakeAdapter | None = None, **llm_over) -> LLMClient:
    cfg = load_config(overrides={"llm": {"provider": "fake", **llm_over}})
    return LLMClient(cfg, adapter or FakeAdapter(), Trace("test", tmp_path / "trace.jsonl"))


def gold_file(story: str) -> dict:
    return json.loads((GOLD_DIR / f"{story}-testcases.json").read_text(encoding="utf-8"))


def gold_eval(name: str) -> dict:
    return json.loads((GOLD_EVAL / f"{name}.json").read_text(encoding="utf-8"))


def story_input(key: str) -> dict:
    """Story input built from the Jira file with the real story reader."""
    from testcase_gen.agent import read_story
    return read_story.read_one(PKG / "knowledge" / "jira" / "aurora-jira-stories-real.json", key,
                               knowledge_root=PKG / "knowledge")


class WriteBlocked(AssertionError):
    pass


@contextlib.contextmanager
def no_writes_under(*dirs):
    """Fail on any file write, folder creation, replace or copy under `dirs` (postgres mode writes no files).

    Patches the write paths the agent uses: Path.write_text / write_bytes / mkdir / open (write modes),
    builtins.open (write modes), os.replace, shutil.copyfile, Path.replace and openpyxl Workbook.save.
    Reads and writes anywhere else work as normal."""
    import builtins
    import os
    import shutil
    from unittest import mock

    import openpyxl

    roots = [Path(d).resolve() for d in dirs]

    def guarded(target) -> bool:
        try:
            p = Path(target).resolve()
        except (TypeError, ValueError, OSError):
            return False
        return any(p == r or r in p.parents for r in roots)

    def check(target, what):
        if guarded(target):
            raise WriteBlocked(f"{what} under a guarded folder: {target}")

    def writing(mode) -> bool:
        return any(c in str(mode) for c in "wax+")

    real_open, real_path_open = builtins.open, Path.open
    real_wt, real_wb, real_mkdir, real_replace = Path.write_text, Path.write_bytes, Path.mkdir, Path.replace
    real_os_replace, real_copy, real_save = os.replace, shutil.copyfile, openpyxl.Workbook.save

    def b_open(file, mode="r", *a, **k):
        if writing(mode) and isinstance(file, (str, bytes, os.PathLike)):
            check(file, f"open({mode!r})")
        return real_open(file, mode, *a, **k)

    def p_open(self, mode="r", *a, **k):
        if writing(mode):
            check(self, f"Path.open({mode!r})")
        return real_path_open(self, mode, *a, **k)

    def p_wt(self, *a, **k):
        check(self, "write_text")
        return real_wt(self, *a, **k)

    def p_wb(self, *a, **k):
        check(self, "write_bytes")
        return real_wb(self, *a, **k)

    def p_mkdir(self, *a, **k):
        check(self, "mkdir")
        return real_mkdir(self, *a, **k)

    def p_replace(self, target):
        check(target, "replace")
        return real_replace(self, target)

    def os_replace(src, dst, *a, **k):
        check(dst, "os.replace")
        return real_os_replace(src, dst, *a, **k)

    def copyfile(src, dst, *a, **k):
        check(dst, "copyfile")
        return real_copy(src, dst, *a, **k)

    def wb_save(self, filename):
        check(filename, "Workbook.save")
        return real_save(self, filename)

    with mock.patch.object(builtins, "open", b_open), mock.patch.object(Path, "open", p_open), \
            mock.patch.object(Path, "write_text", p_wt), mock.patch.object(Path, "write_bytes", p_wb), \
            mock.patch.object(Path, "mkdir", p_mkdir), mock.patch.object(Path, "replace", p_replace), \
            mock.patch.object(os, "replace", os_replace), mock.patch.object(shutil, "copyfile", copyfile), \
            mock.patch.object(openpyxl.Workbook, "save", wb_save):
        yield
