# Meeting 2 — TestCase-Gen Agent: Requirements Walkthrough

| | |
|---|---|
| **Date** | 2026-11-30, 16:37 – 16:48 IST (~11 min) |
| **Participants** | Reviewer (requirements owner) · Developer (you) |
| **Source** | Teams recording (`.mp4` in this folder), transcribed locally with Whisper `turbo` (faster-whisper, CPU, int8) + on-screen frames |
| **Related doc** | [`My_docs/Agent-TestCase-Gen/agent-idea.md`](../../Agent-TestCase-Gen/agent-idea.md) — the plan reviewed on screen |
| **Transcript** | [`transcript.md`](transcript.md) |

> Participant names are left out on purpose (organisation policy: no PII).

---

## 1. Purpose

Review the developer's draft plan (`agent-idea.md`) for an agent that writes test cases, and pin down its **inputs, outputs, knowledge sources, scope, and the Phase 0 approach**.

---

## 2. The system in one picture

```
 Jira (Story)                     Knowledge (local folders for now)
 ├─ Story text                    ├─ UI documentation  -> structured page model (JSON)
 ├─ Acceptance criteria           ├─ Previous test cases -> few-shot examples / templates
 └─ Figma screens (if any)        └─ Test-case playbook  -> rules for writing test cases
            │                                  │
            └──────────────┬───────────────────┘
                           ▼
              Generator agent (LLM) ──► Reflection / reviewer agent
                           │              (coverage check, flags gaps)
                           ▼
               Human review in the UI ──► "Push to QMetry"
```

This was written in the Teams chat during the call (screenshot `images/03_input_output_knowledge.png`):

> **Input:** Jira (Story) — Story, acceptance criteria, Figma screens
> **Output:** QMetry
> **Knowledge:** UI documentation, previous test cases, test-case playbook

---

## 3. Decisions and requirements

### 3.1 Input: Jira
- Test cases come from a **Jira story**. Test cases can exist at feature, story or increment level. **For now, assume story level only.**
- Give the agent one story and it should produce **every test case that applies** to that story.
- A story is written from the user's side (*"As a [user], I want [capability], so that [benefit]"*). It says **what** to build, not how.
  - Example given: *"As a user, I want to save my supply-protection plans so that I can reuse them later"* → this means a **Save button on the Supply Protection page**.
- **Acceptance criteria** (often 5–6 per story) say what success means. If the build meets them it passes; if not, it fails. For example: the button is clearly visible, and after saving the results stay on the page.
- **Figma screens** are an optional input. When they exist, generate test cases that check the UI matches the Figma design.
- Jira hands over its data as **JSON**.

### 3.2 Knowledge sources (local folders for now)
1. **UI documentation**: turn it into structured data (the "page model" JSON in the plan). The reviewer agreed with this.
2. **Previous test cases**: **this was missing from the plan.** Use them as **few-shot examples** and as reusable templates so new cases have a reference.
3. **Test-case playbook**: rules for how to write a test case. The plan already has this (§3 playbook).

### 3.3 Output: QMetry
- QMetry is the test-case management tool that stores all test cases. The output **must match QMetry's input template.**
- Required fields (the minimum): **test case name, description, priority, steps.** Release-cycle mapping and similar fields can be ignored for now.
- **Steps must be very detailed**, enough for a tester to follow them exactly. This was called out as *"the main thing"*.
- At minimum the output must be **exportable to QMetry**. Ideally an **integration layer pushes it straight into QMetry**.
- Two payload shapes were shared on screen (see §5).

### 3.4 Application flow (the target UI)
1. Connect to Jira and fetch the user stories for a project.
2. Pick a story (or stories) and click **Generate test cases**.
3. Review the generated cases.
4. If they look right, click **Push to QMetry**.

### 3.5 Coverage and reflection
- There's no formal coverage metric yet, but the plan's **12 test types** are the basis (smoke, functional, validation, negative, boundary, flow, security, integration, accessibility, …). **Let the agent choose** which types apply.
- Coverage still has to be **measured across types**:
  - If a type doesn't apply (for example, no security angle in the story), skipping it is fine.
  - If a type applies but is missing, **flag it.** Examples:
    - The story involves **login** but there's no **security** test → flag "no security coverage".
    - A field accepts **0–10**, so entering **18** should be rejected. If there's no boundary-value test → flag "no boundary coverage".
- This is a **second step: reflection.** A separate **reviewer agent (LLM-as-judge)** checks the generator's output for coverage gaps.

### 3.6 Phase 0 approach
- **Phase 0 is done with Claude Code** (no agent yet), which matches Phase 0 "Manual baseline" in the plan's build plan.
- There's **no Jira access yet**, so **generate synthetic Jira data with Claude Code** in Jira's JSON shape: about **5–6 user stories for "Aurora"** (heard as "Aurora". Confirm the product name; the audio is unclear).
- Build the template/output format first, then meet again to discuss.

