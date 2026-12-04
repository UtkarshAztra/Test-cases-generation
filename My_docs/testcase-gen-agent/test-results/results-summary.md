# Aurora UI test run on dev: summary

- **Date:** 3 Dec 2026
- **How:** Playwright, Chromium, window 1440 × 900 (other widths where a case asks for them)
- **Cases:** the 83 cases in `test-cases/AUR-201` to `AUR-205-testcases.json`
- **Details:** `results.xlsx`, one row per case. Failure screenshots are in `screenshots/`, with the email box blurred.

## Results per story

| Story | Passed | Failed | Failed (known defect) | Failed (needs confirmation) | Blocked | Skipped | Total |
|---|---|---|---|---|---|---|---|
| AUR-201 Sign in | 17 | 1 | 10 | 0 | 0 | 1 | 29 |
| AUR-202 Open page and switch window | 11 | 0 | 0 | 0 | 0 | 0 | 11 |
| AUR-203 Risk overview | 13 | 0 | 0 | 0 | 2 | 0 | 15 |
| AUR-204 Edit, ignore and save | 18 | 1 | 0 | 1 | 1 | 0 | 21 |
| AUR-205 Approve | 2 | 0 | 0 | 0 | 0 | 5 | 7 |
| **Total** | **61** | **2** | **10** | **1** | **3** | **6** | **83** |

## Unexpected failures

1. **AUR-201-TC10: an email made only of spaces is not sent.** The case expects the sign-in to be sent and refused (today's known defect shows "Login failed"). Instead, the page treats three spaces as an empty email and shows "Email and password are required." This is a different behaviour from the known defect, so it is recorded as a plain Fail. The team should decide which behaviour is intended.
2. **AUR-204-TC15: a 501-character Reason is accepted and saved.** The box takes all 501 characters, and Save works with no error. The team decision says the Reason limit is 500 characters. The case notes already said "likely to fail today".

## Expected failures

- **Known defect (10 cases):** AUR-201-TC11 to TC20. Every refused sign-in shows "Login failed" instead of the server's message ("Invalid email or password", "email too long", "password too long").
- **Needs confirmation (1 case):** AUR-204-TC17. When one row of a Save fails, "Failed to save 1 of 2 changes: …" shows only for a moment. The page then reloads, the red box disappears and the failed row loses its edit. The valid row was saved. This is not a confirmed defect until the team answers (decision 4).

## Not run

- **Blocked (3 cases):** AUR-203-TC09, AUR-203-TC12 and AUR-204-TC02. They are labelled blocked because dev does not have the data they need.
- **Skipped, not-repeatable (5 cases):** AUR-205-TC03 to TC07. These are Approve cases. Approve was never clicked.
- **Skipped (1 case):** AUR-201-TC29. It needs 5 wrong sign-ins in a row, and the run rules allow at most 4. It is the only run-last case, so nothing ran at the end.
- **AUR-205-TC02 step 5 was not run**, because it clicks the Approve button. Steps 1 to 4 passed: dev's Flex window has only "blocked" rows, so the button reads "Approve" and is greyed out.

## Safety and data

- **Approve:** never clicked. The script also blocked any Approve click or Approve request as a safety net, and none was attempted.
- **Wrong sign-ins:** at most 2 in a row, each time followed by one correct sign-in to clear the counter.
- **Restored values:** after every Save case, the original Override and Ignore values were put back, saved and checked after a reload. All Plan and Flex window rows were recorded before the AUR-204 cases and checked again after them, and **no differences were found**.
- **Ignore ticks:** these were only made where a case says so. Unsaved ticks were cleared, or thrown away with a page refresh.
- **What can't be undone from the page:** the Reasons saved by AUR-204-TC05, TC14 (500 × "R"), TC15 (501 × "R"), TC16 and TC21 stay stored with those saves. The page has no way to delete a Reason.

## Notes on how some checks were done

- **"Loading Aurora..." spinner:** caught on the Sign in page when it opens.
- **Focus outline on the Email and Password boxes:** the focus is shown as a purple border, not an outline. This was counted as visible (AUR-201-TC26).
- **"Distribution" hover text:** this is the browser's own tooltip. It was checked through the button's title, "Internal transfers — coming soon".
- **Badge colours:** "slushy" uses the app's own purple (#5553d4) and "liquid" uses the app's teal (#1d9e75).
- **Slow 3G:** set through the browser's network throttling, with the same settings as the DevTools "Slow 3G" preset.
- **AUR-201-TC25:** "Clear site data" was done by clearing cookies and browser storage. The Sign in page opened about 1 second after clicking Flex window.
- **Script fixes:** the first full run had 6 failures caused by the test script itself (focus timing, a line break in the brand heading, colour naming, the search result click and a URL wait). The script was fixed and those 6 cases were run again; all 6 passed. No code or test case file was changed.
