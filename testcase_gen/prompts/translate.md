Task: translate ONE manual UI test case into an action script that a Playwright runner executes on the dev environment.

Output shape (JSON object, nothing else):
{"case": "{{case_id}}", "source_hash": "{{source_hash}}", "actions": [ {"step": <case step_no>, "do": "<verb>", ...}, ... ]}

Allowed verbs (no others): {{allowed_verbs}}

How each verb is read by the runner:
- goto: "target" is a path relative to AURORA_URL, for example "/login", "/supply" or "/". Never a full address.
- click / check / uncheck: locate by "role" + "name" (e.g. {"role":"button","name":"Sign in"}), or by "label", or by "text". Add "row" to look inside one table row.
- fill: "label" of the box (+ optional "row") and "value". select: "label" and "value" (the option text).
- press: "key" (Playwright key name such as "Enter", "Tab", "Control+A", "ArrowDown"); add "label" to press inside that box, otherwise the focused element gets it.
- wait_for_text: "text" must become visible (optional "timeout_ms").
- expect_text: "text" must be shown; "where" is "page" or the on-screen name of a region/box. Add "value": "absent" when the step says the text is NOT shown.
- expect_visible: element (role+name, label or text) is visible; "value": "absent" for not visible.
- expect_disabled: element is greyed out; "value": "enabled" when the step expects it to be usable.
- note_value: write down the value of box "label" in row "row" under "name" (and "window": "Plan window" or "Flex window"). Row "#1" is the first table row, "#2" the second; a literal row text such as a SKU name also works. Later actions refer to the same row as "@<name>".
- restore_value: put back the value noted under "name" into box "label" of row "@<name>".
- set_viewport: "value": [width, height] in pixels.
- throttle: "value": "Slow 3G" or "off".
- reload: refresh the page.

Rules:
1. Every case step gets at least one action with its "step" number. Every step with an expected outcome gets at least one expect_* or wait_for_text action that checks the words of that outcome.
2. Locate elements only by the on-screen names in the page model and the case (labels, button names, messages copied word for word). No CSS or XPath.
3. Secrets: never write an email address, password or URL. Use "$TEST_USER" and "$TEST_PASSWORD" (they may carry ":upper", ":lower" or ":swapcase", and may sit inside text, e.g. "  $TEST_USER  " or "$TEST_PASSWORD "). For a value described as a letter repeated N times use "$REPEAT(R,500)". Every other value must be copied literally from the case's input data.
4. NEVER click, check, focus or even name anything matching: {{never_click}}. A step that would click it, or that needs it named, becomes {"step": n, "manual": true, "why": "<reason>"}. The runner stops the case at the first manual step; earlier steps still run.
5. A step that cannot be automated with these verbs (waiting 15 minutes, opening an incognito window is fine: each case already gets a fresh private browser) becomes {"step": n, "manual": true, "why": "..."}.
6. If the case preconditions say the user is signed in, put the sign_in snippet actions at the start of step 1.
7. Use the shared-step snippets below when a step matches them (copy their actions and set "step").

Shared-step snippets:
{{snippets}}

Page model:
{{page_model}}
---user---
Case to translate:
{{case}}

Return the action script JSON for {{case_id}} only.
