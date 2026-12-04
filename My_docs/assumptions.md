# Assumptions and decisions: Aurora test cases

This file lists the decisions we used to write the Aurora UI test cases (Phase 0, stories AUR-201 to AUR-205), and why we made them. When something here changes, update the test cases (`testcase-gen-agent/scripts/`, then run `build.py`) and this file.

Test case files: `testcase-gen-agent/test-cases/`.

---

## Decision 1: The account lock cannot be tested in dev

- **Date:** 2 Dec 2026
- **Decided:** In dev, the test account never really locks. After 5 wrong passwords, the Sign in page only refuses for a while with "Too many failed login attempts — try again later". We cannot make the account show "Account temporarily locked — try again later".
- **Why:** There is only one test account, and nothing on the Sign in page can lock it. A case that cannot be run would always be blocked.
- **Test cases affected:**
  - **Removed:** AUR-201-TC30 (locked account shows "Account temporarily locked — try again later").
  - **Kept:** AUR-201-TC29 (5 wrong passwords, then "Too many failed login attempts — try again later"; run last).
  - The locked-account message in AUR-201 acceptance criterion 4 now has no test case. This is listed as an open flag in `AUR-201-review.md`.
- **What would change it:** An environment, or a second test account, where the team can lock and unlock an account on request. Then add the locked-account case back.

## Decision 2: Too-long email or password should show the server's message

- **Date:** 2 Dec 2026
- **Decided:** For an email over 254 characters, the expected message is "email too long". For a password over 128 characters, it is "password too long".
- **Why:** We checked the dev site on 2 Dec 2026, with one try each:
  - A 255-character email: the server answered "email too long", but the page showed "Login failed".
  - A 129-character password: the server answered "password too long", but the page showed "Login failed".

  The team has already confirmed that the page will be fixed to show the server's message. Until then these cases fail, so they are labelled known-defect.
- **Test cases affected:**
  - **Changed:** AUR-201-TC18 (255-character email) now expects "email too long"; label "known-defect" added.
  - **Changed:** AUR-201-TC20 (129-character password) now expects "password too long"; label "known-defect" added.
  - The results were added to the Login page notes (`login.md`), the test data list (`test-data.md`) and the screenshot list (`SCREENSHOTS-TODO.md`). Screenshots: `login-03-long-email.png` and `login-04-long-password.png`.
- **What would change it:** The team choosing a different text for users to see, for example a friendlier sentence. Then update TC18 and TC20. Once the page fix is released, remove the "known-defect" label from both.

## Decision 3: Test functionality, not exact numbers; mark cases that need missing data as blocked

- **Date:** 2 Dec 2026
- **Decided:**
  - We test what the page does, not exact numbers. So we removed the case that needed rows with exactly 7, 8, 14 and 15 days of cover.
  - We keep two cases that need data dev may not have: a row with a recommended quantity of 0, and a row with a "frozen" zone. They are labelled "blocked". Their preconditions say they can run only when such data exists in dev.
- **Why:** Dev did not have rows with those exact days of cover, a "frozen" zone or a zero quantity (checked 30 Nov 2026). A case that depends on exact values is fragile and adds little. The quantity-0 and "frozen" cases still check real screen behaviour (no Override box; amber zone badge), so they are worth keeping for when the data exists.
- **Test cases affected:**
  - **Removed:** AUR-203-TC11 (days-of-cover colour at 7/8 and 14/15 days).
  - **Labelled "blocked":** AUR-203-TC09 (ZONE shows "frozen" or another value in amber).
  - **Labelled "blocked":** AUR-204-TC02 (Plan window shows "—" instead of an Override box when the recommended quantity is 0).
  - **Labelled "blocked" (added 3 Dec 2026):** AUR-203-TC12 (one days-of-cover value from each colour group: red for 0 to 7 days, amber for 8 to 14, green for 15 or more). It does not need exact values, but it does need a row in each group. On 30 Nov 2026, dev had mostly "0d" and "Unknown" rows.
- **What would change it:**
  - New dev data with a "frozen" zone row, a quantity-0 row, or rows in each days-of-cover group: remove "blocked" from that case.
  - If the team wants the exact colour limits tested again, add the 7/8/14/15-day case back, together with matching test data.

## Decision 4: Partial save is waiting for a team answer

- **Date:** 2 Dec 2026
- **Decided:** We keep the expected result for a Save where one row fails:
  - the valid rows are saved;
  - the invalid row keeps its value on screen;
  - the red error stays visible.

  The case is labelled "needs-confirmation". Its description says a failure is not a confirmed defect until the team answers.
- **Why:** Today the page reloads, the red error disappears almost at once and the failed row loses its edit. That looks wrong, but the team has not confirmed what should happen. So we should not report it as a defect yet.
- **Test cases affected:**
  - **Changed:** AUR-204-TC17 (some rows save and one fails). The label "known-defect" was replaced by "needs-confirmation", and a note was added to the description. The steps and expected result did not change.
- **What would change it:** The team's answer.
  - If they agree with the expected result: change the label to "known-defect".
  - If they say today's behaviour is intended: change the expected result to match it and remove the label.

---

## New labels

Both labels were added, with their meanings, to the demo QMetry settings (`qmerty-demo-settings/qmetry-demo-settings.json` and `.md`):

| Label | Meaning |
|---|---|
| blocked | Can run only when the test data it needs exists in dev |
| needs-confirmation | The team has not confirmed the expected result yet; a failure is not a confirmed defect until they answer |
