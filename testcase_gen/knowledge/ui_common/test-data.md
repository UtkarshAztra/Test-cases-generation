# Test Data

Never write a real user ID or password in any file. Use the placeholders below. The real values are given to the test runner separately.

## Login page

Note: the expected results below match AC4 of AUR-201. Today every refusal from the sign-in service shows "Login failed" on screen (known defect, see A1 on the Login page). The team has confirmed the page will be fixed to show the service's own message, so the expected results use those texts, and these cases will fail until the fix is released. This includes the length-limit cases: checked on the test environment on 2 Dec 2026, a 255-character email returns "email too long" and a 129-character password returns "password too long" (status 400), while the page shows "Login failed".

### Email

| Case | Value | Expected result |
|---|---|---|
| Valid | TEST_USER | Signs in (with TEST_PASSWORD) |
| Valid: upper case | TEST_USER typed in UPPER CASE | Signs in (email is not case-sensitive) |
| Valid: extra spaces | "  " + TEST_USER + "  " | Signs in (spaces ignored) |
| Invalid: empty | (blank) | "Email and password are required." |
| Invalid: only spaces | "   " | "Invalid email or password" (today "Login failed", see A1) |
| Invalid: wrong format | not-an-email | "Invalid email or password" (today "Login failed", see A1) |
| Invalid: missing domain | user@ | "Invalid email or password" (today "Login failed", see A1) |
| Invalid: unknown account | unknown.user@example.com | "Invalid email or password" (today "Login failed", see A1) |
| Boundary: 254 characters | a long address of exactly 254 characters ending in @example.com | "Invalid email or password" (allowed length, unknown account; today "Login failed", see A1) |
| Boundary: 254 characters plus spaces | the same 254-character address with spaces added at both ends | "Invalid email or password" (spaces are removed before the length check, so it is still allowed length; unknown account; today "Login failed", see A1) |
| Invalid: 255 characters | a long address of 255 characters, e.g. "a" × 243 + "@example.com" | "email too long" (the box accepts all 255 characters; the service refuses with status 400; today "Login failed", see A1; checked 2 Dec 2026) |
| Special characters | test+tag@example.com | "Invalid email or password" (unknown account; today "Login failed", see A1) |
| Injection-style text | ' OR '1'='1 | "Invalid email or password" (today "Login failed", see A1) |

### Password

| Case | Value | Expected result |
|---|---|---|
| Valid | TEST_PASSWORD | Signs in (with TEST_USER) |
| Invalid: empty | (blank) | "Email and password are required." |
| Invalid: wrong | WrongPass123! | "Invalid email or password" (today "Login failed", see A1) |
| Invalid: wrong case | TEST_PASSWORD with the case of its letters flipped | "Invalid email or password" (today "Login failed", see A1) |
| Invalid: extra spaces | TEST_PASSWORD with a space added at the end | "Invalid email or password" (password spaces are not removed; today "Login failed", see A1) |
| Boundary: 128 characters | any 128-character text | "Invalid email or password" (allowed length, wrong password; today "Login failed", see A1) |
| Invalid: 129 characters | any 129-character text, with TEST_USER | "password too long" (the box accepts all 129 characters; the service refuses with status 400; today "Login failed", see A1; checked 2 Dec 2026) |
| Lockout | WrongPass123! entered 5 times in a row for TEST_USER, then TEST_PASSWORD | Each of the 5 wrong attempts shows "Invalid email or password". The 6th attempt, with TEST_PASSWORD, is refused with "Too many failed login attempts — try again later" until the lockout ends (about 15 minutes by default). If the account itself is locked, expect "Account temporarily locked — try again later". (Today all of these show "Login failed", see A1.) **Run last; this blocks the test account for a while.** |

## Supply Protection page

### Override (number)

| Case | Value | Expected result |
|---|---|---|
| Valid: zero | 0 | Saves. Note: in the Plan window a saved 0 then makes Approve fail for all rows ("Cannot approve recommendations: … order quantity must be greater than 0") unless that row is ignored. |
| Valid: same as recommended | the REC QTY value (when no override has been saved) | No change counted (Save count does not go up) |
| Valid: typical | 150 | Saves, Save count goes up by 1 before saving |
| Valid: large | 99999 | Saves |
| Boundary: largest allowed | 2147483647 | Saves (see A4 on the Supply Protection page) |
| Invalid: just too large | 2147483648 | On Save: "Failed to save 1 of 1 change: <SKU name>". The row keeps its unsaved value. |
| Edge: decimal | 10.7 (pasted) | Box shows 10, treated as 10 |
| Edge: cleared | (blank) | Box shows 0, treated as 0 |
| Edge: text | abc | Cannot be typed, or treated as 0 |
| Edge: minus typed first | "-" then 5 | Box turns to 0 when "-" is typed; the result is 5 (or 05), not -5 |
| Invalid: negative | -1 (down-arrow key below 0) or -5 (typed as 5, then "-" added in front) | On Save: "Failed to save 1 of 1 change: <SKU name>". The row keeps its unsaved value (when it is the only change). |
| Invalid: very large | 1000000000000 | On Save: "Failed to save 1 of 1 change: <SKU name>" (A4). |

### Reason (text, optional)

A Reason is only saved together with a changed Override or Ignore on the same row. Typing a Reason alone does not raise the Save count.

| Case | Value | Expected result |
|---|---|---|
| Valid: empty | (blank) | Saves without a reason |
| Valid: short | Vendor confirmed extra capacity | Saves |
| Valid: special characters | Promo week — +20% & "rush" <test> | Saves, shown as plain text |
| Edge: long | 1,000 characters of text | Saves (no length limit is enforced; A5) |
| Edge: only spaces | "   " | Saves (stored as typed; treated as no reason in the activity feed) |
| Edge: reason without a change | Change Override, change it back, then type a reason | Save count stays 0; the reason is not saved |

### Ignore (checkbox)

| Case | Action | Expected result |
|---|---|---|
| Valid | Tick on a pending row that counts towards Approve | Row fades, Save count +1, Approve count −1, row leaves the alerts panel and the critical/warning badges |
| Valid | Untick the same row before saving | Row back to normal, counts go back |
| Valid | Tick, then Save | Row stays faded after refresh, moves to the bottom of the table, left out of alerts and Approve |
| Blocked | Tick any row while a Save or Approve is running | Checkbox is greyed out |
| Not testable here | Try to tick an approved row | Approved rows are not shown in the table, so this cannot be tried from this page |

### Window switch

| Case | Action | Expected result |
|---|---|---|
| Default | Open the page | Plan window selected |
| Switch | Click Flex window | Flex cards, Flex Alerts and Flex Recommendations columns shown |
| Unsaved edits lost | Change an Override, then switch window | Edit is thrown away and Save count resets |

### Roles

| Account | Expected result |
|---|---|
| Account with the Viewer or Planner role | Page loads. Save shows "Failed to save X of Y change(s): …". Approve shows "Missing supply.protection.action permission". |
| Account with the Manager or Admin role | Page loads. Save works. Approve works if the account also has the approver role for the approval step (A13 on the Supply Protection page); otherwise "Role '…' required to approve". |
| Account with no role | Page shows "Missing supply.protection.read permission" and no data |

Separate test accounts for each role are needed. Use placeholders such as TEST_USER_VIEWER / TEST_PASSWORD_VIEWER. They are not provided yet.