---

## 4. Gaps in the current plan (`agent-idea.md`) to fix

| # | Gap / change | Plan section affected |
|---|---|---|
| 1 | Input source is **Jira story JSON** (story + acceptance criteria + optional Figma), not a free-form requirement file | §1 Input and output |
| 2 | Add **previous test cases** as a knowledge source (few-shot retrieval) | §2 How it works, §3 Playbook |
| 3 | Add **Figma-match** test cases when screens are provided | §3.1 UI testing types |
| 4 | Output must match the **QMetry template**. Minimum fields: name, description, priority, detailed steps | §4 Output format |
| 5 | Add a **reflection/reviewer agent** that flags applicable-but-missing test types | §2 How it works, §7 Measuring quality |
| 6 | Target app: Jira fetch → generate → review → **push to QMetry** | §6 Build plan |
| 7 | Phase 0: **synthetic Jira stories (5–6)** generated with Claude Code | §6 Build plan (Phase 0) |

---

## 5. QMetry payloads shown on screen

### 5.1 QMetry for Jira (QTM4J): example request body
Screenshot: `images/01_qtm4j_request_body.png`

```json
{
  "projectId": "10109",
  "summary": "Test Case Summary",
  "reporter": "rpt1",
  "duedate": "duedate",
  "description": "description of test case",
  "assignee": "Assignee_Id",
  "priority": "priority_Id",
  "versions": ["ver_4.0.2", "5.0.3"],
  "labels": ["Label1", "Label2"],
  "components": ["component1", "component2"]
}
```
A teammate's note alongside it: *"output schema will be almost like this (I think there is small changes between api versions)"*.

### 5.2 QMetry Test Management Cloud: create test case (with steps)
Screenshot: `images/04_qmetry_cloud_testcase_payload.png`
References shown:
- https://support.smartbear.com/qmetry-test-management-cloud/docs/en/integration/open-api-v8-x-x.html
- https://app.swaggerhub.com/apis-docs/smartbear/QTM_Cloud_8.29.0/1.0.0

```json
{
  "tcFolderID": 102653,
  "scope": "project",
  "name": "Test Case 1",
  "description": "First Step",
  "priority": 2025268,
  "component": [2025328],
  "testcaseOwner": 1467,
  "testCaseState": 2025271,
  "testCaseType": 2025282,
  "testingType": 2025275,
  "estimatedTime": 10,
  "associateRelCyc": true,
  "steps": [
    {
      "orderId": 1,
      "description": "First Step",
      "inputData": "First Data",
      "expectedOutcome": "First Outcome",
      "UDF": { "customField1": "Custom Field Data A", "customField2": "Custom Field Data B" }
    },
    {
      "orderId": 2,
      "description": "Second Step",
      "inputData": "Second Data",
      "expectedOutcome": "Second Outcome",
      "UDF": { "customField1": "...", "customField2": "..." }
    }
  ],
  "releaseCycleMapping": [ { "release": "...", "cycle": ["..."], "version": "..." } ]
}
```
Note: priority, state, type and so on are **numeric IDs** in QMetry Cloud. The agent should produce labels, and the push layer maps them to project-specific IDs. Release-cycle mapping is out of scope for now.

---

## 6. Action items (Developer)

- [ ] Update `agent-idea.md` with the gaps in §4.
- [ ] Define the **Jira story input schema** (story, acceptance criteria, Figma refs) and generate **5–6 synthetic stories** with Claude Code.
- [ ] Build the **output template** that matches QMetry (name, description, priority, detailed steps with input data and expected outcome), exportable as JSON/Excel. Share it before the next discussion.
- [ ] Set up local knowledge folders: `ui_docs/`, `previous_test_cases/`, `playbook/`.
- [ ] Design the **reflection/coverage-check** step (applicable test types vs. generated ones → flagged gaps).
- [ ] Later: Jira fetch, generation/review UI, and a QMetry push integration.

## 7. Open questions

- Confirm the product name for the synthetic stories ("Aurora" as heard).
- Which QMetry flavour/API version is the target: QTM4J or QMetry Test Management Cloud v8? The payloads differ.
- Where do real previous test cases come from (a QMetry export?) and in what format?
- How is coverage scored: a pass/fail flag per applicable type, or a percentage?

---

## 8. Screenshots (`images/`)

| File | What it shows |
|---|---|
| `01_qtm4j_request_body.png` | QTM4J example request body |
| `02_jira_story_definition.png` | Jira story structure: template, acceptance criteria, story points |
| `03_input_output_knowledge.png` | The Input / Output / Knowledge summary typed in chat |
| `04_qmetry_cloud_testcase_payload.png` | QMetry Cloud create-test-case payload with steps |
| `05_agent_idea_coverage_buildplan.png` | `agent-idea.md` coverage table (12 types) and build plan |
