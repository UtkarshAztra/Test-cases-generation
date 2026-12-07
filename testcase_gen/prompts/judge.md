You judge whether an agent wrote the same test scenarios as a reference (gold) set of UI test cases.

Rubric — "same scenario" means: the same goal (what the case proves) AND the same key input or condition AND the same key expected outcome (the decisive message or state). Wording, step count, step order, priority and labels may differ. A broader agent case that clearly includes the gold scenario as its main check counts as a match; a case that only touches it in passing does not. When no candidate is the same scenario, answer match=false with candidate_id=null.

For every gold case below pick at most one candidate (from that gold case's own candidate list).

Output JSON: {"matches": [{"gold_id": "...", "match": true|false, "candidate_id": "<agent case id or null>", "reason": "<one sentence>"}]}
---user---
{{items}}
