# TODO: Securities Lending Desk Monitor

Target: finish today (about 7 hours). Work top to bottom.
Tick a box only when its phase's **Done when** is true.

Who does it: **[you]** = you, in a UI or account · **[agent]** = the agent · **[pair]** = together

---

## Phase 0: Setup (30 min)

- [x] Project folder, agent harness, skills and this TODO **[agent]**
- [x] Install the Claude Code harness: `cd ~/Projects/seclending-desk-monitor && bash scripts/setup-harness.sh` **[you]**
- [x] Git: `git init && git add . && git commit -m "phase0: project scaffold"` **[you]**
- [x] Python env **[you]** (works on system Python 3.9.6; imports OK. Upgrade to 3.11+ before deploy if anything breaks)
      `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
      (if the Snowflake package fails to install, use Python 3.11 or 3.12)
- [x] Snowflake: log in, or start a free trial. Note your account identifier and warehouse name **[you]**
- [x] Choose the Power BI route: **Power BI in the browser** (D-003) **[you]**
- [x] ~~Sign in at app.powerbi.com~~ dropped: the work/college tenant blocks Fabric sign-up; reporting moves to Streamlit (D-009)

**Done when:** `python -c "import streamlit, snowflake.snowpark"` runs without errors, you can open a Snowflake worksheet, and you can open Power BI using your chosen route.

---

## Phase 1: Data (15 min) → `sql/00_setup.sql`

- [x] Run `sql/00_setup.sql` in a Snowflake worksheet (Run All) **[you]**
- [x] Final query shows 200 / 12 / 365 / 20,000 rows and about 2,500 open loans **[you]**
- [ ] Save a screenshot of the counts to `docs/screenshots/01-data-counts.png` **[you]**

**Done when:** all five tables exist in `SECLENDING.DESK` and the counts match.

---

## Phase 2: SQL views (60 min) → `sql/01_views.sql`

For each view: write it, run it, run its check in `sql/99_checks.sql` (no rows = pass), then get it reviewed by `sql-reviewer`.

- [x] `V_DAILY_FEES`: one row per loan per accrual day, with DAILY_FEE **[pair]**
- [x] `V_UTILISATION`: per security, quantity on loan vs lendable **[pair]**
- [x] `V_BORROWER_RISK`: per borrower exposure, coverage and collateral shortfall **[pair]**
- [x] `V_TOP_EARNERS`: last 30 days' revenue, top 5 per sector (`RANK` + `QUALIFY`) **[pair]**
- [x] `V_MONTHLY_REVENUE`: monthly revenue with month-on-month change (`LAG`) **[pair]**
- [x] All checks C1–C12 in `sql/99_checks.sql` return no rows **[you]**

**Done when:** every view returns rows and every check passes.

---

## Phase 3: Management reporting in Streamlit (1.5 h) → `app/` (D-009, replaces Power BI)

- [x] Write the measures in `powerbi/measures.dax` and run `dax-reviewer` (kept as the design reference for the metrics) **[pair]**
- [x] Smoke test: `streamlit run app/streamlit_app.py` shows table row counts (auth is already set up, D-007) **[pair]**
- [x] App structure: two tabs, **Desk Overview** (read-only reporting) and **Desk Ops** (Phase 4) **[agent]**
- [x] Revenue section: KPI cards (Total Revenue, Revenue MTD, MoM % last full month, Utilisation %), monthly revenue split by HOT/GC, revenue by sector, footnote on partial/ramp-up months **[agent]**
- [x] Borrower risk section: coverage by borrower with a 102% line, risk table with shortfall highlighted **[agent]**
- [x] Securities section: top earners per sector, utilisation by tier and sector **[agent]**
- [x] Check 2 numbers against SQL (total revenue, collateral shortfall) **[agent]**
- [x] Owner opens the app and screenshots the Overview tab to `docs/screenshots/` (03–05, from the deployed app, cropped to the app area) **[pair]**

**Done when:** the Overview tab renders with no empty charts and the 2 spot-checks match SQL.

---

## Phase 4: Streamlit app (2 h) → `app/`

- [x] Set up local auth (key-pair, D-007). `.streamlit/secrets.toml` is in place **[pair]**
- [x] Filters: borrower, sector, demand tier (in the tab, not the sidebar: the sidebar is shared with the unfiltered Overview) **[pair]**
- [x] KPI row: open loans, on-loan value, last 30 days' revenue **[pair]**
- [x] Table of loans below minimum coverage (< 102%) **[pair]**
- [x] Action form: pick a loan, choose RECALL or MARGIN CALL, enter a reason. It inserts into `RECALL_LOG` with bind parameters **[pair]**
- [x] Table of recent actions from `RECALL_LOG` **[pair]**
- [x] `app-reviewer` pass **[agent]**
- [x] Deploy to Streamlit in Snowflake and confirm it runs there (`sql/02_deploy_app.sql`, warehouse runtime; action RECALL_ID 101 logged from the deployed app) **[pair]**

**Done when:** an action submitted in the *deployed* app appears in `SELECT * FROM SECLENDING.DESK.RECALL_LOG`.

---

## Phase 5: Bonus GenAI (optional, 30–45 min)

- [x] Check whether Snowflake Cortex LLM functions are available in your account and region (not on trial accounts: AI_COMPLETE, CORTEX.COMPLETE and SUMMARIZE are all refused; D-013) **[agent]**
- [x] "Desk summary" button: send today's KPIs to the LLM and show a 3-sentence commentary, with a rule-based fallback when Cortex is refused (D-013) **[pair]**

**Done when:** the summary shows in the app. Skip this phase if Cortex isn't available.

---

## Phase 5b: Public demo link (D-014)

- [x] Read-only role `DESK_VIEWER`, service user `DESK_PUBLIC_APP` (key pair), warehouse `DESK_PUBLIC_WH` with a 5-credit monthly cap (`sql/03_public_viewer.sql`). Reads verified and INSERT refused **[agent]**
- [x] App read-only mode (`DESK_READ_ONLY`): no action form, no usernames. Checked in the browser **[agent]**
- [x] Deploy on share.streamlit.io with the secrets from `~/.snowflake/desk_public_streamlit_secrets.toml` (Python 3.11) **[you]**
- [x] Put the live URL in the README: https://securities-lending-desk-monitor.streamlit.app/ **[agent]**

---

## Phase 6: Ship (45 min)

- [x] Final README: problem, architecture, screenshots, how to run, next steps **[pair]**
- [x] Push to a public GitHub repo: github.com/ananyap18/Securities-Lending-Desk-Monitor **[pair]**
- [x] Confirm no secrets were committed: history scanned and redacted before the first push (no keys or tokens; Snowflake user, account and Gmail removed) **[agent]**
- [ ] Optional: LinkedIn post with 2 screenshots **[you]**

---

## Phase 7: Interview prep (30 min)

- [ ] Run `interview-drill` for each phase and fix weak answers in `docs/interview-prep.md` **[pair]**
- [ ] Practise the 60-second pitch out loud **[you]**

**Done when:** you can explain every view and measure without notes.

---

### Parking lot (ideas for later, not for today)

- Materialise `V_DAILY_FEES` as a dynamic table if the dashboard gets slow
- Row-level security by region (Snowflake row access policy)
- Power BI version of the Overview (measures already in `powerbi/measures.dax`) once a tenant allows it
- Nightly rebuild with a Snowflake task so the snapshot (DIM_DATE, STATUS) rolls forward. Reporting already anchors on the as-of date (D-010); checks C2/C3 still use `CURRENT_DATE()`, so run them on setup day
- Daily re-marking of collateral prices
