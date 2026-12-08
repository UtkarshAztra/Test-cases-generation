# Questions for the team

Answer a question by writing an answer file and running `testcase-gen decide --id <Qn> --file <answer.md>`.

## Open (22)

- **Q1** [AUR-205] (story_oq: AUR-205 OQ1 / SP A13) Which test accounts can approve in the test environment, and which role does the approval step need? The test-data page names role accounts but says they are not provided yet.
  - Cases: AUR-205-TC11, AUR-205-TC12, AUR-205-TC13, AUR-205-TC14, AUR-205-TC15, AUR-205-TC16, AUR-205-TC18, AUR-205-TC20, AUR-205-TC22, AUR-205-TC23, AUR-205-TC24, AUR-205-TC25, AUR-205-TC28; meanwhile: blocked
- **Q2** [AUR-205] (story_oq: AUR-205 OQ2 / SP A11) How long should a tester wait before checking the summary cards and the distribution panel after Approve? The page only says they may lag for up to about 5 minutes.
  - Cases: AUR-205-TC13, AUR-205-TC18; meanwhile: needs-confirmation
- **Q3** [AUR-205] (story_oq: AUR-205 OQ4) Is it intended that Approve does not save pending edits and discards them on reload without a warning?
  - Cases: AUR-205-TC14, AUR-205-TC16; meanwhile: needs-confirmation
- **Q4** [AUR-205] (story_oq: AUR-205 OQ7 / SP A2) Should test cases check the exact approval error text, or only that a red error appears and nothing is approved?
  - Cases: AUR-205-TC23; meanwhile: needs-confirmation
- **Q5** [AUR-205] (mapper: page model warning (Flex OUTCOME)) In Flex window, are rows with a missing or other OUTCOME value (not blocked or escalated) counted by Approve (N)?
- **Q6** [AUR-205] (mapper: page model warning (200 rows)) How does Approve (N) behave when more than 200 eligible rows exist, since the table shows only 200 rows and N counts rows in the table? Does N count all eligible rows or only the 200 shown, and are all of them approved?
- **Q7** [AUR-205] (mapper: page model warning (test data) / SP A1) What test data is guaranteed in the test environment for approval tests: pending rows, ignored rows, and in Flex window blocked and escalated rows, plus a Plan window row with order quantity 0?
  - Cases: AUR-205-TC08, AUR-205-TC09, AUR-205-TC10, AUR-205-TC11, AUR-205-TC12, AUR-205-TC13, AUR-205-TC14, AUR-205-TC15, AUR-205-TC16, AUR-205-TC17, AUR-205-TC18, AUR-205-TC19, AUR-205-TC20, AUR-205-TC21, AUR-205-TC22, AUR-205-TC23, AUR-205-TC24, AUR-205-TC25, AUR-205-TC26, AUR-205-TC27, AUR-205-TC28; meanwhile: blocked
- **Q8** [AUR-205] (reviewer: Quality: Every expected outcome is clearly pass or fail and names the exact message or state.) Quality: Every expected outcome is clearly pass or fail and names the exact message or state.: AUR-205-TC13: Step 4 expects "The rows that were not faded before the click are no longer listed." Step 2 only writes down card and panel values, not the SKU names of the counted rows, so this check cannot be compared.
  - Cases: AUR-205-TC13, AUR-205-TC17, AUR-205-TC18, AUR-205-TC19, AUR-205-TC25, AUR-205-TC26; meanwhile: open-flag
- **Q9** [AUR-205] (reviewer: Quality: Cases are independent and repeatable.) Quality: Cases are independent and repeatable.: AUR-205-TC16: Notes say "Not repeatable on the same data (D-011)" and also "Cleanup steps put the original values back, so the case can be repeated."
  - Cases: AUR-205-TC16, AUR-205-TC21; meanwhile: open-flag
- **Q10** [AUR-205] (reviewer: Quality: One goal per test case.) Quality: One goal per test case.: AUR-205-TC18: Steps 3, 8 and 9 also check the summary cards and the "Flex Outcome Distribution" panel after a 5-minute wait. The goal is that only counted rows are approved and blocked or escalated rows stay.
  - Cases: AUR-205-TC18, AUR-205-TC19; meanwhile: open-flag
- **Q11** [AUR-201] (story_oq: AUR-201 OQ3) How can a tester make a session end on purpose in the test environment to test AC2 (sessions normally last about a working day and renew in the background)?
  - Cases: AUR-201-TC47; meanwhile: needs-confirmation
- **Q12** [AUR-201] (story_oq: AUR-201 OQ4) Older docs say the user lands on Planner Home after sign-in. The built page opens Home. Please confirm Home is the intended landing page (AC3).
  - Cases: AUR-201-TC32, AUR-201-TC46; meanwhile: needs-confirmation
- **Q13** [AUR-201] (reviewer: Rule issue: needs-confirmation) Rule issue: needs-confirmation: AUR-201-TC47: missing note
  - Cases: AUR-201-TC47; meanwhile: open-flag
- **Q14** [AUR-201] (reviewer: Rule issue: known-defect) Rule issue: known-defect: AUR-201-TC55: label and note do not match
  - Cases: AUR-201-TC55; meanwhile: open-flag
- **Q15** [AUR-201] (reviewer: Rule issue: blocked) Rule issue: blocked: AUR-201-TC55: missing 'can run only when' precondition
  - Cases: AUR-201-TC55; meanwhile: open-flag
- **Q16** [AUR-201] (reviewer: Quality: Use only the sources given in this conversation. Do not invent fields, buttons, messages or behaviour.) Quality: Use only the sources given in this conversation. Do not invent fields, buttons, messages or behaviour.: AUR-201-TC31: Step 3: Verify the sub-text reads "Enter your email and password to continue.". Step 7: Verify the footer note reads "Access is provisioned by your workspace admin."
  - Cases: AUR-201-TC31, AUR-201-TC51, AUR-201-TC52, AUR-201-TC54; meanwhile: open-flag
- **Q17** [AUR-202] (story_oq: AUR-202 OQ2) The chosen window is not remembered; a browser refresh always goes back to Plan window. Is that intended?
  - Cases: AUR-202-TC49; meanwhile: needs-confirmation
- **Q18** [AUR-202] (story_oq: AUR-202 OQ3) The "DC: All DCs" button looks like a drop-down but does nothing when clicked. Should test cases check that it does nothing (DC filter not built yet), or leave it out?
  - Cases: AUR-202-TC50; meanwhile: needs-confirmation
- **Q19** [AUR-202] (reviewer: Rule issue: needs-confirmation) Rule issue: needs-confirmation: AUR-202-TC49: missing note
  - Cases: AUR-202-TC49; meanwhile: open-flag
- **Q20** [AUR-202] (reviewer: Quality: One goal per test case) Quality: One goal per test case: AUR-202-TC38: Step 3 checks Window switch default (AC3), Step 4 checks table state (AC4) - multiple goals mixed with AC1
  - Cases: AUR-202-TC38, AUR-202-TC42, AUR-202-TC45; meanwhile: open-flag
- **Q21** [AUR-202] (reviewer: Quality: Preconditions are stated) Quality: Preconditions are stated: AUR-202-TC47: Step 1 says 'In a private browser window' but precondition says 'Home page is open'
  - Cases: AUR-202-TC47; meanwhile: open-flag
- **Q22** [AUR-202] (reviewer: Quality: Every case lists the acceptance criteria it covers) Quality: Every case lists the acceptance criteria it covers: AUR-202-TC50: covers: [] but has no AC coverage despite testing UI behaviour
  - Cases: AUR-202-TC50; meanwhile: open-flag
