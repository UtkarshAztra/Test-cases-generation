# UI Patterns — Aurora

Behaviour shared across many pages. Test steps can reuse this wording instead of describing the same thing again on every page. Exact on-screen text is in "quotes". Words in **bold** are buttons or labels.

## 1. App shell (every page after sign-in)

### Left menu
See pages-index.md, "How the left menu works", for groups, highlight, collapse and Search.

### Top bar (fixed at the top, about 48 px tall)

| Item | What the user sees | Behaviour |
|---|---|---|
| Aurora logo | Shown at the left only while the left menu is collapsed | Not clickable |
| Page title | Group name, a small arrow, then the page title, e.g. "Plan › Supply Planning" | Home, Settings, Co-Pilot and Onboarding show the title only. Planner Home, Merchandising (and its workflow page) and Inventory Twin show just "Aurora". Analytics shows "Plan → Demand › Analytics" although it sits under Monitor in the menu. |
| Engine status | Coloured dot plus "Engine <date, time>", e.g. "Engine Nov 30, 09:15 AM". Shows "Engine —" when the time is unknown. | Green dot: the last planning-engine run was OK. Amber: not run this week, or unknown. Red: the last run failed; hovering the text shows "Latest run failed <date time>: <reason>". Not clickable. |
| Notifications bell | Bell icon with a red count badge for unread items; above 9 it shows "9+". No badge when there are no unread items. | Opens the **Agent Feed** panel (below). |
| User avatar | Round badge with two initials | **Not clickable. There is no user menu, profile or Sign out option.** Every user sees the same initials (A1). |

### Agent Feed (opened by the bell)
- A panel drops down under the top bar on the right. Its title is "Agent Feed", with a ✓✓ button (hover text "Mark all read") and an **×** close button.
- Items are grouped under "LAST HOUR" and "EARLIER"; Earlier shows at most 30.
- Each item shows an agent-name tag, the time (e.g. "09:15 AM") and a one-line message. Unread items have a light purple background.
- Clicking an item marks it as read, and the bell count goes down by one.
- Some items show product or vendor names as purple links. Clicking one opens the **detail side panel** (below).
- When there are no items: "No agent notifications yet".
- The panel stays open until **×** is clicked. Clicking elsewhere on the page does not close it.
- The feed contents are **demo messages**. About 8 appear on sign-in and one more is added every 30 seconds, so the unread count keeps rising while the app is open. The list starts again after a browser refresh (A2).

### Detail side panel
- Opened by clicking a product, vendor or order link in the Agent Feed, on Orders, on Vendors or on Disruptions. It slides in from the right.
- It shows a type tag (e.g. "SKU", "VENDOR", "ORDER"), a code, a name, and an **×** close button.
- Tabs: **Forecast**, **Supply**, **Orders**, **Vendor**, **Risk**, **Finance**.
- Contents are demo data. Tabs without content show "<tab> details for <name>". Orders and other types show "Entity details for <type>".

### "CONNECTED CONTEXT" strip
- A box at the bottom of many demo pages: Orders, Trade Promo, Finance, Inbound, Routing, Warehouse, Vendors, Collaboration, Network, Production, Disruptions and Sustainability.
- It holds pill links such as "← Risk: 2 vendors with elevated risk" or "Finance: … →". Each link opens the named page. The texts are fixed.

### Signing in, session and loading the app
- While the app checks the sign-in: a spinner and "Loading Aurora...".
- After single sign-on: a spinner and "Completing sign-in...".
- If the sign-in has expired and cannot be renewed, the user is sent to **Sign in**, and returns to the same page after signing in again.
- If single sign-on fails, the user lands back on **Sign in** with no error message (A3).

## 2. Command bar (Search / Ctrl+K)
See pages-index.md. Exact texts: placeholder "Search or navigate...", empty result "No results found". It lists pages only.

## 3. Loading states

