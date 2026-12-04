# TestCase-Gen Agent: UI Context Pack (Phase 0)

Black-box context for testing the Aurora web UI: what a normal user sees and does on screen. It was taken from the Aurora V2 repo (dev branch) on 30 Nov 2026. The repo was only read, never changed.

Full page docs exist for **Login** and **Supply Protection**. The other files describe the whole app, so test cases for more pages can be added later.

| File | Contents |
|---|---|
| app-overview.md | What the app is for, how to sign in, screen layout, main menu, user roles on Supply Protection, assumptions |
| pages-index.md | Every screen (32 routes): menu location, title, what the user sees and can do, live or demo data, who can open it, and the suggested next pages to cover |
| ui-patterns.md | Behaviour shared across pages: left menu, top bar, command bar, loading, errors, empty states, formats, responsive layout |
| pages/login.md | Sign in page: fields, buttons, exact messages, rules, assumptions (checked against the code) |
| pages/supply-protection.md | Supply Protection page: layout, cards, table columns, editable fields, buttons, messages, rules, roles (checked against the code) |
| requirements-index.md | Requirement docs found in the repo, whether each still matches the built page, and acceptance criteria that are safe to use (Supply Protection: 21, Login: 5) |
| glossary.md | Domain terms a tester sees on screen (SKU, DC, days of cover, plan / flex window, …) in plain English |
| test-data.md | Valid and invalid sample values for every field on both pages. Login uses the placeholders TEST_USER and TEST_PASSWORD only. |
| screenshots/SCREENSHOTS-TODO.md | List of screenshots to take by hand, with the file names to use |

## Read before generating test cases

- **Many requirement docs are out of date.** The old Supply Protection FRD, the Demand Workspace FRD and the Orders FRD describe pages that are no longer built that way. Take acceptance criteria only from the "safe" list in requirements-index.md, or check them against the page docs.
- **The page docs describe the page as built, not as intended.** Where the built page looks wrong, the docs say so as an assumption and leave it open, for example Login A1: every server refusal shows "Login failed". Test cases should expect the intended behaviour and point to the assumption.
- **Most pages show demo data.** Only 8 pages use live data (see pages-index.md). Expected results on demo-data pages can change between runs.
