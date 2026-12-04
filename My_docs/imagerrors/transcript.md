# Stand-up Excerpt: Supply Protection Test Data & RAG

| | |
|---|---|
| **Captured** | 2026-12-02, from system audio while the video played (WASAPI loopback) |
| **Length** | 2 min 32 s of speech |
| **Transcription** | Local Whisper `turbo` (faster-whisper, CPU int8, VAD on), English, language confidence 1.00 |
| **Speakers** | **Lead** (runs the stand-up) · **Developer** (you). Labels are inferred from context; Whisper does not separate speakers |

> Names of colleagues are replaced with role placeholders (organisation policy: no PII).
> `[Reviewer]` = the test-case agent requirements owner from Meeting 2. `[Teammate A–D]` = other colleagues.
> "Aurora" is the product name and is kept as is.

---

## Summary

The Developer gave a status update on the TestCase-Gen agent work:

- They haven't synced with [Reviewer] today. There was nothing new to report because they're still preparing the inputs.
- **Problem raised:** in **Supply Protection**, approving changes data in the backend. Between test runs the data would need to be **reset** so that every test starts from the same state.

The Lead's guidance:

- Take the data/approval question to **[Teammate B]**, not [Teammate A]. The team itself doesn't know much about the data side.
- **Test the functionality, not the numbers.** The approve flow is testable. The numbers aren't, because an approval that reverted to its original state would itself be a defect.
- Right now, **Aurora's goal is for clients to understand how it works and what it can do.** Number accuracy isn't a focus.

The Developer also said [Teammate D] told them **[Reviewer] wants RAG implemented in the agent**, but it isn't clear yet where it should go. The recording ends at this point.

## Decisions

- Supply Protection test cases cover the **functional behaviour** (for example, the approve flow works). They do **not** check numeric values or depend on resetting backend data.

## Action items (Developer)

- [ ] Talk to **[Teammate B]** about approval and data behaviour in Supply Protection, if it still matters once tests are functional-only.
- [ ] Keep Supply Protection test cases **functional**. Leave out number and data-state assertions.
- [ ] Clarify with **[Reviewer]** / **[Teammate D]** **where RAG fits in the agent**. One likely fit is retrieval over the knowledge sources from Meeting 2: UI docs, previous test cases and the playbook.
- [ ] Sync with **[Reviewer]** once the inputs are ready.

## Open questions

- Where exactly should RAG be used in the agent, and over which sources?
- Should test cases that depend on approval state carry a precondition such as "fresh data", or be marked as not repeatable?

---

## Transcript

*Speaker labels are inferred. Short "Okay"s are given to the listener.*

**[00:00] Lead:** So yeah, like if you need to, you can connect with him separately.
**[00:04] Developer:** Okay.
**[00:06] Lead:** Okay. [Developer], what about you?

**[00:11] Developer:** Yeah, so today I haven't connected with [Reviewer] because there was no update to tell him, because I'm preparing all the input and all. So I need to talk to [Teammate A] also regarding supply protection. Like, after the approval and all, it kind of changes the data in the backend.
**[00:33] Lead:** Okay.
**[00:34] Developer:** So for testing, I need to, like, reset the data also. I mean, like, after one test, if another test is going on, it should be on the same data.
**[00:46] Lead:** Okay.
**[00:46] Developer:** So I need to talk to him regarding that.
**[00:49] Lead:** Okay.

**[00:50] Lead:** I think you need to talk to [Teammate B] regarding that, [Developer]. This is regarding, like, you know, approving on supply protection and all that, right?
**[00:58] Developer:** Yeah. Actually, yeah. So I connected with [Teammate C], so he suggested me to talk to [Teammate A]. I'll talk to [Teammate B].

**[01:05] Lead:** [Teammate B] is better. I mean, we'll not know much about, like, the data side of things. And to be honest, I don't think we can do anything about that, [Developer]. Like basically, more than numbers, I think you should focus more on, like, testing the functionality. Because then, like, the approve functionality is something you can test on. But the numbers are not something you can test on, because every approval — like, if the approval reverts back to the original state, then that doesn't make sense from a functionality standpoint. No, then technically it's like a defect. So I'm not sure how you can revert back those changes. So just test functionality-wise. Numbers might not be correct, because we're not focusing on them anyway. Right now, the way Aurora is, we are trying to make sure that clients understand how it works, what functionality we have and all that.
**[02:02] Developer:** Okay, okay.
**[02:05] Lead:** So yeah, don't focus on the numbers. That's what I would say.
**[02:10] Developer:** Okay, fine.

**[02:13] Lead:** Okay, yeah, you were saying — sorry — something else as well?
**[02:16] Developer:** Yeah, so that's — I mean, that's all. Yeah. And also [Teammate D] told me about this RAG thing. [Reviewer] wants me to implement it in the agent. I don't know where.

*— recording ends —*

---

### Transcription notes
- Name mis-hearings ("Utkash"/"Utkar", "Purswatham") were resolved before the names were replaced with placeholders.
- "rag" → **RAG** (retrieval-augmented generation).
- The audio ends mid-topic at 02:31. If the video kept going after that, it was not captured.