| Pattern | What the user sees | Where |
|---|---|---|
| Full-page spinner | Spinner and "Loading Aurora..." or "Completing sign-in..." | App start, single sign-on |
| Button busy text | The button label changes and the button greys out: "Signing in…", "Saving…", "Working…", "Approving…", "Rejecting…", "Committing…", "Applying…", "Staging…", "Running model…" | Login, Supply Protection, Supply Planning, Demand Workspace, Inventory Twin dialogs |
| Small status text | "Updating…" (Supply Protection cards and panel), "Updating grid…" (Demand Workspace grid), "Reading signals…", "Loading gate status…", "Loading plan state…", "Loading…" on **Load more** | Supply Protection, Demand Workspace, Supply Planning |
| Table text | "Loading recommendations…" | Supply Protection |
| Skeleton bars | Grey pulsing bars shaped like the content (no text) | Planner Home, Demand Workspace, Analytics, Cold Start, Inventory Twin, Supply Planning |
| Embedded page | Spinner and "Loading Agents Dashboard…" | Agents Dashboard |
| Chat | "Loading conversation…"; tool steps show "Running…" | Co-Pilot |

Demo pages have no loading state: their content appears at once.

## 4. Error display

There are **no pop-up toast messages anywhere in the app.** Errors appear in one of four ways:

| Pattern | Look | Exact wording pattern | Where |
|---|---|---|---|
| Red box at the top of the form or page | Light red box, red text | Login: "Email and password are required." or the server's message. Supply Protection: "Failed to save X of Y change(s): …". Demand Workspace: "Demand workspace unavailable: <reason>", "Lens approval failed: <reason>" | Login, Supply Protection, Demand Workspace |
| Section failed to load | Centred grey text inside the card, sometimes with the server's reason and a **Retry** button | "Unable to load <what>", e.g. "Unable to load decisions", "Unable to load the SKU roster", "Unable to load Department Performance", "Unable to load the item queue", "Unable to load the planning grid", "Unable to load agent alerts" | Supply Planning (with **Retry**), Inventory Twin, Analytics, Cold Start, Demand Workspace |
| Small coloured note next to the button | Red note for failure, green for success | The server's sentence, or for example "Needs planning-manager role", "Something went wrong — please try again", "Override on <row> wasn't saved: …" | Supply Planning, Inventory Twin, Demand Workspace, Cold Start |
| Error inside a confirmation dialog | Red box inside the dialog. The dialog stays open and the confirm button changes to **Try again** | The server's message | Every confirmation dialog (section 8) |

Notes:
- Most error texts are the server's own sentence, so the exact wording can vary. Tests should check that an error appears in the right place and that nothing changed.
- Some sections hide themselves when they fail, with no message: Weather Alerts and Event Alerts on Planner Home.
- On Planner Home, a failed Activity Feed looks the same as an empty one.

## 5. Empty states
Grey centred text, sometimes with a second line. Examples by page:

| Page | Text |
|---|---|
| Supply Protection | "No recommendations for this window.", "No open alerts." |
| Supply Planning | "No decisions in this filter", "Select a decision" / "The breakdown, context, and actions appear here.", "No SKU × location rows in this plan.", "No active POs reported for this SKU." |
| Inventory Twin | "No simulated SKUs in this bucket.", "No runs yet.", "No active policy" (badge), "No budget set" |
| Planner Home | "No regions available" (and the same for channels, stores, divisions, departments), "No demand data available", "No activity yet" / "Commits, overrides and alerts will appear here.", "No weather events for this scope in the next N weeks" |
| Analytics | "No variance data for this week", "No department data available", "No open planner alerts" |
| Cold Start | "No pending items", "No item selected", "No comparison items served.", "Reviewed" / "No further actions available for this item" |
| Demand Workspace | "No open agent alerts", "No open decisions." |
| Home | "No agent alerts. Aurora is up to date." |
| Co-Pilot | "No saved chats yet." |
| Merchandising workflow | "No commits yet for <season>.", "Plan is clean" |
| Agent Feed | "No agent notifications yet" |
| Command bar | "No results found" |

