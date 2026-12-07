# Requirements Index — Aurora

This file lists the written requirements found in the Aurora code repository. For each page it says whether the docs still match the screen that is actually built.

All paths are relative to the repository root. "Built UI" means the page as it exists in the code today.

**Verdicts used**

| Verdict | Meaning |
|---|---|
| Matches | The doc describes what is on screen. Small gaps only. |
| Partly | Some of the doc is true, some is missing or different. |
| Outdated | The doc describes an older design. Most labels, views or buttons are different. |
| Not built | The page the doc describes does not exist. |

## Index by page

| Page (URL) | Requirement docs found | What they cover | Match with built UI | Main differences (user-visible) |
|---|---|---|---|---|
| **Login** (`/login`) | No page doc. Indirect only: `docs/implementation-plan/sprints/sprint-01-week-1.md` (FE-3), `docs/implementation-plan/sprints/sprint-02-week-2.md` (FE-12), `docs/architecture/06-security-compliance.md` (section 6.5) | Sign-in flow, session renewal, redirect to login when the session ends, single sign-on | Partly | Docs say users sign in with company single sign-on (SSO). The built page signs in with **Email** and **Password**. The **Continue with SSO** button only appears when SSO is switched on for the environment. Docs say the user lands on Planner Home after login. The built page lands on **Home**, or on the page the user first tried to open. |
| **Home** (`/home`) | `apps/ui/app/(app)/home/FRD.md`, `apps/ui/app/(app)/home/requirements.md`, `docs/architecture/flows/01-home.md` | Landing hub: KPI bar, workbench cards, Priority Queue, Agent Alerts, Live Feed | Matches (layout); not wired | Labels and layout match. The data on screen is sample data. **View all**, Priority Queue rows, **Accept** and **Dismiss** do nothing when clicked. The fifth queue item is called "Agent Alert", not "Sensing Signal". "OTB Utilisation" does not change to "Budget Utilisation". There is no automatic refresh. |
| **Planner Home** (`/planner`) | `apps/ui/app/(app)/planner/FRD.md`, `apps/ui/app/(app)/planner/requirements.md`, `docs/architecture/flows/02-planner-home.md`, `docs/architecture/mapping/01-planner-home.md` | Monitoring dashboard: filter sidebar, KPI row, demand curve, Activity Feed, Action Required, Agent Decision Workflows | Partly | Filters only apply after clicking **Apply filters (N)**. There is also a **Clear all filters** button. The header shows a week (for example "W29"), not a season and period. The two docs list different KPIs. The screen shows the requirements.md set: Forecast, Plan, Plan Variance, On Hand, AVG WOS, AVG Bias, Ensemble Conf. The Agent Decision Workflows cards are redesigned ("Execution gap" / "Structural gap", with **Dismiss**). **Weather Alerts** and **Event Alerts** sections are not in the docs. **Review** and **Dismiss** on action cards do nothing. |
| **Merchandising** (`/planner/merchandising`) | None | — | No doc | Page shows "Merchandising Planning", an "Active season" picker and a step-by-step workflow runner. No written requirements exist. |
| **Demand Workspace** (`/demand`) | `apps/ui/app/(app)/demand/FRD.md`, `apps/ui/app/(app)/demand/requirements.md`, `docs/architecture/flows/03-demand-workspace.md`, `docs/architecture/mapping/02-demand-workspace.md` | 7-step workflow (Review, Sensing, Events, Price, Promo, Simulate, Commit) | Outdated | The 7 steps have been replaced by 4 lenses: **Demand Review**, **Sales Review**, **Category Review**, **Consensus Workbench**. Each has **Approve lens**. The Simulate step is not built: no Run Simulation, Save Version or Compare. Commit is now "Governance & commit" inside Consensus. Horizon names differ (for example "Short · 4 wks / Mid · 8 wks / Long · 13 wks"). The baseline KPI bar is missing. |
| **Cold Start** (`/demand/cold-start`) | `apps/ui/app/(app)/demand/cold-start/FRD.md`, `docs/architecture/flows/04-cold-start.md`, `docs/architecture/mapping/05-cold-start.md` | Forecasting new items from similar existing items | Partly | D2C and Omni views are disabled ("Not yet available for Cold Start"). There are new phase tabs: **All / Pre-launch / In-life**. The Embedding Dimensions panel is replaced by "How we built this forecast". Neighbours are now called **Comparison items**. Only 3 are shown, with **Eject** / **Undo** and no weight sliders. There is a new **Reject** button. There is no "Open in Demand Workspace" button. |
| **Supply Protection** (`/supply`) | `apps/ui/app/(app)/supply/FRD.md`, `apps/ui/app/(app)/supply/requirements.md`, `docs/PRODUCT-OVERVIEW-V2.md` (section 2.5), `docs/architecture/mapping/03-supply-protection.md` | Older design: stockout prevention with Store / D2C / Omni planner views | **Outdated** | See "Supply Protection: old docs vs built page" below. |
| **Supply Protection** (`/supply`) | `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md` (v2), `docs/architecture/flows/05-supply-protection.md` | Current design: Vendor source, Plan window / Flex window, one Approve action | Matches | These two docs describe the built page. The UI does not show the "unknown cover" count from the distribution data. The DC picker shows "All DCs" but does not open a list. |
| **Supply Planning** (`/supply/planning`, page title "Vendor Order Planning") | `apps/ui/app/(app)/supply/planning/FRD.md`, `docs/api-contracts/API-CONTRACT-SUPPLY-PLANNING.md`, `docs/architecture/flows/12-supply-decisions.md`, `docs/architecture/flows/13-constrained-plan.md` | Tabs **Decisions** and **Constrained Plan**; shaping and flex decisions; constrained vs unconstrained forecast | Matches | The KPI strip has 5 cards (Open Decisions, Shaping Pending, Flex Triggers, Constrained Gap, Planned Orders). The doc lists 4. **Distribution Orders** is locked ("coming soon"). |
| Supply Planning (work tracker) | `apps/ui/app/(app)/supply/DEMAND_SHAPING_GAP_TRACKER.md` | Developer to-do list for wiring the Demand Shaping inbox | Partly | This is a work log, not a requirement. It still mentions a "Constrained Forecast tab" and Store/D2C/Omni sample data, which were later replaced. Do not use it for acceptance criteria. |
| **S&OP Command** (`/saop`) | `apps/ui/app/(app)/saop/FRD.md`, `docs/architecture/flows/06-saop.md`, `docs/api-contracts/API-CONTRACT-SAOP.md` | 5-step S&OP cycle with sign-off per step and plan approval | Partly | Demand Review and Supply Review are view only ("View only · committed upstream"). They have no Sign Off buttons. The Financial Recon table is redesigned (Plan Rev, Target, Variance, Margin, Disposition, with **Accept** / **Flag as gap**). A new "Spend Fit — Budget & Limits" card is added. Scenario Comparison is replaced by a read-only "Plan Lens Stack". There are new **Attach Decision** and **Finalize → Exec Review** buttons. |
| **Orders** (`/commercial/orders`) | `apps/ui/app/(app)/execute/orders/FRD.md` (describes `/execute/orders`) | Approve, batch and release agent-proposed orders | Not built | The menu item "Orders" opens a different, simpler page. KPIs: Open Orders, At-Risk, On-Time Rate, Revenue Pipeline, ATP Coverage. It has one "Order Queue" table and an "Exception Queue". There are no order-type tabs, batch actions, compliance blocks or approval badges. |
| **Returns** (`/logistics/returns`) | `apps/ui/app/(app)/logistics/returns/FRD.md`, `docs/architecture/flows/07-returns.md`, `docs/architecture/mapping/04-returns.md` | Returns with Store / D2C / Omni views, reasons, disposition, impact | Matches | Minor gaps only. "Write-off" is not labelled "Write-off / Liquidate". The Omni view shows the same disposition figures as Store. There is no "View Inventory Impact →" link. Clicking a SKU name does nothing. |

