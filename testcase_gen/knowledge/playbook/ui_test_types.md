<!-- Copied verbatim from My_docs/Agent-TestCase-Gen/agent-idea.md §4.1 -->
### 4.1 UI testing types

**Only the types in this table count as UI testing.** The agent picks from this list only, and the reviewer checks coverage against this list only. The "Applies when" column is the rule both agents use.

| # | UI test type | What it checks | Applies when | Example (AUR-101, Supply Protection) | Output |
|---|---|---|---|---|---|
| 1 | Smoke | The page opens and its main parts are there | Always | Page opens; both fields and Save are visible | Cases |
| 2 | Functional (UI behaviour) | Each action does what the story says, as seen on screen | Every action or acceptance criterion | Saving a valid plan shows "Plan saved" | Cases |
| 3 | Form validation | Required fields, formats, error messages | Any input field with a rule | Save disabled while Plan name is empty | Cases |
| 4 | Negative input | Wrong or unexpected input is handled | Any input field | "abc" or 2.5 in Protection level is rejected | Cases |
| 5 | Boundary value | Values at and just past the limits | A field has a min/max or length limit | 0 and 10 accepted; −1 and 11 rejected | Cases |
| 6 | Equivalence partitioning | One value from each group of inputs that behave the same | A field has a range or categories | −5 rejected, 5 accepted, 18 rejected | Cases |
| 7 | UI flow | A user journey across pages, tabs or dialogs | The story moves the user between screens or steps | Dashboard card → Saved Plans with the filter set (AUR-106) | Cases |
| 8 | UI states and messages | Empty states, disabled buttons, dialogs, tooltips, success and error messages | The story mentions a message, dialog or disabled/empty state | "No plans match your search" (AUR-103) | Cases |
| 9 | Visual / layout (incl. Figma match) | Elements are placed and look as designed | Figma is given, or the story describes position or look | Page matches the Figma frame; Save at bottom right | Cases |
| 10 | Accessibility | Keyboard use, focus order, labels, messages tied to fields | Always (at least one case per page) | Fill and save the form with the keyboard only | Cases |
| 11 | Responsive | Layout at different screen widths | The story or project lists screen sizes or devices | Cards in a 2 + 1 layout at 768 px (AUR-106) | Cases |
| 12 | Cross-browser | Same behaviour in each supported browser | The project lists supported browsers | Save works in Chrome and Edge | Cases |
| 13 | Display formats / localization | Date, number and language display | The story mentions a format or more than one language | "Last updated" shows 30-Nov-2026 16:45 (AUR-106) | Cases |
| 14 | Usability | The page is clear and easy to use | New or redesigned page | Labels and messages are clear to a first-time user | Checklist (not flagged) |

**Not UI testing: out of scope.** The agent doesn't plan these types, and the reviewer never flags them as missing:

| Type | Why it is out |
|---|---|
| Security (access control, injection, session timeout) | Not UI testing; handled by a separate security process |
| Integration / backend / API | Tests systems behind the screen, not the screen |
| Performance / load | Needs tools and timings, not manual UI steps |
| Regression, sanity | These are re-runs of existing cases, picked at release time using labels, not new cases |
| Data-driven | A way of running tests; its values are already covered by the boundary and equivalence cases |
| Exploratory, UAT | Unscripted or business-user activities |

> If an acceptance criterion itself asks for something on screen that sounds like security, it is still covered as a UI case. For example, AUR-102 AC6: "After 5 failed attempts … the account is locked" message. The agent tests what the user **sees**, and doesn't add extra security testing.
