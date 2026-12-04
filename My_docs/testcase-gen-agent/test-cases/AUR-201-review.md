# AUR-201 review report

**Story:** Sign in to Aurora with email and password  
**Generated:** 2 Dec 2026 (Phase 0, Claude Code baseline)  
**Files:** `AUR-201-testcases.json`, rows in `aurora-testcases.xlsx`

## Summary

| Test cases | Steps | Est. minutes | ACs covered | Known-defect | Needs confirmation | Blocked | Not-repeatable | Run last | Open flags |
|---|---|---|---|---|---|---|---|---|---|
| 29 | 100 | 115 | 5 of 5 | 12 | 0 | 0 | 0 | 1 | 4 |

Priorities: Critical 2, High 6, Medium 18, Low 3.

Sources: the story (Jira JSON), `context/pages/*.md`, `context/test-data.md`, `context/ui-patterns.md`, screenshots, the playbook (agent-idea.md section 4) and the previous test cases (style only).

## Page model

```json
{
  "story": "AUR-201",
  "page": "Login (Sign in)",
  "path": "Opens by itself when signed out; address AURORA_URL/login",
  "fields": [
    {
      "name": "Email",
      "type": "email text box",
      "required": true,
      "max_length": 254,
      "rules": "spaces at start/end ignored, not case-sensitive, no format check on the page",
      "placeholder": "you@example.com"
    },
    {
      "name": "Password",
      "type": "password box (hidden)",
      "required": true,
      "max_length": 128,
      "rules": "case-sensitive, spaces count",
      "placeholder": "••••••••"
    }
  ],
  "actions": [
    {
      "name": "Sign in",
      "busy": "Signing in…",
      "success": "Home opens (or the page asked for)",
      "keyboard": "Enter in either box"
    },
    {
      "name": "Continue with SSO",
      "shown": "only when single sign-on is on (off in the test environment)"
    }
  ],
  "messages": [
    "Email and password are required.",
    "Invalid email or password",
    "email too long",
    "password too long",
    "Too many failed login attempts — try again later",
    "Account temporarily locked — try again later",
    "Login failed (today, for every refusal: known defect)"
  ],
  "other_elements": [
    "Left brand panel (wide screens only)",
    "Footer note \"Access is provisioned by your workspace admin.\""
  ],
  "figma": []
}
```

## Acceptance criteria coverage

| AC | Criterion (short) | Cases |
|---|---|---|
| AC1 | Signed-out user is sent to Sign in, then back to the page asked for (or Home) | TC23, TC24 |
| AC2 | Session ends: background renewal; if it fails, Sign in then back to the same page | TC25 |
| AC3 | Valid sign-in opens Home; "Signing in…" busy state; Enter works like Sign in | TC02, TC03, TC04, TC05, TC06, TC22, TC24, TC26 |
| AC4 | Error messages in the red box (required, invalid, too many attempts, locked) | TC07, TC08, TC09, TC10, TC11, TC12, TC13, TC14, TC15, TC16, TC17, TC18, TC19, TC20, TC21, TC29 |
| AC5 | "Continue with SSO" shown only when single sign-on is on | TC01 |

## UI test type coverage

Only the playbook's UI types (section 4.1) are checked.

| UI test type | Applies? | Why | Cases |
|---|---|---|---|
| Smoke | Yes | Always | TC01 |
| Functional (UI behaviour) | Yes | Sign in by click and by Enter (AC3) | TC02, TC04, TC05 |
| Form validation | Yes | Both boxes required (AC4); no format check on the page | TC07, TC08, TC09, TC13 |
| Negative input | Yes | Email and password boxes (AC4) | TC10, TC11, TC12, TC13, TC14, TC15, TC16, TC18, TC20, TC29 |
| Boundary value | Yes | Email 254/255 and password 128/129 characters (Login fields table) | TC17, TC18, TC19, TC20 |
| Equivalence partitioning | Yes | Email groups: valid as typed / upper case / with spaces / unknown well-formed / badly formed | TC06, TC14 |
| UI flow | Yes | Redirect to Sign in and back to the page asked for (AC1, AC2) | TC23, TC24, TC25 |
| UI states and messages | Yes | Red error box, busy "Signing in…" state, hidden password | TC01, TC03, TC07, TC11, TC12, TC21, TC22, TC29 |
| Visual / layout | Yes | No Figma given; the story and UI doc describe the page content, so one Low case checks the brand panel | TC28 |
| Accessibility | Yes | Always (at least one case per page) | TC26 |
| Responsive | Yes | The UI docs give a 1024 px breakpoint for the Login page | TC27 |
| Cross-browser | No | No supported-browser list in the story or project settings | — |
| Display formats / localization | No | No date, number or language display on the page | — |

