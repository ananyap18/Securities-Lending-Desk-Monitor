---
name: checkpoint
description: Close out a finished TODO item in this project. Verify it, tick TODO.md, log decisions, add interview talking points and propose a commit. Use whenever a TODO item or a whole phase is completed.
---

# Checkpoint

Run this after every completed TODO item, not only at the end of a phase.

1. **Verify.** Is the item's (or phase's) "Done when" actually true? If the evidence lives in Snowflake or Power BI, ask the owner for it: row counts, check output, a screenshot or an error-free run. Never tick an item on assumption.
2. **Tick** the box in `TODO.md`. If the item uncovered new work, add it as an unchecked item in the same phase. If it threatens the one-day target, say so and suggest moving it to the Parking lot.
3. **Decisions.** If a choice was made (a name, formula, tool, workaround or runtime), add a row to `docs/decisions.md` with the next D-number.
4. **Talking points.** Under the matching phase in `docs/interview-prep.md`, add 1–3 bullets: what was built, one trade-off, and one thing you'd improve with more time.
5. **Commit.** Propose the exact command, for example:
   `git add -A && git commit -m "phase2: add V_DAILY_FEES with checks C1-C3"`
   Don't commit without the owner's go-ahead.
6. **Next.** Name the next unchecked TODO item in one line.
7. At the end of a phase, offer to run `interview-drill` for that phase.
