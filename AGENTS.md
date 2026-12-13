# Securities Lending Desk Monitor: agent guide

A portfolio project for a Python and enterprise reporting role on a securities lending team.
The goal is to finish it in one day. The owner must be able to explain every line in an interview.

## What we are building

One governed data layer with two consumers, both in one Streamlit app (D-009: Power BI was dropped because the owner's tenant blocks sign-up):

```
Snowflake  SECLENDING.DESK
├── tables  DIM_SECURITY, DIM_BORROWER, DIM_DATE, FACT_LOAN, RECALL_LOG
├── views   V_DAILY_FEES, V_UTILISATION, V_BORROWER_RISK, V_TOP_EARNERS, V_MONTHLY_REVENUE
│
└──► Streamlit app
     ├── Desk Overview tab   management reporting (read-only)
     └── Desk Ops tab        desk operations (reads, plus write-back to RECALL_LOG)
```

Grain, columns and every business formula are defined in `docs/data-model.md`.
Link to that file; don't restate its formulas elsewhere.

## Repo map

| Path | What lives there |
|---|---|
| `TODO.md` | The execution checklist and the single record of progress |
| `history.md` | Session log for agent context: state found, what was verified, open issues, next step |
| `sql/` | Numbered SQL scripts, run in order in a Snowflake worksheet |
| `app/` | Streamlit app (runs locally and in Streamlit in Snowflake) |
| `powerbi/` | Reviewed DAX measures and report spec: the design reference for the Overview tab's metrics (not deployed, D-009) |
| `docs/` | Data model, decision log, interview prep, screenshots |
| `.agents/skills/` | Project skills (the canonical copies). `.claude/skills/` links here |
| `.claude/agents/` | Reviewer subagents (installed by `scripts/setup-harness.sh`) |
| `scripts/` | `setup-harness.sh`: one-time Claude Code setup. `run_sql.py`: run SQL files and checks against Snowflake |
| Deploy | `.venv/bin/python scripts/run_sql.py sql/02_deploy_app.sql` re-uploads `app/` and recreates the `DESK_MONITOR` Streamlit app (D-012) |

## How to work in this repo

1. Read `TODO.md` and the latest entry in `history.md` first. Work on the first unchecked item, unless the owner says otherwise.
2. Load the matching skill before you touch a component:
   - SQL or any Snowflake object: `snowflake-sql`
   - DAX in `powerbi/measures.dax` (reference only): `powerbi-dax`
   - Streamlit app: `streamlit-in-snowflake`
   - Finishing a TODO item: `checkpoint`
   - Owner says "quiz me" or a phase ends: `interview-drill`
3. Build one piece at a time, and keep each step small enough to verify in under 5 minutes.
4. Work as a pair. For every piece of code an agent writes, explain *why* in 2–3 lines, so the owner can defend it in an interview. Agents run SQL and the app's checks themselves (D-007); the owner reviews, opens the app in a browser and commits.
5. After each item, run the `checkpoint` skill: tick the item in `TODO.md`, log decisions and add interview talking points.
6. At the end of every work chunk, update `history.md`: append to today's entry, or start a new dated entry.

## Hard rules

- Never read, print or commit secrets: `.streamlit/secrets.toml`, `*.p8`, `.env`, passwords or tokens.
- All data is synthetic and the borrower names are fictional. Don't add real firm names or client data.
- Name Snowflake objects in UPPER_SNAKE_CASE. In app code, fully qualify them (`SECLENDING.DESK.X`).
- SQL scripts must be re-runnable (`CREATE OR REPLACE`). Every view needs a check in `sql/99_checks.sql`.
- Never build SQL by string formatting user input. Use bind parameters.
- Formulas come only from `docs/data-model.md`. To change one, change it there first and log the change in `docs/decisions.md`.
- Agents can run SQL and checks against Snowflake with `.venv/bin/python scripts/run_sql.py` (a file, `--checks C1-C8`, or `-q "..."`; D-007). Run checks after every view change and report PASS/FAIL. For what the app looks like in a browser, ask the owner for screenshots. Never assume a step worked.

## Environment

- macOS on Apple silicon. No Power BI (D-009).
- Python 3.10–3.12 recommended. Dependencies are in `requirements.txt`, and the virtual env is `.venv/`.
- Run the app from the repo root: `streamlit run app/streamlit_app.py`
