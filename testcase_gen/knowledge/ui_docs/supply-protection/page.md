# Page: Supply Protection

Last checked against code: 30 Nov 2026 (dev branch)

## Purpose

Shows stock items (SKUs) at risk of running out at distribution centres (DCs), with recommended orders to vendors. A planner can review the recommendations, change the order quantity, ignore a recommendation, add a reason, save changes, and approve the recommendations in one go.

There are two views, called **windows**:
- **Plan window:** new orders to be placed with vendors.
- **Flex window:** changes to orders already placed with vendors that can still be adjusted.

## How to reach it

1. Sign in (see the Login page).
2. In the left menu, under the **Plan** group, click **Supply Protection**.
3. The top bar shows "Plan" and the title "Supply Protection".

Another way: press Ctrl+K (⌘K on Mac) or click **Search** in the left menu, type "Supply Protection" and choose it.

## Page layout (top to bottom)

### 1. Control bar

| Item | Type | Default | Behaviour |
|---|---|---|---|
| **Vendor** | Toggle button | Selected | The only channel available. Clicking it does nothing. |
| **Distribution** | Toggle button | Greyed out, cannot be clicked | Hover text: "Internal transfers — coming soon". |
| Title | Text | — | "Supply Protection — External (Vendor)" |
| **DC: All DCs** | Drop-down style button | All DCs | Looks clickable but does nothing when clicked. DC filtering is not available yet. |
| **Window: Plan window / Flex window** | Two-option switch | Plan window | Changes all cards, panels and the table to the chosen window. |
| **Approve (N)** | Button | — | N is the number of rows that can be approved. When there are none, the button reads "Approve" (no number) and is greyed out. While a Save or an Approve is running it shows "Working…" and is greyed out. |

### 2. Error box

A red box appears under the control bar when something goes wrong (see Error messages). Only one message shows at a time; it is cleared when the page reloads its data (window switch, after Save or Approve) or when Save or Approve is clicked again.

### 3. Summary cards (four cards)

A small "Updating…" text shows above the cards while they load.

**Plan window:**

| Card | Shows | Sub-text | Red when |
|---|---|---|---|
| Revenue at Risk | An amount (no fixed format; see A8) | if no action taken | above 0 |
| SKUs at Risk | Count | need action this window | above 0 |
| Service Level | Percentage | current baseline | never |
| Plan Orders | Count | vendor → DC | never |

**Flex window:**

| Card | Shows | Sub-text | Red when |
|---|---|---|---|
| Revenue at Risk | An amount (no fixed format; see A8) | if no action taken | above 0 |
| Flex Triggers | Count | committed orders in slushy | above 0 |
| Auto-applied | Count | within vendor flex bounds | never |
| Escalations | Count | exceed bounds — review | above 0 |

Cards leave out ignored rows. Card values come from a reporting copy of the data that is refreshed separately, so they may not change straight after a Save or Approve (see A11). If the card figures cannot be worked out, the cards show 0 with no error.

### 4. Alerts panel (left)

- Title: **Risk Alerts** (Plan window) or **Flex Alerts** (Flex window), with an "N open" badge.
- Shows up to **6** items. Each shows the SKU name, vendor · DC, and a dot: red for critical rows, amber for all others.
  - Plan window: days of cover (e.g. "5d"). Red when 7 days or less, amber otherwise. Not shown when days of cover is unknown.
  - Flex window: change percentage in amber, e.g. "+12%" ("0%" when there is no change).
  - Revenue at risk amount, in red (only if above 0).
- When there are no rows to show: "No open alerts."
- Ignored rows (including rows ticked but not yet saved) are not shown here.
- The "N open" badge counts all critical and warning rows (it can be more than 6). If there are no critical or warning rows, it counts the items shown (up to 6).

### 5. Distribution panel (right)

- Title: **Days of Cover Distribution** (Plan) or **Flex Outcome Distribution** (Flex).
- A coloured legend and one horizontal bar per group, showing "N SKUs" and a percentage (whole numbers; they may not add up to exactly 100%). A group with 0 still shows a very short bar.
  - Plan window groups: "0-7d" (red), "7-14d" (amber), "14-30d" (grey), "30+d" (green). A row with exactly 7 days is in "0-7d", 14 days in "7-14d", 30 days in "14-30d".
  - Flex window groups: "auto-applied" (green), "escalated" (amber), "blocked" (red). Rows with no outcome are counted as "blocked".
