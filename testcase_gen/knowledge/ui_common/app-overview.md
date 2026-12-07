# App Overview — Aurora

Scope of this context pack: **Login page** and **Supply Protection page** only.

## What the app is for

Aurora is a supply-chain planning application for retail (fashion) businesses. Planners use it to forecast demand, protect stock levels, plan orders to vendors, and approve recommended orders. The login screen describes it as "AI-native demand & supply intelligence for fashion retail — from forecast to execution."

## How a user logs in

1. Open the application in a browser.
2. If you are not signed in, you are taken to the **Sign in** page automatically (this also happens if you try to open any other page directly).
3. Enter your **Email** and **Password**.
4. Click **Sign in**.
5. On success you land on the **Home** page. If you were sent to the sign-in page from another page, you are taken back to that page instead.
6. Accounts are created by the workspace admin. There is no self sign-up and no "Forgot password" link on the page.

While the app checks whether you are already signed in, a short loading screen shows a spinner and the text "Loading Aurora...".

## Main screen layout (after login)

- **Left menu** (dark side bar) with the Aurora logo at the top, a **Search** button (keyboard shortcut Ctrl+K on Windows, ⌘K on Mac), and the menu groups below.
- The left menu can be collapsed to icons only and expanded again.
- **Top bar** shows the menu group name (for example "Plan") and the current page title (for example "Supply Protection"), a notifications bell, and a user avatar with initials.

## Main menu as the user sees it

| Group | Menu items |
|---|---|
| Plan | Home, Planner Home, Merchandising, Demand Workspace, Cold Start, **Supply Protection**, Supply Planning, S&OP Command |
| Design | Inventory Twin |
| Execute | Orders, Warehouse, Inbound, Routing, Returns |
| Source | Vendors, Collaboration, Network |
| Monitor | Control Tower, Analytics, Disruptions, Finance, Sustainability, Trade Promo |

Only **Supply Protection** (under **Plan**) is in scope. The other menu items are listed only so the tester can recognise the menu.

The menu item for the page you are on is highlighted.

## User roles and what they can do on Supply Protection

| Role (plain name) | Can open and view Supply Protection | Can edit (Override, Ignore, Reason, Save) | Can Approve |
|---|---|---|---|
| Viewer | Yes | No | No |
| Planner | Yes | No | No |
| Cluster Planner | Yes | Yes | Yes (see A5) |
| Manager | Yes | Yes | Yes |
| DMM | Yes | Yes | Yes |
| Head of Planning | Yes | Yes | Yes |
| Director of Planning | Yes | Yes | Yes |
| Admin / Tenant Admin / Platform Admin | Yes | Yes | Yes |
| User with no role | No: the page shows an error message and no data | No | No |

Any user with a valid account can use the Login page.

## Assumptions

- **A1.** Role names above are plain-language names. The app does not show the user's role anywhere on screen, so the tester has to be told which role each test account has.
- **A2.** The left menu shows every item to every signed-in user, whatever their role. A user without permission still sees "Supply Protection" in the menu but gets an error message on the page.
- **A3.** For read-only roles (Viewer, Planner), the Save and Approve buttons are **not hidden**. The user can still click them, and the action fails with a red "missing permission" error message.
- **A4.** There is no visible "Sign out" option in the top bar. Signing out may not be possible from the screen.
- **A5.** Approval may have extra rules beyond the role, set up per business. A Cluster Planner may be able to approve some orders but not others.
- **A6.** The user's sign-in stays active for some time (roughly a working day) and renews itself in the background. After it fully expires, the user is sent back to the Sign in page.
