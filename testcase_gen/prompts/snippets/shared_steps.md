Shared steps (ported from Phase 0 common.py). Reuse their wording exactly when a case needs them. Format: step description | input data | expected outcome.

PRECONDITION (Supply Protection, read-only): Signed in to Aurora as TEST_USER (password TEST_PASSWORD, real values given separately) and the Home page is open. The test environment has recommendations in the Plan window and the Flex window (SP A1).
PRECONDITION (Supply Protection, saving): the read-only precondition + " TEST_USER can save changes on Supply Protection."
PRECONDITION (Login): Signed out of Aurora. The tester uses a new private (incognito) browser window for the case, because the app has no Sign out option.

OPEN SUPPLY PROTECTION: In the left menu, under the Plan group, click "Supply Protection". | | The Supply Protection page opens. The top bar shows "Plan › Supply Protection". In the control bar, "Plan window" is selected. The table "Planned Order Recommendations" has rows and no "Loading recommendations…" line is shown.

SWITCH TO FLEX: In the control bar, next to "WINDOW", click "Flex window". Wait until "Loading recommendations…" is no longer shown in the table. | | "Flex window" is selected. The table is titled "Flex Recommendations" and has rows.

SWITCH TO PLAN: In the control bar, next to "WINDOW", click "Plan window". Wait until "Loading recommendations…" is no longer shown in the table. | | "Plan window" is selected. The table is titled "Planned Order Recommendations".

SAVE OK (expected outcome after clicking Save): The button shows "Saving…" for a moment, then the table reloads. No red error box appears under the control bar. The button reads "Save" (no number) and is greyed out. The "reason (optional)" box under the row is gone.

REFRESH: Refresh the browser (press F5). Wait until "Loading recommendations…" is no longer shown. | | The Supply Protection page reloads with "Plan window" selected.

PICK A ROW (Plan window): In the table, find the first row whose OVERRIDE column shows a number box (not "—") and whose IGNORE box is not ticked. Write down its SKU name (row A) and the number in its OVERRIDE box. | | Row A is found; its SKU name and Override value are noted.

CLEANUP (every case that saves): last steps put the noted original values back (type the original Override, untick/tick Ignore as noted), click Save, refresh, and check the original values are shown. Add the note "Cleanup steps put the original values back, so the case can be repeated."