## 6. Success feedback
- **No toasts.** Success shows in one of these ways:
  - The data refreshes and counts change, with no message. Example: Supply Protection after Save or Approve.
  - A small green note near the button. Examples: Supply Planning "Recorded: <status>.", "Staged W14 override: Nu.", "Approved N shaping recommendation(s) · N not approved.", "Accepted — plan vN · …"; Merchandising "Committed · id <id>"; Cold Start "N ejected — re-score queued."
  - The button or row changes state. Examples: "Applied to plan", "Already reviewed · <date>", "Approved", "Committed".

## 7. Disabled buttons
- A disabled button is **faded (about half opacity), does not react to hover, and cannot be clicked**. Nothing happens and no message appears.
- Common reasons and their hover texts:
  - Nothing to save or approve: Supply Protection **Save** and **Approve** without a count.
  - An action is already running: busy text as in section 3.
  - A required field is empty: Onboarding **Continue** until an industry is chosen; "Reason (required)" before **Confirm cancel / reject / rollback**; Consensus starter prompts until a Plan ID is entered.
  - Not available yet: "Internal transfers — coming soon" (Supply Protection), "Distribution planning — coming soon" (Supply Planning), "Not yet available for Cold Start", the Demand Workspace Models toggles, **Propose override →** on Inventory Twin.
  - The server does not allow the action for this user or plan. On some pages the button is then **hidden** rather than greyed out: Inventory **Activate** / **Rerun**, Cold Start actions, **Approve lens**.

## 8. Confirmation dialogs
All use the same pop-up: a dark overlay, a title, a body text, a grey **Cancel** button on the left and the action button on the right.
- While the action runs, both buttons are greyed out, the action button reads "Working…", and the dialog cannot be closed.
- If the action fails, the error shows inside the dialog and the action button reads "Try again".
- Esc or clicking outside closes the dialog (except while it is working).

| Page | Title | Action button |
|---|---|---|
| Inventory Twin | "Activate <version>?" | **Activate** |
| Inventory Twin | "Rerun the DES simulation?" (has a **Reason** drop-down: Manual / Budget change / Drift signal) | **Rerun** |
| Supply Planning | "Approve all ready recommendations?" | **Approve ready** |
| Supply Planning | "Accept the constrained forecast as the plan?" | **Accept plan** |
| Supply Planning | "Share the forecast with S&OP?" | **Share with S&OP** |
| Co-Pilot | "Start a new conversation?" | **New conversation** |
| Co-Pilot | "Delete this chat?" | **Delete chat** (red) |
| Co-Pilot (Consensus) | "Reopen this plan?" | **Reopen plan** |

- **Inline confirmation, no pop-up.** Demand Workspace **Commit division** → **Confirm commit** / **Cancel**. Cancel, reject and rollback need a "Reason (required)" before **Confirm …**.
- **No confirmation at all.** Supply Protection Save and Approve, Cold Start Accept / Adjust & Re-Run / Reject, Merchandising **Commit plan**, Login.

## 9. Tables
- Column headings are small grey CAPITAL letters. The heading row stays visible while the table scrolls inside its card.
- **Missing values show "—"** on every live page.
- **No click-to-sort column headings anywhere.** Order is fixed by the page. Inventory Twin has a **Sort:** drop-down (Weekly demand / Working capital / WOS (weeks) / Regret / SKU id).
- **Paging:**
  - Inventory Twin SKUs: 25 per page, "1–25 of 1,234", **Prev** / **Next**.
  - Supply Planning SKU × location: 50 per page, "Page N · N SKU·locations", **Previous** / **Next**.
  - Supply Planning decision feed: **Load more**.
  - Supply Protection: up to 200 rows, no paging.
  - Demo pages: short fixed lists, no paging.
