# Page: Login (Sign in)

Last checked against code: 30 Nov 2026 (dev branch). Wrong-password and too-long email/password messages checked on the test environment: 2 Dec 2026.

## Purpose

Lets a user with an account sign in to Aurora with an email and password.

## How to reach it

1. Open the application in a browser.
2. If you are not signed in, a short "Loading Aurora..." spinner shows, then the Sign in page opens automatically.
3. If you open any other page while signed out, you are sent to the Sign in page. After signing in you are taken back to the page you asked for (the page itself; extra filters or options in the address are not kept). If there is no such page, you are taken to Home.
4. If your session ends while you are using a page, you are sent to the Sign in page and brought back to that page after signing in.

## What the user sees

- **Browser tab title:** "Aurora — Decision Intelligence Platform" (the same title as every other page).
- **Left panel** (wide screens only): Aurora logo, the label "Decision Intelligence", the heading "Plan smarter. Move faster.", the tagline "AI-native demand & supply intelligence for fashion retail — from forecast to execution.", three tags ("17 AI Agents", "7 ML Models", "Live S&OP"), and a footer "© 2026 Aurora · Aztra AI".
- **Narrow / mobile screens:** the left panel is hidden and a small Aurora logo appears above the form instead.
- **Heading:** "Sign in"
- **Sub-text:** "Enter your email and password to continue."
- **Footer note:** "Access is provisioned by your workspace admin."
- While the page first loads, grey placeholder bars may show for a moment in place of the form.

## Fields

| Label | Type | Required | Limits / rules | Default | Placeholder |
|---|---|---|---|---|---|
| Email | Email text box | Yes | Up to 254 characters (counted after spaces at the start and end are removed). Spaces at the start and end are ignored. Upper and lower case are treated the same. The page does **not** check the email format before sending, and the browser's own format check is turned off, so no browser pop-up appears. The box itself does not stop longer text: a 255-character email can be typed and is sent, then refused by the service (checked 2 Dec 2026). | Empty, cursor starts here | you@example.com |
| Password | Password box (characters are hidden) | Yes | Up to 128 characters. Case-sensitive. Spaces count as characters and are not removed. The box does not stop longer text: a 129-character password can be typed and is sent, then refused by the service (checked 2 Dec 2026). | Empty | •••••••• |

## Buttons

| Button | What it does |
|---|---|
| **Sign in** | Checks that both fields are filled, then tries to sign in. While it is working, the button shows a spinner with "Signing in…", and the button, both fields and the SSO button (if shown) are greyed out and cannot be used. On success, opens Home (or the page you were sent from). |
| **Continue with SSO** | Only shown when single sign-on is turned on for the environment, below an "or" divider. Sends you to your company's sign-in page. (See A2.) |

Pressing **Enter** in either field works the same as clicking **Sign in**.

## Error messages the user sees

Errors appear in a red box above the Email field. The box is cleared each time you click Sign in again. It stays on screen while you type.