- Counts cover all open rows in the window, not just the 200 rows in the table. Ignored and approved rows are left out. Plan rows with unknown days of cover are left out (they are not shown anywhere in this panel).
- "Updating…" shows while it loads.
- The panel may keep showing older figures for up to about 5 minutes after a Save or Approve (see A11).

### 6. Recommendations table

- Title: **Planned Order Recommendations** (Plan) or **Flex Recommendations** (Flex).
- Badges: "N critical" (red), "N warning" (amber). They count the rows in the table, leaving out ignored rows (including unsaved Ignore ticks).
- **Save (N)** button: N is the number of rows with unsaved changes. When there are none it reads "Save" and is greyed out. Shows "Saving…" while a Save or an Approve is running.
- Info tag: "Plan window · new orders at fence" or "Flex window · committed slushy orders".
- While loading: "Loading recommendations…" shows as the first line of the table. Rows already on screen stay visible underneath until the new data arrives (after a window switch the new column headings show straight away above the old rows).
- When empty: "No recommendations for this window."
- The table scrolls sideways when it does not fit.

**Columns in the Plan window:** SKU (name, with the code below it) · VENDOR · DC · ZONE · DAYS COVER · SS (Z*) · ON HAND · ON ORDER · REC QTY · OVERRIDE · REV AT RISK · IGNORE

**Columns in the Flex window:** SKU (name, with the code below it) · VENDOR · DC · DRIVER · DEVIATION · Q ORIGINAL · FLEX Δ · REVISED · OUTCOME · OVERRIDE · REV AT RISK · IGNORE

How values look:
- **SKU:** the name, cut short with "…" if long; the SKU code shows instead of the name when there is no name.
- **VENDOR / DC:** the name, or the code when there is no name; "—" when neither exists.
- **ZONE** badge: liquid (teal), slushy (purple), any other value (amber). "—" in an amber badge when missing.
- **DAYS COVER:** a small bar (full at 30 days or more) plus "Nd". Red when 7 days or less, amber for 8–14 days, green for 15 days or more. Shows "Unknown" (grey, empty bar) when not available.
- **SS (Z\*):** safety stock in units, shown in bold red when ON HAND is below it, with a small "Z…" value next to it (not shown when missing or 0).
- **ON HAND / ON ORDER:** whole numbers; 0 when missing.
- **REC QTY:** "—" when the recommendation is 0.
- **DRIVER** (Flex): purple badge with the driver code, "—" when missing.
- **DEVIATION** (Flex): e.g. "+12%" with a small "±N%" bound next to it. Red and bold when the change (ignoring its sign) is larger than the bound, amber otherwise. When no bound is set, any change other than 0% shows red. Shows "0%" when missing.
- **Q ORIGINAL** (Flex): whole number; 0 when missing.
- **FLEX Δ** (Flex): "+N" in green when 0 or more, "-N" in red when negative; "+0" when missing.
- **REVISED** (Flex) = Q ORIGINAL + FLEX Δ.
- **OUTCOME** badge (Flex): auto-applied (teal), escalated (amber), blocked or any other value (red). "—" in a red badge when missing.
- **REV AT RISK:** an amount in red, or "—" when 0. The format and value are not checked (see A8).
- A row that is ignored (saved or just ticked) is shown faded.

## Editable fields (per table row)

| Field | Type | Required | Limits | Default | Notes |
|---|---|---|---|---|---|
| Override | Number box | No | Whole number, **0 or more**. Decimals are cut to the whole number (e.g. 10.7 becomes 10). Clearing the box or typing text sets it to 0 (the box then shows 0). The box cannot hold a lone "-": typing "-" first turns the box into 0. A negative number can still be entered, e.g. with the down-arrow key or spinner below 0, and is refused on Save. Values up to 2,147,483,647 can be saved; larger values are refused on Save (see A4). | The current saved override (the recommended quantity until someone changes it) | Plan window: only shown when REC QTY is above 0, otherwise "—". Flex window: always shown. Can still be typed in while a Save or Approve is running. |
| Reason | Text box | No | No length limit (see A5). Text is saved exactly as typed, including spaces. | Empty | Placeholder "reason (optional)". Appears under Override once the row's Override or Ignore has been touched, and stays until the row is saved or the page reloads, even if the value is changed back. A Reason on its own does not count as a change: it is only saved together with a changed Override or Ignore. |
| Ignore | Checkbox | No | — | The saved value (usually unticked) | Greyed out while a Save or Approve is running (and for approved rows, which normally do not appear in the table). A ticked row is shown faded. |