- **No search box** inside any table.
- Coloured status tags (badges): red = critical / at risk, amber = warning, purple or teal = info / OK.

## 10. Number, currency and date formats

| Kind | Examples | Where |
|---|---|---|
| Money, thousands | "$12K", "$284K" (examples only) | Supply Protection, demo pages |
| Money, compact | "$1.2M", "$1.23M", "$45k" (Inventory uses a small "k"), "$512" | Supply Planning, Inventory Twin, Merchandising ("$45.6K") |
| Money, whole / change | "$12,345", "+$1,200", "−$1,200" | Inventory Twin |
| Counts | Thousands separators: "1,234"; units "1,234 u" or "N units" | All live pages |
| Percent | "94.2%", "+2.4%" (change), "±N%" | All |
| Weeks | "W15", "W17"; weeks of supply "4.2w" / "Nw"; horizon "<n> wks" | Planner Home, Demand, Supply Planning |
| Days | "5d", "38 days" | Supply Protection, demo pages |
| Date and time | "Nov 30, 09:15 AM" (top bar), "Mar 5, 2026, 2:05 PM" (Supply Planning), "5 Mar, 14:05" (Inventory Twin, day-first, 24-hour), "Mar 5" (Co-Pilot history) | The formats differ between pages (A4) |

**Money amounts:** the team confirmed there is no fixed amount format (2 Dec 2026). The money rows above only show what pages display today. Test cases check that an amount is shown, not its format, currency or value.
| Missing | "—" | All live pages |

All amounts are in US dollars. No page offers a currency or locale setting.

## 11. Theme
- **Light theme only.** There is no light/dark switch, and the app does not follow the computer's dark-mode setting.
- Colour meanings: red (coral) = bad or critical, amber = warning, teal/green = good, purple = primary buttons, links and the selected item.
- A diagonal orange **"MOCK"** ribbon in a card's corner means that card shows sample data. Examples: Planner Home "Action Required", Analytics "Model Health", Demand Workspace lists and the Governance checklist.

## 12. Responsive behaviour (narrow windows)
- Aurora is built for desktop. The left menu stays fixed at full width or icon width and **does not collapse by itself**. Most pages use fixed column layouts that do not rearrange.
- Standard width breakpoints are used where defined: 640, 768, 1024 and 1280 px.
- **Login:** below 1024 px the dark left panel is hidden and a small Aurora logo shows above the form. At 1280 px and wider the dark panel is wider.
- **Co-Pilot:** below 1024 px the chat history side panel is hidden. From 640 px the starter prompts sit in 2 columns.
- **Merchandising hub:** workflow cards in 1 column below 768 px, 2 columns from 768 px, 3 columns from 1280 px.
- **Demand Workspace simulator:** lever cards in 2 columns from 768 px and 4 from 1280 px.
- **Everywhere else:** at narrow widths content is squeezed or cut off, and wide tables scroll sideways inside their card (A5).

## Assumptions
- **A1.** The avatar initials are fixed in the app and are not the signed-in user's initials. The app does not show the user's name or role anywhere.
- **A2.** Agent Feed, Home "Agent Alerts" and Control Tower "Today's Agent Activity" are generated demo messages, not real events. Their count and wording change over time and after a refresh. Do not write tests that expect a fixed list.
- **A3.** A failed single sign-on brings the user back to Sign in with no explanation. This may be a gap worth raising.
- **A4.** Date formats are not consistent between pages. Check this with the product owner before writing tests that expect one format.
- **A5.** Behaviour on phones and small tablets is untested and is assumed not to be supported.
- **A6.** There is no Sign out option on screen. To test signing in as a different user, use a private browser window or clear the site data.
- **A7.** Server error messages are shown as the server words them, so they may change between releases. Tests should check where the error appears and its colour, not the full sentence, unless the text is listed in a page document.
