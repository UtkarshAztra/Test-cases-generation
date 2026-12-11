"""Knowledge loader: page docs by label, common docs, playbook, decisions, examples."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parents[1] / "knowledge"

# assumption ID prefix per page label (Phase 0: "Login A1", "SP A1")
PAGE_PREFIX = {"login": "Login", "supply-protection": "SP"}
TYPE_LABELS = {
    "Smoke": ["smoke"], "Functional (UI behaviour)": ["functional", "positive"], "Form validation": ["validation"],
    "Negative input": ["negative"], "Boundary value": ["boundary"], "Equivalence partitioning": ["equivalence"],
    "UI flow": ["flow"], "UI states and messages": ["ui-state"], "Visual / layout": ["layout", "visual"],
    "Accessibility": ["accessibility"], "Responsive": ["responsive"], "Cross-browser": ["cross-browser"],
    "Display formats / localization": ["format", "localization"],
}
# test-data.md section heading per page label
TEST_DATA_HEADING = {"login": "Login page", "supply-protection": "Supply Protection page"}


def knowledge_hash(root: str | Path = DEFAULT_ROOT, decisions_files: dict[str, bytes] | None = None) -> str:
    """Hash of the generation inputs. `decisions_files` (decisions kept in the database): {relative path:
    exact bytes} for decisions/decisions.json and decisions/decisions.md, used instead of those files on
    disk at the same sort place, so the value equals the files-mode value for the same files."""
    h = hashlib.sha256()
    root = Path(root)
    entries = []
    for p in sorted(x for x in root.rglob("*") if x.is_file()):
        rel = p.relative_to(root).as_posix()
        if rel.startswith("decisions/questions") or rel.startswith("decisions/id_registry"):
            continue  # Part C bookkeeping does not change generation inputs
        if decisions_files is not None and rel.startswith("decisions/decisions"):
            continue
        entries.append((root / rel, rel, None))
    for rel, body in (decisions_files or {}).items():
        entries.append((root / rel, rel, body))
    for path, rel, body in sorted(entries, key=lambda e: e[0]):
        h.update(rel.encode())
        h.update(path.read_bytes() if body is None else body)
    return h.hexdigest()[:16]


def split_sections(md: str, level: int = 2) -> dict[str, str]:
    """{heading: body} for headings of exactly `level` (#'s); text before the first heading is ''."""
    out: dict[str, str] = {}
    cur, buf = "", []
    pat = re.compile(rf"^{'#' * level}\s+(.+?)\s*$")
    for line in md.splitlines():
        m = pat.match(line)
        if m and not line.startswith("#" * (level + 1)):
            out[cur] = "\n".join(buf).strip()
            cur, buf = m.group(1), []
        else:
            buf.append(line)
    out[cur] = "\n".join(buf).strip()
    return out


@dataclass
class PageDoc:
    label: str
    text: str
    sections: dict[str, str]
    assumptions: list[dict] = field(default_factory=list)   # [{"id": "Login A1", "text": ...}]
    path: Path | None = None


class Knowledge:
    def __init__(self, root: str | Path = DEFAULT_ROOT, store=None):
        """`store`: where decisions and questions live. None or a FileStore = the files under root/decisions
        (as always); a database store = its rows (storage.backend = postgres)."""
        self.root = Path(root)
        self.store = store if store is not None and store.kind != "files" else None

    # --- page docs -------------------------------------------------------
    def has_page(self, label: str) -> bool:
        return (self.root / "ui_docs" / label / "page.md").exists()

    def page_doc(self, label: str) -> PageDoc:
        p = self.root / "ui_docs" / label / "page.md"
        text = p.read_text(encoding="utf-8")
        secs = split_sections(text)
        prefix = PAGE_PREFIX.get(label, label.replace("-", " ").title())
        assumptions = []
        for m in re.finditer(r"^- \*\*A(\d+)\.?(.*?)\*\*\s*(.*)$", secs.get("Assumptions", ""), re.M):
            note = m.group(2).strip(" .")
            assumptions.append({"id": f"{prefix} A{m.group(1)}",
                                "text": ((note + ". ") if note else "") + m.group(3).strip(),
                                "source": f"ui_docs/{label}/page.md#Assumptions"})
        return PageDoc(label, text, secs, assumptions, p)

    def screens(self, label: str) -> list[str]:
        d = self.root / "ui_docs" / label / "screens"
        return sorted(x.name for x in d.glob("*")) if d.exists() else []

    # --- common docs -----------------------------------------------------
    def ui_common(self, name: str) -> str:
        return (self.root / "ui_common" / f"{name}.md").read_text(encoding="utf-8")

    def ui_patterns_for(self, page: PageDoc) -> str:
        """ui-patterns.md: app shell + the sections whose topic the page doc mentions."""
        secs = split_sections(self.ui_common("ui-patterns"))
        low = page.text.lower()
        keep = []
        for head, body in secs.items():
            if not head:
                continue
            topic = re.sub(r"^\d+\.\s*", "", head).lower()
            words = [w for w in re.findall(r"[a-z]+", topic) if len(w) > 3]
            if head.startswith("1.") or head == "Assumptions" or any(w in low for w in words):
                keep.append(f"## {head}\n{body}")
        return "\n\n".join(keep)

    def test_data_for(self, label: str) -> str:
        secs = split_sections(self.ui_common("test-data"))
        head = TEST_DATA_HEADING.get(label)
        body = secs.get(head, "") if head else ""
        roles = secs.get("Roles", "")
        return (f"## {head}\n{body}" if body else "") + (f"\n\n## Roles\n{roles}" if roles and head != "Roles" else "")

    def requirements_for(self, story_key: str, acs_text: str) -> str:
        """Lines of requirements-index.md for the [RI-...] references used by the story."""
        refs = set(re.findall(r"\[(RI-[^\]]+)\]", acs_text))
        lines = [ln for ln in self.ui_common("requirements-index").splitlines()
                 if any(r in ln for r in refs)]
        return "\n".join(lines)

    def known_ri_refs(self) -> set[str]:
        return set(re.findall(r"RI-[A-Za-z]+-\d+", self.ui_common("requirements-index")))

    # --- playbook / settings ---------------------------------------------
    def playbook(self, part: str) -> str:
        return (self.root / "playbook" / f"{part}.md").read_text(encoding="utf-8")

    # --- decisions --------------------------------------------------------
    def all_decisions(self) -> list[dict]:
        if self.store is not None:
            return self.store.decisions()
        p = self.root / "decisions" / "decisions.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []

    def decisions(self, story: str | None = None, page: str | None = None) -> list[dict]:
        out = []
        for d in self.all_decisions():
            if story is None and page is None:
                out.append(d)
            elif (story and story in d.get("stories", [])) or (page and page in d.get("pages", []) and not d.get("stories")):
                out.append(d)
        return out

    def questions(self) -> list[dict]:
        if self.store is not None:
            return self.store.questions()
        p = self.root / "decisions" / "questions.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []

    # --- previous cases (style examples only) ----------------------------
    def previous_cases(self) -> list[dict]:
        out = []
        for p in sorted((self.root / "previous_test_cases").glob("*.json")):
            out.extend(json.loads(p.read_text(encoding="utf-8")).get("test_cases", []))
        return out

    def pick_examples(self, page_label: str, ui_types: list[str], n: int = 3) -> list[dict]:
        """score = 2*[same page label] + |ui-type labels overlap|; ties by id. Deterministic.

        Previous cases carry labels (smoke, boundary, ...) not UI type names, so UI types
        are mapped to their label words first."""
        want = set()
        for t in ui_types:
            want |= set(TYPE_LABELS.get(t, [t.lower()]))

        def cid(c):
            return str(c.get("id") or c.get("entity_key") or "")

        def score(c):
            labels = {str(x).lower() for x in c.get("labels", [])}
            types = {str(t).lower() for t in c.get("ui_test_types", [])}
            return 2 * (page_label.lower() in labels) + len(want & (labels | types))
        ranked = sorted(self.previous_cases(), key=lambda c: (-score(c), cid(c)))
        return [dict(c, id=cid(c)) for c in ranked[:n]]

def page_doc(label: str, root: str | Path = DEFAULT_ROOT) -> PageDoc:
    return Knowledge(root).page_doc(label)


def pick_examples(page_label: str, ui_types: list[str], n: int = 3, root: str | Path = DEFAULT_ROOT) -> list[dict]:
    return Knowledge(root).pick_examples(page_label, ui_types, n)
