# Screenshots to take by hand

Captured automatically with Playwright on 30 Nov 2026 (dev environment, 1440 × 900 browser window). Test login details came from the local `.env` file and are not stored anywhere in this folder. No real person's name or email is visible in any image (the top bar only shows initials).

| File name | What to capture | Status |
|---|---|---|
| login-01-page.png | The Sign in page, both fields empty, on a wide screen (left brand panel visible) | ✅ Done |
| login-02-wrong-password.png | The Sign in page after a wrong password, showing the red error box (today the text is "Login failed"; see A1 on the Login page) | ✅ Done (1 Dec 2026). One wrong password only, followed by one correct sign-in to clear the failed-try counter. The box shows **"Login failed"**, although the server replied "Invalid email or password". The Email box is blurred and the password stays masked. Replaces the planned `login-02-error.png`, which was not captured on 30 Nov. |
| home-01-after-login.png | The Home page right after signing in | ✅ Done |
| menu-01-supply-protection.png | The left menu expanded, showing the **Plan** group with **Supply Protection** visible | ✅ Done (taken on the Home page) |
| supply-protection-01-page.png | Supply Protection page with the Plan window | ✅ Done (full page, live data) |
| supply-protection-02-error.png | Supply Protection after typing **-5** in an Override box and clicking **Save**, showing the red "Failed to save 1 of 1 change: …" box | ✅ Done. One row only. Save was clicked once with that single invalid edit. The page was then reloaded without saving, and the row was checked: it still had its original value. |

Optional extras:

| File name | What to capture | Status |
|---|---|---|
| login-03-required.png | Click Sign in with both fields empty ("Email and password are required.") | ✅ Done |
| supply-protection-03-flex-window.png | The page with the Flex window selected | ✅ Done (full page) |
| login-03-long-email.png | The Sign in page after a 255-character email ("a" × 243 + "@example.com") and a wrong password | ✅ Done (2 Dec 2026). The box shows **"Login failed"**; the server replied status 400 with "email too long". Email box blurred, password masked. |
| login-04-long-password.png | The Sign in page after the test account's email and a 129-character password | ✅ Done (2 Dec 2026). The box shows **"Login failed"**; the server replied status 400 with "password too long". Email box blurred, password masked. Only these 2 wrong tries were made, followed by one correct sign-in to clear the failed-try counter. |

Before sharing new screenshots, cover or blur any real email address shown on screen.