## Buttons

| Button | What it does |
|---|---|
| Vendor | Already selected. No change. |
| Distribution | Disabled ("coming soon"). |
| Plan window / Flex window | Switches the whole page to that window and reloads the data. **Unsaved edits are thrown away** once the new data arrives. |
| DC: All DCs | Does nothing. |
| **Save (N)** | Saves all changed rows (Override, Ignore and, with them, Reason) at the same time. See "What happens after Save" below. |
| **Approve (N)** | Approves **all** rows that can be approved, in one go. There is no way to pick single rows. It is all-or-nothing: if any one row is refused, nothing is approved. After approval the page reloads and approved rows drop out of the table. |

What happens after Save:
- **All rows save:** the rows keep their new values, the Reason boxes disappear, and the page reloads its data. Saved ignored rows move to the bottom of the table.
- **No rows save:** a red error lists them, and all edits stay on screen (still counted in Save) so you can try again.
- **Some rows save and some fail:** the page reloads because something was saved. The reload clears the red error almost at once and throws away the failed rows' edits, so the failed rows go back to their last saved values. See A12.

## Error messages the user sees

All shown in the red box under the control bar.

| Situation | Message |
|---|---|
| One or more rows failed to save (e.g. a negative Override, a value that is too large, a read-only user, or a row that was approved meanwhile) | Failed to save X of Y change(s) — exactly "Failed to save X of Y change: <names>" when Y is 1 and "Failed to save X of Y changes: <names>" when Y is more than 1. Names are the SKU names, comma-separated (an internal recommendation code shows for a SKU with no name). Example: "Failed to save 1 of 1 change: <SKU name>". The specific reason is not shown. |
| User has no permission to view the page | Missing supply.protection.read permission |
| Read-only user clicks Approve | Missing supply.protection.action permission |
| Read-only user clicks Save | Failed to save X of Y change(s): … (as above) |
| User has the action permission but not the approver role the approval step needs | Role '<role name>' required to approve (see A13) |
| A Plan row in the batch has an order quantity of 0 (REC QTY 0, or a saved Override of 0) | Cannot approve recommendations: <recommendation code>: order quantity must be greater than 0 (several problems are joined with "; "). Other possible problems in the same message: "already approved", "ignored", "missing vendor", "missing sku or location". |
| Rows in the batch come from different planning runs | All recommendations must belong to the same supply run |
| A row was ignored or approved by someone else since the page loaded | A message starting "Cannot approve ignored recommendations:" or "Cannot approve recommendations:" followed by internal codes |
| Two people approving at the same time (system busy) | Approve failed due to database deadlock; please retry — or — Approve timed out waiting for database locks; please retry |
| Approval feature temporarily unavailable | Workflow registry unavailable — approval-flow not loaded (the approval did not happen) |
| The approval step is in the wrong state (e.g. already finished) | A message starting "Workflow is …", e.g. "Workflow is in terminal step '<step>'" |
| Other approval failure | Approve failed |
| Too many requests from this computer in one minute | Rate limit exceeded — retry after 60 seconds |
| Network down or service not reachable | A short technical message from the browser, e.g. "Failed to fetch" |

Data that cannot be loaded because of a problem on the server side usually shows **no** error: the table says "No recommendations for this window.", the cards show 0 and the distribution bars show 0. A red error appears on loading only for permission, network or similar problems.

If the session has expired, the page quietly renews it. If that is not possible, the user is sent to the Sign in page and brought back here afterwards.

## Business rules

