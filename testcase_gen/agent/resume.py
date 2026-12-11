"""Resume a stopped story from its trace on disk.

Every LLM call is already appended to <out>/<story>/trace/<run_id>.jsonl as soon as it returns.
When a story is started again with resume on, `ReplayIndex` lets the client answer a call from
that file instead of calling the model, as long as the call is exactly the same one (same step,
model and messages, compared in their masked form). Earlier steps therefore replay the saved answers, their outputs feed the next
prompts unchanged, and the first call that was never made goes to the model. Only where each
record sits in the file is kept in memory; the record itself is read back from disk when needed.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


from testcase_gen.agent.trace import redact

REDACTION_MARKS = ("[EMAIL]", "[REDACTED:")


def call_key(step: str, model: str, messages: list[dict]) -> str:
    """Key of one call. The trace holds prompts with secrets and emails masked, so the key is taken
    from the masked form; masking again is a no-op for prompts read back from the trace."""
    text = redact(json.dumps([step, model, messages], ensure_ascii=False, sort_keys=True))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def replay_key(rec: dict) -> str | None:
    """call_key of a saved record, or None when it must not be replayed: replayed itself, no prompt or
    answer saved, or an answer that was masked (not what the model said, so the call is made again)."""
    if not isinstance(rec, dict) or rec.get("replayed") or "messages" not in rec or "response" not in rec:
        return None
    if any(m in (rec["response"] or "") for m in REDACTION_MARKS):
        return None
    return call_key(rec.get("step"), rec.get("model"), rec["messages"])


class ReplayIndex:
    def __init__(self, trace_dir: str | Path):
        self._where: dict[str, list[tuple[Path, int]]] = {}
        self.size = 0
        for tf in sorted(Path(trace_dir).glob("*.jsonl")):
            with open(tf, "rb") as fh:
                while True:
                    pos = fh.tell()
                    line = fh.readline()
                    if not line:
                        break
                    if not line.strip():
                        continue
                    try:
                        rec = json.loads(line)
                    except json.JSONDecodeError:  # a line cut off when the process stopped
                        continue
                    key = replay_key(rec)
                    if key is None:
                        continue
                    self._where.setdefault(key, []).append((tf, pos))
                    self.size += 1

    @classmethod
    def from_records(cls, records) -> "ReplayIndex":
        """The same index over saved records (dicts, in trace order) instead of trace files, e.g. database rows.
        Records are kept as given; `take` returns them in the same order and each one once."""
        self = cls.__new__(cls)
        self._where, self.size, self._records = {}, 0, []
        for rec in records:
            key = replay_key(rec)
            if key is None:
                continue
            self._records.append(rec)
            self._where.setdefault(key, []).append((None, len(self._records) - 1))
            self.size += 1
        return self

    def take(self, step: str, model: str, messages: list[dict]) -> dict | None:
        """The saved record for this exact call (each saved record is used once), or None."""
        hits = self._where.get(call_key(step, model, messages))
        if not hits:
            return None
        tf, pos = hits.pop(0)
        if tf is None:
            return dict(self._records[pos])
        with open(tf, "rb") as fh:
            fh.seek(pos)
            return json.loads(fh.readline())