### Supply Protection: old docs vs built page

| Area | Old docs (FRD.md, requirements.md, product overview, mapping 03) | Built page |
|---|---|---|
| View switch | Store / D2C / Omni | **Vendor** (active) / **Distribution** (disabled, tooltip "Internal transfers — coming soon") |
| Time window | Protection window 7d / 15d / 30d | **Window**: **Plan window** / **Flex window** |
| Location filter | Store / FC / path dropdown | "DC — All DCs" (no list opens) |
| Page title in bar | — | "Supply Protection — External (Vendor)" |
| KPI cards | Per view, e.g. Revenue at Risk, SKUs at Risk, Service Level, Stockouts 7D | Plan: Revenue at Risk, SKUs at Risk, Service Level, Plan Orders. Flex: Revenue at Risk, Flex Triggers, Auto-applied, Escalations |
| Action buttons | Create PO Draft, Approve Critical, Approve Overrides, Create Restock Order, Expedite In-Transit, Approve Transfers, Rebalance Inventory, Create DC→Store PO | One **Approve (N)** button in the bar and one **Save (N)** button above the table |
| Distribution chart | Buckets 0-7d, 7-15d, 15-30d, 30+d | Plan: 0-7d, 7-14d, 14-30d, 30+d. Flex: "Flex Outcome Distribution" (auto-applied, escalated, blocked) |
| Table columns | SKU, Department, Days Cover, On Hand, On Order, Rec Qty, Override Qty, Rev at Risk, Ignore | Plan: SKU, VENDOR, DC, ZONE, DAYS COVER, SS (Z*), ON HAND, ON ORDER, REC QTY, OVERRIDE, REV AT RISK, IGNORE. Flex: SKU, VENDOR, DC, DRIVER, DEVIATION, Q ORIGINAL, FLEX Δ, REVISED, OUTCOME, OVERRIDE, REV AT RISK, IGNORE |
| Saving edits | Override and Ignore save at once | Edits are held until **Save** is clicked. An optional "reason (optional)" box appears on an edited row |
| Transfer Opportunities panel (Omni) | Present | Not built |
| Click SKU to open a detail panel | Present | Not built |
| Sort options (cover / risk / qty) | Present | Not on screen; rows always come sorted by risk |
| Route in mapping doc | `/supply/protection` with Override, Vendor Selector and Batch Approve pop-ups | `/supply`, no pop-ups |

