"""StoryResult: everything Part A produces for one story (input to the exporter)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class StoryResult:
    story: dict                                   # story input (story_input schema)
    cases: list[dict]                             # final test cases (test_case schema)
    acs: dict[str, str]                           # {"AC1": "text", ...}
    page_model: dict = field(default_factory=dict)
    ui_map: dict = field(default_factory=lambda: {"names": {}, "assumptions": [], "questions": []})
    plan: dict | None = None                      # {"ui_types": [...], "outline": [...], "usability_checklist": [...]}
    review: dict | None = None                    # final review_result
    review_rounds: list[dict] = field(default_factory=list)  # [{"round", "rule_issues", "flags", "quality_issues"}]
    issues: list = field(default_factory=list)    # final rule-checker issues (Issue tuples or dicts)
    open_flags: list[dict] = field(default_factory=list)     # [{"flag", "detail", "action"}]
    not_written: list[dict] = field(default_factory=list)    # [{"what", "why"}]
    decisions_applied: list[str] = field(default_factory=list)   # ["D-001", ...]
    decision_texts: dict[str, str] = field(default_factory=dict)  # {"D-001": "text"}
    warnings: list[str] = field(default_factory=list)
    questions: list[dict] = field(default_factory=list)
    changes: dict | None = None                   # diff vs previous version (Part C)
    knowledge_hash: str = ""
    config_hash: str = ""
    prompt_hashes: dict[str, str] = field(default_factory=dict)
    model: str = ""
    generated: str = field(default_factory=lambda: date.today().isoformat())
    note: str | None = None

    @property
    def key(self) -> str:
        return self.story["key"]

    @property
    def summary(self) -> str:
        return self.story.get("summary", "")

    @classmethod
    def from_testcase_file(cls, d: dict, story_input: dict | None = None) -> "StoryResult":
        """Build from a <story>-testcases.json (gold or agent output)."""
        story = story_input or {"key": d["story"], "summary": d.get("story_summary", ""),
                                "acceptance_criteria": [{"id": k, "text": v}
                                                        for k, v in d["acceptance_criteria"].items()]}
        plan = None
        if d.get("ui_type_plan"):
            plan = {"ui_types": d["ui_type_plan"], "outline": d.get("outline", [])}
        return cls(story=story, cases=d["test_cases"], acs=dict(d["acceptance_criteria"]),
                   page_model=d.get("page_model") or {}, plan=plan, review=d.get("review"),
                   open_flags=d.get("open_flags") or [], not_written=d.get("not_written") or [],
                   decisions_applied=d.get("decisions_applied") or [], warnings=d.get("warnings") or [],
                   questions=d.get("questions") or [], knowledge_hash=d.get("knowledge_hash", ""),
                   config_hash=d.get("config_hash", ""), prompt_hashes=d.get("prompt_hashes") or {},
                   model=d.get("model", ""), generated=d.get("generated", ""), note=d.get("note"),
                   ui_map={"names": {}, "assumptions": d.get("assumptions") or [], "questions": []})
