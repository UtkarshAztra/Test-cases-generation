# Team decisions

Generated from decisions.json. Do not edit by hand; use `testcase-gen decide`.

## D-001 (build.py #1)

- **Date:** 2026-12-02
- **Stories:** AUR-201
- **Decided:** Login errors expect the server's own message (AC4, test-data.md); cases labelled known-defect.
- **Why:** Phase 0 team decision (rounds 1-2), recorded in build.py.

## D-002 (build.py #2)

- **Date:** 2026-12-02
- **Stories:** AUR-201
- **Decided:** Lockout uses the defaults (5 tries, 15 minutes); cases marked Run last, with one successful sign-in afterwards.
- **Why:** Phase 0 team decision (rounds 1-2), recorded in build.py.

## D-003 (build.py #3)

- **Date:** 2026-12-02
- **Stories:** AUR-201
- **Decided:** Single sign-on is off in dev; no SSO cases.
- **Why:** Phase 0 team decision (rounds 1-2), recorded in build.py.

## D-004 (build.py #4)

- **Date:** 2026-12-02
- **Stories:** AUR-202, AUR-204
- **Decided:** Unsaved edits are lost with no warning on window switch, page leave or refresh (intended).
- **Why:** Phase 0 team decision (rounds 1-2), recorded in build.py.

## D-005 (build.py #5)

- **Date:** 2026-12-02
- **Stories:** AUR-204
- **Decided:** Partial save failure: expected result is kept (valid rows saved, invalid row keeps its value, red error stays), but the team has not answered; labelled needs-confirmation (assumptions.md, decision 4, 2 Dec 2026).
- **Why:** Phase 0 team decision (rounds 1-2), recorded in build.py.

## D-006 (build.py #6)

- **Date:** 2026-12-02
- **Stories:** AUR-204
- **Decided:** Override has no maximum (no maximum-boundary case); Reason limit is 500 characters.
- **Why:** Phase 0 team decision (rounds 1-2), recorded in build.py.

## D-007 (build.py #7)

- **Date:** 2026-12-02
- **Stories:** AUR-204, AUR-205
- **Decided:** No success or confirmation messages after Save or Approve.
- **Why:** Phase 0 team decision (rounds 1-2), recorded in build.py.

## D-008 (build.py #8)

- **Date:** 2026-12-02
- **Stories:** AUR-205
- **Decided:** Quantity 0 making Approve fail for all rows is a defect; expected: other rows approved (known-defect).
- **Why:** Phase 0 team decision (rounds 1-2), recorded in build.py.

## D-009 (build.py #9)

- **Date:** 2026-12-02
- **Stories:** AUR-202, AUR-203, AUR-205
- **Decided:** Functionality, not numbers: amounts are only checked as shown.
- **Why:** Phase 0 team decision (rounds 1-2), recorded in build.py.

## D-010 (build.py #10)

- **Date:** 2026-12-02
- **Stories:** AUR-203
- **Decided:** Home Supply Protection card is dummy data; no cases for its numbers.
- **Why:** Phase 0 team decision (rounds 1-2), recorded in build.py.

## D-011 (build.py #11)

- **Date:** 2026-12-02
- **Stories:** AUR-205
- **Decided:** Approve cases: precondition "fresh recommendation data", labelled not-repeatable.
- **Why:** Phase 0 team decision (rounds 1-2), recorded in build.py.

## D-012 (assumptions.md #1)

- **Date:** 2026-12-02
- **Stories:** AUR-201
- **Decided:** The account lock cannot be tested in dev. In dev, the test account never really locks. After 5 wrong passwords, the Sign in page only refuses for a while with "Too many failed login attempts — try again later". We cannot make the account show "Account temporarily locked — try again later".
- **Why:** There is only one test account, and nothing on the Sign in page can lock it. A case that cannot be run would always be blocked.
- **Removed:** AUR-201-TC30
- **Labelled run-last:** AUR-201-TC29
- **What would change it:** An environment, or a second test account, where the team can lock and unlock an account on request. Then add the locked-account case back.

## D-013 (assumptions.md #2)

- **Date:** 2026-12-02
- **Stories:** AUR-201
- **Decided:** Too-long email or password should show the server's message. For an email over 254 characters, the expected message is "email too long". For a password over 128 characters, it is "password too long".
- **Why:** We checked the dev site on 2 Dec 2026, with one try each: A 255-character email: the server answered "email too long", but the page showed "Login failed". A 129-character password: the server answered "password too long", but the page showed "Login failed". The team has already confirmed that the page will be fixed to show the server's message. Until then these cases fail, so they are labelled known-defect.
- **Changed:** AUR-201-TC18, AUR-201-TC20
- **Labelled known-defect:** AUR-201-TC18, AUR-201-TC20
- **What would change it:** The team choosing a different text for users to see, for example a friendlier sentence. Then update TC18 and TC20. Once the page fix is released, remove the "known-defect" label from both.

## D-014 (assumptions.md #3)

- **Date:** 2026-12-02
- **Stories:** AUR-203, AUR-204
- **Decided:** Test functionality, not exact numbers; mark cases that need missing data as blocked. We test what the page does, not exact numbers. So we removed the case that needed rows with exactly 7, 8, 14 and 15 days of cover. We keep two cases that need data dev may not have: a row with a recommended quantity of 0, and a row with a "frozen" zone. They are labelled "blocked". Their preconditions say they can run only when such data exists in dev.
- **Why:** Dev did not have rows with those exact days of cover, a "frozen" zone or a zero quantity (checked 30 Nov 2026). A case that depends on exact values is fragile and adds little. The quantity-0 and "frozen" cases still check real screen behaviour (no Override box; amber zone badge), so they are worth keeping for when the data exists.
- **Removed:** AUR-203-TC11
- **Labelled blocked:** AUR-203-TC09, AUR-203-TC12, AUR-204-TC02
- **What would change it:** New dev data with a "frozen" zone row, a quantity-0 row, or rows in each days-of-cover group: remove "blocked" from that case. If the team wants the exact colour limits tested again, add the 7/8/14/15-day case back, together with matching test data.

## D-015 (assumptions.md #4)

- **Date:** 2026-12-02
- **Stories:** AUR-204
- **Decided:** Partial save is waiting for a team answer. We keep the expected result for a Save where one row fails: the valid rows are saved; the invalid row keeps its value on screen; the red error stays visible. The case is labelled "needs-confirmation". Its description says a failure is not a confirmed defect until the team answers.
- **Why:** Today the page reloads, the red error disappears almost at once and the failed row loses its edit. That looks wrong, but the team has not confirmed what should happen. So we should not report it as a defect yet.
- **Changed:** AUR-204-TC17
- **Labelled needs-confirmation:** AUR-204-TC17
- **What would change it:** The team's answer. If they agree with the expected result: change the label to "known-defect". If they say today's behaviour is intended: change the expected result to match it and remove the label.