Usability (type 14) is a checklist item and is not flagged.

## Test cases

| ID | Summary | Priority | Category | Labels | Covers | Est. min |
|---|---|---|---|---|---|---|
| AUR-201-TC01 | Sign in page opens with all its main parts | Critical | Smoke | login, smoke, positive | AC5 | 5 |
| AUR-201-TC02 | Sign in with a valid email and password opens Home | Critical | Functional | login, functional, positive | AC3 | 5 |
| AUR-201-TC03 | Sign in button and boxes are greyed out while signing in | Medium | Functional | login, ui-state, positive | AC3 | 6 |
| AUR-201-TC04 | Pressing Enter in the Password box signs the user in | High | Functional | login, functional, positive | AC3 | 3 |
| AUR-201-TC05 | Pressing Enter in the Email box signs the user in | Medium | Functional | login, functional, positive | AC3 | 3 |
| AUR-201-TC06 | Email typed in upper case or with spaces around it still signs in | Medium | Functional | login, equivalence, positive | AC3 | 4 |
| AUR-201-TC07 | Both boxes empty shows "Email and password are required." | Medium | Functional | login, validation, negative | AC4 | 2 |
| AUR-201-TC08 | Only the password filled in shows "Email and password are required." | Medium | Functional | login, validation, negative | AC4 | 3 |
| AUR-201-TC09 | Only the email filled in shows "Email and password are required." | Medium | Functional | login, validation, negative | AC4 | 3 |
| AUR-201-TC10 | Email made only of spaces is sent and refused with "Invalid email or password" | Medium | Functional | login, negative, known-defect | AC4 | 2 |
| AUR-201-TC11 | Wrong password shows "Invalid email or password" | High | Functional | login, negative, known-defect | AC4 | 3 |
| AUR-201-TC12 | Unknown email and wrong password show the same message | High | Functional | login, negative, known-defect | AC4 | 4 |
| AUR-201-TC13 | Badly formatted emails are sent without a browser pop-up and refused | Medium | Functional | login, negative, validation, known-defect | AC4 | 3 |
| AUR-201-TC14 | Well-formed email with special characters and no account is refused | Low | Functional | login, equivalence, negative, known-defect | AC4 | 2 |
| AUR-201-TC15 | Password with the case of its letters flipped is refused | Medium | Functional | login, negative, known-defect | AC4 | 3 |
| AUR-201-TC16 | Password with an extra space at the end is refused | Medium | Functional | login, negative, known-defect | AC4 | 3 |
| AUR-201-TC17 | Email of 254 characters is accepted in length and refused as unknown | Medium | Functional | login, boundary, known-defect | AC4 | 3 |
| AUR-201-TC18 | Email of 255 characters is refused with "email too long" | Medium | Functional | login, boundary, negative, known-defect | AC4 | 2 |
| AUR-201-TC19 | Password of 128 characters is accepted in length and refused as wrong | Medium | Functional | login, boundary, known-defect | AC4 | 3 |
| AUR-201-TC20 | Password of 129 characters is refused with "password too long" | Medium | Functional | login, boundary, negative, known-defect | AC4 | 3 |
| AUR-201-TC21 | Error box stays while typing and goes away after a successful sign-in | Medium | Functional | login, ui-state | AC4 | 5 |
| AUR-201-TC22 | Password characters are hidden | Medium | Functional | login, ui-state, positive | AC3 | 3 |
| AUR-201-TC23 | Signed-out user opening Supply Protection is brought back to it after signing in | High | Functional | login, flow, positive | AC1 | 2 |
| AUR-201-TC24 | Signing in from the Sign in address with no page asked for opens Home | Medium | Functional | login, flow, positive | AC1, AC3 | 2 |
| AUR-201-TC25 | User whose session ends is sent to Sign in and brought back to the same page | High | Functional | login, flow | AC2 | 6 |
| AUR-201-TC26 | Sign in using only the keyboard | Medium | Accessibility | login, accessibility | AC3 | 5 |
| AUR-201-TC27 | Narrow window hides the left panel and shows a small logo above the form | Low | Functional | login, responsive, layout | — | 4 |
| AUR-201-TC28 | Left panel shows the Aurora brand texts | Low | Functional | login, layout | — | 3 |
| AUR-201-TC29 | Five wrong passwords block sign-in with "Too many failed login attempts — try again later" | High | Functional | login, negative, known-defect, run-last | AC4 | 20 |

