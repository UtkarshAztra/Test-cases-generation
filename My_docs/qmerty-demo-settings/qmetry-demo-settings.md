# QMetry Demo Settings (Demo / assumed)

> **These are demo values for a presentation, not our real project settings.**
> Field names come from the QMetry article "How to manage test cases?".

## What this is

The TestCase-Gen agent writes manual test cases in the same shape as QMetry's **Add Test Case** screen.
This page shows the values the agent is allowed to use, so every case it writes can be imported without manual cleanup.

## Fields on each test case

| Field | Demo value / rule |
|---|---|
| **Summary** | One line saying what is tested, e.g. "Save a valid protection value" |
| **Priority** | Critical, High, Medium or Low (see rules below) |
| **Labels** | One page label + one or more test-type labels + any status/run labels (see Labels) |
| **Status** | Always **New** when the agent creates it |
| **Owner** | Left empty. The Testing Lead assigns it |
| **Test Case Category** | Functional, Regression, Smoke, Security, Integration, Performance, Accessibility (the generated cases use Functional, Smoke and Accessibility) |
| **Estimated Time (In Minutes)** | Rough time for a person to run the case |
| **Description** | Goal and preconditions |
| **Steps** | Step Description, Input Data, Expected Outcome |

## Priority rules

| Priority | When to use |
|---|---|
| Critical | Breaks the main purpose of the page, loses data, or is a security risk |
| High | Core feature is wrong for most users, but there is a workaround |
| Medium | Validation, boundary or less-used paths |
| Low | Cosmetic or wording issues |

## Status flow

**New → Reviewed → Ready → Approved**. A case that is no longer needed becomes **Deprecated**.
The agent only creates **New** cases. People do the review.

## Labels (Demo / assumed)

Updated 2 Dec 2026 to match the generated Aurora test cases (AUR-201 to AUR-205). Only labels that the cases use are listed.

Each case gets one page label, one or more test-type labels, and any status/run labels that apply.

**Pages**

| Label | Meaning |
|---|---|
| login | Case tests the Sign in page |
| supply-protection | Case tests the Supply Protection page |

**Test types**

| Label | Meaning |
|---|---|
| smoke | The page opens and its main parts are there |
| functional | An action does what the story says, as seen on screen |
| positive | Valid input or the normal path; the action is expected to succeed |
| negative | Wrong or unexpected input; the action is expected to be refused |
| validation | Required fields, formats and their error messages |
| boundary | Values at and just past a limit |
| equivalence | One value from each group of inputs that behave the same |
| flow | A user journey across pages, or a redirect and return |
| ui-state | Empty states, disabled or busy buttons, loading texts, colours and messages |
| layout | Elements are placed and look as described |
| responsive | Layout at different window widths |
| accessibility | Keyboard use, focus outline, information not shown by colour alone |

**Status / run**

| Label | Meaning |
|---|---|
| known-defect | The expected result is the intended behaviour; the case fails until a known defect is fixed |
| not-repeatable | Changes data that cannot be undone from the page; needs fresh recommendation data before each run |
| run-last | Blocks the test account for a while; run it after all other cases of the page |
| blocked | Can run only when the test data it needs exists in dev (for example a quantity-0 row or a "frozen" zone row) |
| needs-confirmation | The team has not confirmed the expected result yet; a failure is not a confirmed defect until they answer |

## Testing Type

**Manual.** QMetry sets this itself and you can't edit it. Cases imported from Excel are always marked Manual.

## Extra fields (user-defined examples)

| Field | Type | Example |
|---|---|---|
| Module | Dropdown (Authentication, Supply Protection): the Jira component of the story | Supply Protection |
| Requirement ID | Text, Jira story key `AUR-<number>` | AUR-201 |

## Files in this folder

- `qmetry-demo-settings.json`: the same settings in a form the agent can read.
- `qmetry-import-template.xlsx`: the Excel import columns with one sample case, "Save a valid protection value".