| Situation | Message shown |
|---|---|
| Email or password (or both) left empty | Email and password are required. |
| Wrong email, wrong password, unknown account, badly formatted email, or an email made only of spaces | **Expected: Invalid email or password.** Today the page shows "Login failed" (known defect, see A1). |
| Email longer than 254 characters | **Expected: email too long** (the service's own text, status 400). Today the page shows "Login failed" (known defect, see A1). Checked on the test environment on 2 Dec 2026 (`screenshots/login-03-long-email.png`). |
| Password longer than 128 characters | **Expected: password too long** (the service's own text, status 400). Today the page shows "Login failed" (known defect, see A1). Checked on the test environment on 2 Dec 2026 (`screenshots/login-04-long-password.png`). |
| Account or workspace switched off by the admin | Login failed |
| Too many failed attempts in a row for the same email (blocked for a while) | **Expected: Too many failed login attempts — try again later.** Today the page shows "Login failed" (known defect, see A1). |
| Account locked | **Expected: Account temporarily locked — try again later.** Today the page shows "Login failed" (known defect, see A1). |
| Too many sign-in attempts from the same computer in one minute | Login failed |
| The same email and password match more than one account | Login failed |
| Signed in, but the user's profile could not then be loaded | Failed to fetch user profile |
| Sign-in service not reachable (e.g. network down) | A short technical message from the browser, for example "Failed to fetch" (exact wording depends on the browser) |

The sign-in service sends a more specific message for most of these cases, but today the page does not show it and always shows "Login failed" instead (known defect, see A1). The team has confirmed the page will be fixed to show the service's message. For a wrong password, an unknown account, an email or password that is too long, too many failed attempts and a locked account, test cases expect the service's message (shown in bold above), so those cases will fail until the fix is released. For the other refusals, the exact message is still to be confirmed; until then, expect "Login failed".

## Business rules

1. Both Email and Password must be filled in before anything is sent. A field that contains only spaces counts as filled.
2. The message for a wrong password and for an unknown email is the same ("Invalid email or password"), so the user cannot tell which one was wrong.
3. Email is not case-sensitive, and spaces at the start and end are ignored. Password is case-sensitive.
4. After **5** failed attempts in a row for the same email, sign-in is blocked for that email for about **15 minutes**, even if the right password is then entered. The 5 failed attempts themselves are expected to show "Invalid email or password"; the next attempt (even with the right password) is expected to show "Too many failed login attempts — try again later". If the account itself is locked, the expected message is "Account temporarily locked — try again later". (Today all of these show "Login failed", see A1.) Attempts for an email that has no account are counted the same way. These are the default numbers; they can be changed per environment (see A3).
5. A successful sign-in resets the failed-attempt count for that email.
6. More than 20 sign-in attempts in one minute from the same computer are refused for the rest of that minute (default number; can be changed per environment).
7. Accounts that have been switched off, or that belong to a workspace that has been switched off, cannot sign in, even with the right password.
8. A user who is already signed in and comes back to the Sign in page from inside the app (for example with the browser Back button, without reloading) is sent straight on to Home (or the page in the address). If the Sign in page is opened fresh (typed address, new tab or browser refresh), the form is shown even when a session exists; signing in again works normally.
9. There is no "Remember me", no "Forgot password", and no "Sign up" option.

## Who can use this page

Anyone. Only users with an account created by the workspace admin can sign in.

## Assumptions

- **A1.** The page shows "Login failed" for every refusal from the sign-in service, although the service sends specific texts ("Invalid email or password", "email too long", "password too long", "Too many failed login attempts — try again later", "Account temporarily locked — try again later", "Multiple accounts found for this email — use a unique email per tenant", "Rate limit exceeded — retry after 60 seconds"). **Known defect.** Checked on the test environment on 2 Dec 2026: a wrong password returns status 401 with "Invalid email or password" in the reply's "message" field, but the page looks for a "detail" field, finds none and shows "Login failed" (see `screenshots/login-02-api-response.json`). **Fix confirmed (2 Dec 2026):** the team confirmed the page will be fixed to read the "message" field. Expect the service's own texts: "Invalid email or password" for a wrong password or an unknown account, "Too many failed login attempts — try again later" after too many failed attempts, and "Account temporarily locked — try again later" for a locked account. **Too-long input (checked 2 Dec 2026):** a 255-character email returns status 400 with "email too long", and a 129-character password returns status 400 with "password too long"; the page shows "Login failed" for both (`screenshots/login-03-long-email.png`, `screenshots/login-04-long-password.png`). Test cases expect "email too long" and "password too long". For the other refusals, expect "Login failed" until the team confirms the intended texts.
- **A2.** The "Continue with SSO" button may not be shown in the test environment. If it is not shown, skip SSO tests. If an SSO sign-in fails, the user comes back to the Sign in page with no message.
- **A3.** The lockout numbers (5 attempts, about 15 minutes) and the 20-per-minute limit are defaults and can be changed per environment. Ask before relying on them in the test environment. Depending on the environment's set-up, the 15 minutes may be counted from the first failed attempt in the series rather than the last.