## Team decisions applied

- Decision 1: Login errors expect the server's own message (AC4, test-data.md); cases labelled known-defect.
- Decision 2: Lockout uses the defaults (5 tries, 15 minutes); cases marked Run last, with one successful sign-in afterwards.
- Decision 3: Single sign-on is off in dev; no SSO cases.

## Review rounds

- Round 1: merged the separate "unknown email" case into TC12 (it compares the unknown-email and wrong-password messages), so one goal is not tested twice.
- Round 1: added a reset step (one successful sign-in) to every case that makes a failed attempt with TEST_USER, so cases stay independent and do not trigger the lockout.
- Round 1: AC5 coverage gap found (only "not shown"); kept as an open flag because team decision 3 rules out SSO cases.
- Round 2: no new findings. All cases pass the automated quality checks.
- Update 2 Dec 2026: the dev site was checked for too-long input (255-character email, 129-character password). The service replies "email too long" / "password too long" and the page shows "Login failed". TC18 and TC20 now expect the service texts and are labelled known-defect.
- Update 2 Dec 2026: TC30 (locked account) removed, because the account cannot be locked in dev.

**Final automated quality check** (AC coverage, one goal and description parts, no vague words, every step has an expected outcome, page label first, known-defect / not-repeatable / run-last labels match their notes, no real credentials, Status New, Owner empty): all passed.

## Open flags (for a person to decide)

| # | Flag | Detail | Suggested action |
|---|---|---|---|
| 1 | AC5 only partly covered | Team decision 3: single sign-on is off in dev, so no SSO cases are written. TC01 checks only that "Continue with SSO" and the "or" divider are not shown. The "SSO on" half of AC5 has no case. | Accept, or add SSO cases when an environment with single sign-on is available. |
| 2 | AC4 locked-account message has no case | The former TC30 ("Account temporarily locked — try again later") was removed on 2 Dec 2026, because the account cannot be locked in dev. The 5-failure lockout (TC29) gives the "Too many failed login attempts" text instead, so the locked-account part of AC4 is not tested. | Add a case if an environment where an account can be locked becomes available. |
| 3 | Ending a session on purpose (TC25) | AUR-201 open question 3 is still open. TC25 clears the site data in the browser to end the session, which is a guess. The background renewal (first half of AC2) cannot be seen on screen and has no separate case. | Team to confirm a way to end or expire a session in dev. |
| 4 | Failed-attempt count shared between cases | TC11, TC12, TC15, TC16, TC19 and TC20 each make one failed attempt for TEST_USER and end with one successful sign-in to reset the count. If a step is skipped, 5 failures in a row would block the account for 15 minutes. | Keep the reset step when editing these cases. |

## Not written (out of scope or excluded)

- Injection-style text (test-data.md row "' OR '1'='1"): security testing, out of scope.
- Too many sign-in attempts from one computer per minute (20 per minute): rate limiting, not UI testing; the text is not confirmed.
- Account or workspace switched off by the admin, and the same email in more than one workspace: need other accounts (only TEST_USER may be used).
- Single sign-on flow and "Continue with SSO" button (team decision 3).
- Coming back to Sign in when already signed in (Login business rule 8): not in an acceptance criterion; can be added later.
- Locked account ("Account temporarily locked — try again later"): the account cannot be locked in dev; former TC30 removed on 2 Dec 2026.

## Known-defect cases

These cases expect the intended behaviour and will fail until the defect is fixed:

- AUR-201-TC10: Email made only of spaces is sent and refused with "Invalid email or password"
- AUR-201-TC11: Wrong password shows "Invalid email or password"
- AUR-201-TC12: Unknown email and wrong password show the same message
- AUR-201-TC13: Badly formatted emails are sent without a browser pop-up and refused
- AUR-201-TC14: Well-formed email with special characters and no account is refused
- AUR-201-TC15: Password with the case of its letters flipped is refused
- AUR-201-TC16: Password with an extra space at the end is refused
- AUR-201-TC17: Email of 254 characters is accepted in length and refused as unknown
- AUR-201-TC18: Email of 255 characters is refused with "email too long"
- AUR-201-TC19: Password of 128 characters is accepted in length and refused as wrong
- AUR-201-TC20: Password of 129 characters is refused with "password too long"
- AUR-201-TC29: Five wrong passwords block sign-in with "Too many failed login attempts — try again later"

## Run order notes

blocked = can run only when the needed data exists in dev.

- AUR-201-TC29 (run-last): Five wrong passwords block sign-in with "Too many failed login attempts — try again later"
