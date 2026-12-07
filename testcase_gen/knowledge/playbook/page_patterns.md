<!-- Copied verbatim from My_docs/Agent-TestCase-Gen/agent-idea.md §4.3 -->
### 4.3 Page patterns

**Login page**

| # | Scenario | Expected result |
|---|---|---|
| 1 | Both fields empty | Required message under each field |
| 2 | Only password entered | Required message under Email |
| 3 | Only email entered | Required message under Password |
| 4 | Invalid email format | Format message under Email |
| 5 | Wrong email or password | One general error; doesn't say which field is wrong |
| 6 | Correct email and password | Next page (Dashboard) opens |
| 7 | Password show/hide | Masked by default; the eye icon toggles it |
| 8 | Enter key | Works the same as clicking Log in |

Other patterns: form/settings page (save, cancel, unsaved-changes dialog), list with search and filter (match, no match, combined filters, clear), delete with confirmation (confirm, cancel, Esc, disabled delete), dashboard cards (counts, links, empty state).
