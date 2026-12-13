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
- [ ] Sign in at app.powerbi.com with a college or work email (a Gmail/Outlook address won't work; use a Microsoft 365 trial "onmicrosoft" account if needed) **[you]**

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
- [ ] `V_TOP_EARNERS`: last 30 days' revenue, top 5 per sector (`RANK` + `QUALIFY`) **[pair]**
- [ ] `V_MONTHLY_REVENUE`: monthly revenue with month-on-month change (`LAG`) **[pair]**
- [ ] All checks C1–C12 in `sql/99_checks.sql` return no rows **[you]**

**Done when:** every view returns rows and every check passes.

---

## Phase 3: Power BI (2.5 h) → `powerbi/`

- [ ] In app.powerbi.com: Create → Get data → Snowflake → "Create a semantic model only". Use Import mode and load `DIM_DATE`, `DIM_SECURITY`, `DIM_BORROWER`, `FACT_LOAN` and `V_DAILY_FEES` **[you]**
      (if sign-in fails because of Snowflake MFA, stop and tell the agent)
- [ ] Model: star schema relationships (single direction, dimension → fact). Mark `DIM_DATE` as the date table **[pair]**
- [ ] Write the measures in `powerbi/measures.dax`, run `dax-reviewer`, then paste them into Power BI **[pair]**
- [ ] Page 1, Desk Overview: KPI cards, revenue trend, revenue by sector **[you]**
- [ ] Page 2, Borrower Risk: coverage by borrower, loans below minimum, shortfall **[you]**
- [ ] Page 3, Securities: top earners, HOT vs GC utilisation, slicers **[you]**
- [ ] Check 2 numbers against SQL (total revenue, collateral shortfall) **[pair]**
- [ ] Screenshot each page to `docs/screenshots/` **[you]**

**Done when:** all 3 pages render with no blank visuals and the 2 spot-checks match SQL.

---

## Phase 4: Streamlit app (2 h) → `app/`

- [ ] Set up local auth (key-pair recommended, steps are in `.streamlit/secrets.toml.example`). Copy it to `.streamlit/secrets.toml` **[you]**
- [ ] Smoke test: `streamlit run app/streamlit_app.py` shows table row counts **[you]**
- [ ] Sidebar filters: borrower, sector, demand tier **[pair]**
- [ ] KPI row: open loans, on-loan value, last 30 days' revenue **[pair]**
- [ ] Table of loans below minimum coverage (< 102%) **[pair]**
- [ ] Action form: pick a loan, choose RECALL or MARGIN CALL, enter a reason. It inserts into `RECALL_LOG` with bind parameters **[pair]**
- [ ] Table of recent actions from `RECALL_LOG` **[pair]**
- [ ] `app-reviewer` pass **[agent]**
- [ ] Deploy to Streamlit in Snowflake and confirm it runs there **[you]**

**Done when:** an action submitted in the *deployed* app appears in `SELECT * FROM SECLENDING.DESK.RECALL_LOG`.

---

## Phase 5: Bonus GenAI (optional, 30–45 min)

- [ ] Check whether Snowflake Cortex LLM functions are available in your account and region **[you]**
- [ ] "Desk summary" button: send today's KPIs to the LLM and show a 3-sentence commentary **[pair]**

**Done when:** the summary shows in the app. Skip this phase if Cortex isn't available.

---

## Phase 6: Ship (45 min)

- [ ] Final README: problem, architecture, screenshots, how to run, next steps **[pair]**
- [ ] Push to a public GitHub repo **[you]**
- [ ] Confirm no secrets were committed: `git log -p | grep -iE "password|private_key|BEGIN"` returns nothing **[you]**
- [ ] Optional: LinkedIn post with 2 screenshots **[you]**

---

## Phase 7: Interview prep (30 min)

- [ ] Run `interview-drill` for each phase and fix weak answers in `docs/interview-prep.md` **[pair]**
- [ ] Practise the 60-second pitch out loud **[you]**

**Done when:** you can explain every view and measure without notes.

---

### Parking lot (ideas for later, not for today)

- Materialise `V_DAILY_FEES` as a dynamic table if Power BI refresh gets slow
- Row-level security in Power BI by region
- Daily re-marking of collateral prices