## How to use these docs for test cases

**Safe to take acceptance criteria from (after a quick check):**
- `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md` and `docs/architecture/flows/05-supply-protection.md`, for Supply Protection.
- `apps/ui/app/(app)/supply/planning/FRD.md`, for Supply Planning.
- `apps/ui/app/(app)/logistics/returns/FRD.md`, for Returns. Ignore the click-through links listed above.
- `apps/ui/app/(app)/home/FRD.md` and `requirements.md`, for labels and layout only. Buttons there do nothing yet.

**Do not use without checking the built page first:**
- `apps/ui/app/(app)/supply/FRD.md`, `apps/ui/app/(app)/supply/requirements.md`, `docs/PRODUCT-OVERVIEW-V2.md` section 2.5 and `docs/architecture/mapping/03-supply-protection.md`. They describe Store/D2C/Omni views, 7d/15d/30d windows and buttons that no longer exist.
- `apps/ui/app/(app)/demand/FRD.md` and `requirements.md`. The 7-step design was replaced by 4 lenses.
- `apps/ui/app/(app)/execute/orders/FRD.md`. The page is not built.
- `apps/ui/app/(app)/saop/FRD.md`. Sign-off buttons and Scenario Comparison have changed.
- `apps/ui/app/(app)/planner/FRD.md`. Its KPI list contradicts requirements.md and the screen.
- `apps/ui/app/(app)/demand/cold-start/FRD.md`. Neighbour sliders and the embedding panel are gone.
- `apps/ui/app/(app)/supply/DEMAND_SHAPING_GAP_TRACKER.md`. It is a developer to-do list.
- Sprint plans for Login. They say SSO and "lands on Planner Home". The built page differs.

**General rules**
- When a user story uses words like "Store view", "D2C view", "Omni view", "7d / 15d / 30d", "Create PO Draft" or "Approve Critical" for Supply Protection, flag it. Those controls are not on the built page.
- Where docs disagree, trust the label on screen. Note the doc gap in the test case as an open question.
- Many numbers shown in docs (for example $17K, 96.2%) are sample values. Do not use them as expected results.

## Requirement statements usable as acceptance criteria

These statements are in the docs **and** true of the built page today.

### Supply Protection (`/supply`)