1. The page opens on **Vendor** and **Plan window**, for **All DCs**. The chosen window is not remembered: a browser refresh goes back to Plan window.
2. Nothing is saved until **Save** is clicked. Changing Override or Ignore only marks the row as changed and raises the Save count. Typing a Reason alone does not mark the row as changed.
3. Changing a value back to its saved value removes that row from the Save count (the Reason box stays visible).
4. Override must be a whole number of 0 or more.
5. **Approve** counts only rows in the table that are not yet approved and are not ignored (including unsaved Ignore ticks). In the Flex window, rows with outcome **blocked** or **escalated** cannot be approved and are not counted.
6. In the Plan window, every counted row must have an order quantity above 0 (the saved Override, or REC QTY if no override). If even one counted row has 0, Approve fails for all rows. To approve the others, tick Ignore on the zero-quantity rows and Save first.
7. Approve does **not** save pending edits first. Approve uses the **saved** values; unsaved Override, Ignore and Reason edits are thrown away when the page reloads after approval. An unsaved Ignore tick still leaves that row out of the approval.
8. Ignored rows stay in the table (faded, at the bottom after a reload) but are left out of the alerts panel, the critical/warning counts, the cards, the distribution panel and approval.
9. Rows that are already approved are not shown in the table and cannot be edited or ignored.
10. The alerts panel shows critical and warning rows first. If there are none, it shows the 6 rows with the highest revenue at risk (these can include rows with no revenue at risk).
11. The table shows up to 200 rows: not-ignored rows first, then by risk (critical, warning, monitor, then others), then by revenue at risk (highest first). There is no paging, search or column sort, and no message when more than 200 rows exist.
12. While a Save or Approve is running, both buttons and the Ignore checkboxes are greyed out (Approve shows "Working…", Save shows "Saving…"). Override and Reason boxes stay usable.
13. A saved Override with a non-blank Reason can appear in the activity feed (notifications) as "<person> overrode order qty to <qty> for <SKU> — <reason>". This is outside this page's scope.

## Who can use this page

- View: all roles listed in the app overview (Viewer, Planner and up).
- Edit, Save and Approve: Cluster Planner, Manager, DMM, Head of Planning, Director of Planning and Admin roles. Approve may also need the approver role set up for the approval step (see A13).
- Viewer and Planner: view only. They see the same controls (nothing is hidden or greyed out for them); Save and Approve fail with a red error.
- A user with no role sees "Missing supply.protection.read permission" and no data.

## Assumptions

- **A1.** The data depends on the test environment. An "empty" page means no recommendations exist for the chosen window: cards show 0, alerts say "No open alerts.", the distribution bars show "0 SKUs" and "0%", and the table says "No recommendations for this window." The same view can also mean the data failed to load on the server side (no error is shown).
- **A2.** Approval and permission error texts are technical sentences from the server and may include internal codes. They are listed above as they are today; testers should check that a red error appears and that nothing changes, and treat the exact text as secondary.
- **A3.** Which roles have which permission comes from the environment's role set-up. The role list above is the standard set-up; confirm it for the test environment.
- **A4.** The app has no business maximum for Override. Values up to 2,147,483,647 are accepted; larger ones fail to save. Please confirm the intended maximum.
- **A5.** No length limit is enforced on Reason. Please confirm the intended maximum.
- **A6.** No confirmation pop-up appears before Approve or Save, and no success message appears after. Success is seen only by the counts and table refreshing.
- **A7.** Leaving the page or refreshing the browser with unsaved edits gives no warning, and the edits are lost.
- **A8. Answered (2 Dec 2026).** The team confirmed there is no fixed amount format. Tests check only that amounts are shown (on the Revenue at Risk card, in the alerts panel and in the REV AT RISK column), not their format, currency or value.
- **A9.** "slushy" and "liquid" are planning-horizon terms shown as-is, with no explanation on screen.
- **A10.** Typing a decimal or a negative number in Override does not show an error until Save is clicked.
- **A11.** Card figures and the distribution panel are refreshed separately from the table and may lag behind it for several minutes after a Save or Approve. Testers should check the table straight away and the cards/panel later.
- **A12.** When a Save partly fails, the red error disappears and the failed rows lose their edits because of the reload. This looks like a defect; please confirm the intended behaviour (the intent appears to be: error stays and failed rows keep their edits).
- **A13.** The approval step can require a specific approver role that is set up per environment. A user who can Save may still get "Role '…' required to approve". Confirm which accounts can approve in the test environment.
- **A14.** Saving a very large number of changed rows at once (more than about 100) may hit the per-minute request limit, and some rows may then fail to save.
