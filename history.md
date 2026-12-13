# History

Running log of agent work sessions, for future context. Newest entry at the bottom.
`TODO.md` stays the record of *what* is done; this file records *what happened*:
state found, what was verified, open issues and the next step.
Decisions with reasons go in `docs/decisions.md`, not here.

---

## 2026-12-13: Session 1

**State found:** scaffold committed (`e4daccb phase0: project scaffold`), working tree clean.

**Verified and ticked in TODO.md (Phase 0):**
- Harness installed: `.claude/agents/` has app-, dax-, sql-reviewer; `.claude/skills/` links to the 5 skills in `.agents/skills/`.
- Git repo initialised and scaffold committed.
- Python env: `.venv` exists; `import streamlit, snowflake.snowpark` works.

**Open issues:**
- `.venv` uses system Python 3.9.6 (below the recommended 3.10–3.12; Snowflake warns that 3.9 is EOL). It works for now. If deploy or packages break: `brew install python@3.12` and rebuild `.venv`.

**Waiting on owner:**
- Snowflake login or trial: note the account identifier and warehouse name.
- Power BI sign-in at app.powerbi.com (work or college email).
- Phase 1: run `sql/00_setup.sql` (change `COMPUTE_WH` on line 8 if needed). Expect 200 / 12 / 365 / 20,000 rows and about 2,500 open loans.

**Next step:** check the owner's Phase 1 counts, then Phase 2 `V_DAILY_FEES` (load the `snowflake-sql` skill first).

**Other:** owner asked for this file; update it at the end of every work chunk.