1. The page opens from the left menu **Plan → Supply Protection**. The top bar shows "Plan" and "Supply Protection". — `apps/ui/app/(app)/supply/FRD.md`, `apps/ui/app/(app)/supply/requirements.md` (route `/supply`)
2. The supply source switch shows **Vendor** as selected. **Distribution** is shown but cannot be selected. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md` (v1 supports vendor only)
3. The **Window** switch has two options, **Plan window** and **Flex window**. Plan window is selected when the page opens. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`, `docs/architecture/flows/05-supply-protection.md`
4. Switching the window reloads the KPI cards, the alerts panel, the distribution chart and the table for that window. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`
5. In Plan window, four KPI cards show: **Revenue at Risk**, **SKUs at Risk**, **Service Level** and **Plan Orders**. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`
6. In Flex window, four KPI cards show: **Revenue at Risk**, **Flex Triggers**, **Auto-applied** and **Escalations**. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`
7. The left panel shows at most 6 alert items. It is titled **Risk Alerts** in Plan window and **Flex Alerts** in Flex window. — `apps/ui/app/(app)/supply/FRD.md` (FR-SP-003, top 6), `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md` (alerts are the top rows of the table)
8. In Plan window, the **Days of Cover Distribution** chart shows four bands: 0-7d, 7-14d, 14-30d and 30+d. Each band shows a SKU count and a percentage. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`
9. In Flex window, the chart is titled **Flex Outcome Distribution** and shows the bands auto-applied, escalated and blocked. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`
10. In Plan window, the table **Planned Order Recommendations** has the columns SKU, VENDOR, DC, ZONE, DAYS COVER, SS (Z*), ON HAND, ON ORDER, REC QTY, OVERRIDE, REV AT RISK, IGNORE. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`, `docs/architecture/flows/05-supply-protection.md`
11. In Flex window, the table **Flex Recommendations** has the columns SKU, VENDOR, DC, DRIVER, DEVIATION, Q ORIGINAL, FLEX Δ, REVISED, OUTCOME, OVERRIDE, REV AT RISK, IGNORE. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`
12. The ZONE column shows one of frozen, slushy or liquid. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`
13. When a row has no days-of-cover value, DAYS COVER shows "Unknown" instead of "0d". — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md` (days cover may be empty)
14. A row with 7 days of cover or less is shown in red (critical). 8 to 14 days is shown in amber (warning). The table header shows the number of critical and warning rows. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md` (risk tiers)
15. The planner can type a new quantity in the OVERRIDE box of a row. — `apps/ui/app/(app)/supply/FRD.md` (FR-SP-004), `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`
16. After a row is edited, the planner can add an optional reason for the change. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md` (reason is optional)
17. Ticking IGNORE on a row greys the row out. — `apps/ui/app/(app)/supply/FRD.md` (FR-SP-004), `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`
18. Override, Ignore and reason changes are kept after the page reloads once they have been saved. The planner saves them with **Save (N)**, where N is the number of changed rows. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md` (edits persist before approval)
19. **Approve (N)** approves all pending rows that are not ignored. N is the number of rows it will approve. Ignored rows are not approved. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md` (single approve action), `apps/ui/app/(app)/supply/FRD.md` (ignore dismisses an item)
20. After approval, approved rows can no longer be ignored, and the KPI cards and chart refresh. — `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`
21. The Revenue at Risk card shows an amount, and each row's REV AT RISK cell shows an amount (or "—" when there is none). The format and the values are not checked; the team confirmed there is no fixed amount format (2 Dec 2026). — `apps/ui/app/(app)/supply/FRD.md` (Rev at Risk), `docs/api-contracts/API-CONTRACT-SUPPLY-PROTECTION.md`

Not usable yet (in the docs but not true on screen): the DC filter, sort options, clicking a SKU to open details, and showing a count of rows with unknown cover.

### Login (`/login`)

1. A user who is not signed in and opens any app page is sent to the Sign in page. After signing in, the user returns to the page they first asked for. — `docs/implementation-plan/sprints/sprint-02-week-2.md` (FE-12, redirect to login)
2. When the user's session expires, the app first tries to renew it in the background. If renewal fails, the user is sent to the Sign in page. — `docs/implementation-plan/sprints/sprint-02-week-2.md` (FE-12)
3. A user can sign in manually and the app then loads with that user signed in. On the built page this means entering **Email** and **Password** and clicking **Sign in**; the landing page is **Home**, not Planner Home. — `docs/implementation-plan/sprints/sprint-01-week-1.md` (FE-3)
4. A failed sign-in shows an error message on the Sign in page. Submitting with an empty Email or Password shows "Email and password are required." — `docs/implementation-plan/sprints/sprint-02-week-2.md` (FE-12, login error states)
5. Where single sign-on is switched on for the environment, the page shows **Continue with SSO**, which takes the user to the company sign-in. — `docs/architecture/06-security-compliance.md` (section 6.5), `docs/implementation-plan/sprints/sprint-01-week-1.md`

Note: there is no page-level requirement doc for Login. Statement 4's exact message text comes from the built page, not the doc.
