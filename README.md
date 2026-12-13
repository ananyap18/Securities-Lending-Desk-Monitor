# Securities Lending Desk Monitor

A securities lending desk needs two things from its data: **management reporting** (how much are we earning, where is demand, who owes us collateral) and **desk operations** (find under-collateralised loans and act on them, with an audit trail).

This project builds both on **one governed Snowflake data layer**: a star schema, five tested SQL views, and a Streamlit app that runs inside Snowflake. It has a read-only **Desk Overview** tab for reporting and a **Desk Ops** tab that writes margin calls and recalls back to Snowflake.

> All data is synthetic, generated inside Snowflake by `sql/00_setup.sql`. Borrower names are fictional.

**Live demo (read-only):** **https://securities-lending-desk-monitor.streamlit.app/** It runs on a Snowflake trial, so if the link has stopped working, the screenshots below show the same app.

![Desk Overview: how is the desk earning?](docs/screenshots/03-overview-earning.png)

## Architecture

```
Snowflake  SECLENDING.DESK
├── tables  DIM_SECURITY (200)  DIM_BORROWER (12)  DIM_DATE (365)  FACT_LOAN (20,000)  RECALL_LOG
├── views   V_DAILY_FEES  V_UTILISATION  V_BORROWER_RISK  V_TOP_EARNERS  V_MONTHLY_REVENUE
│           └── 12 reconciliation checks (sql/99_checks.sql): each returns no rows when the view is right
│
└──► Streamlit in Snowflake app (DESK_MONITOR)
     ├── Desk Overview   read-only management reporting
     └── Desk Ops        filters, loans below 102%, margin call / recall form ──► INSERT into RECALL_LOG
```

- **Business rules live in one place**: [`docs/data-model.md`](docs/data-model.md) defines grain, columns and every formula. The SQL views implement them, and the app only reads the views and formats the results.
- **Every view is tested.** Each check in [`sql/99_checks.sql`](sql/99_checks.sql) reconciles a view against the base tables a second way. For example, total fees from the daily date spine must equal a per-loan `DATEDIFF` calculation.

## What it shows

| Desk Overview: who owes us collateral? | Desk Overview: where is the demand? |
|---|---|
| ![Collateral](docs/screenshots/04-overview-collateral.png) | ![Demand](docs/screenshots/05-overview-demand.png) |

**Desk summary:** a button on the Overview turns the KPIs into a 3-sentence note for the desk head. It calls Snowflake Cortex (`AI_COMPLETE`) when the account allows it. The model only gets figures already computed by the views and is told not to recalculate them. On a trial account, where Cortex is unavailable, it falls back to a rule-based summary from the same figures, and the caption says which source was used (D-013).

**Desk Ops:** filter by borrower, sector or demand tier, then work the list of open loans below 102% coverage (largest shortfall first). Logging a margin call or recall writes to `RECALL_LOG` and shows up straight away in Recent actions.

![Desk Ops: log an action](docs/screenshots/06-desk-ops.png)

### Headline numbers (as of the data snapshot)

| Metric | Value |
|---|---|
| Fee revenue, 12 months | $768.5m |
| Open loans / exposure | 2,505 / $34.3bn |
| Aggregate collateral coverage | 105.0% |
| Loans below 102% minimum | 505 |
| Collateral shortfall (margin-call amount) | $69.8m |

The app's KPIs match the SQL views exactly. Check C2 also matches two independent fee calculations to within 0.01%.

## Domain in one minute

- **Securities lending:** a lender (for example a pension fund) lends shares to a borrower (for example a hedge fund shorting them). The borrower pays an annual **fee** in basis points and posts **collateral** worth more than the loan.
- **HOT vs GC:** hard-to-borrow "specials" earn 100–800 bps, while general collateral earns 5–50 bps. Here 30 HOT names carry about 40% of loans and most of the revenue.
- **Utilisation:** quantity on loan ÷ lendable quantity.
- **Coverage:** collateral ÷ loan value. Below **102%**, the desk issues a **margin call** for the shortfall (`1.02 × loan − collateral`), or **recalls** the shares.

## Engineering decisions

The full log, with alternatives considered, is in [`docs/decisions.md`](docs/decisions.md). The highlights:

- **The fee accrual is a date spine.** `V_DAILY_FEES` expands each loan into one row per accrual day (ACT/360, end date excluded), so daily, 30-day, monthly and per-security revenue are all a plain `SUM`.
- **Fix data at the source, not in the view.** Check C6 caught one security at 117% utilisation. The synthetic lendable quantity had been drawn too low. Capping the rate with `LEAST(rate, 1)` would have hidden a real breach, so I fixed the data generator instead (D-006).
- **One as-of date.** The calendar and loan statuses are a snapshot. Every reporting window anchors on `MAX(DIM_DATE)` rather than the wall clock, so the numbers are reproducible and reconcile with each other (D-010).
- **Bind parameters only.** Every user-chosen value goes to Snowflake as a `?` bind through the Snowpark session (D-011). `REQUESTED_BY` and `REQUESTED_AT` come from column defaults (`CURRENT_USER()`, `CURRENT_TIMESTAMP()`), so the audit trail can't be spoofed from the UI.
- **Watch the database/pandas boundary.** Snowflake `NUMBER` arrives in pandas as `Decimal`, which made a chart show 40,000,000%. Chart and maths columns are cast with `::FLOAT` in SQL.
- **Charts that don't mislead.** Coverage sits in a narrow 103–106% band, so it's a dot plot with a 102% reference line rather than bars on a cut-off axis. HOT/GC colours are fixed on every chart, and red is used only for risk.
- **Key-pair auth, no passwords.** Local runs and scripts connect with an RSA key pair kept outside the repo (D-007).
- **A public demo that can't write.** The public copy on Streamlit Community Cloud logs in as a key-pair service user whose role only has SELECT, on its own warehouse capped at 5 credits a month. Snowflake refuses its INSERTs whatever the UI does (D-014).
- **Repeatable deploy.** `sql/02_deploy_app.sql` uploads the app to a stage and runs `CREATE STREAMLIT` on the warehouse runtime, with packages pinned to the tested versions (D-012).
- **Why no Power BI.** The plan was Power BI for reporting, but my Microsoft tenant blocked self-service sign-up. I built the reporting in Streamlit on the same views instead (D-009). The reviewed DAX measures are kept in [`powerbi/measures.dax`](powerbi/measures.dax) as the metric design.

## Run it

**Prerequisites:** a Snowflake account (the free trial works) and Python 3.10–3.12.

1. **Data and views.** In a Snowsight worksheet, run [`sql/00_setup.sql`](sql/00_setup.sql) then [`sql/01_views.sql`](sql/01_views.sql) with **Run All**.
2. **Python environment:**
   ```bash
   python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
   ```
3. **Connection.** Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in your account, user and key path. The key-pair steps are in the example file. This file is git-ignored.
4. **Tests.** Every check should print `PASS`:
   ```bash
   python scripts/run_sql.py --checks C1-C12
   ```
5. **Run locally:**
   ```bash
   streamlit run app/streamlit_app.py
   ```
6. **Deploy to Streamlit in Snowflake:**
   ```bash
   python scripts/run_sql.py sql/02_deploy_app.sql
   ```
   Then open Snowsight → Streamlit → *Securities Lending Desk Monitor*.

The checks compare against the calendar that `00_setup.sql` builds. If you come back on a later day, re-run `00_setup.sql` and `01_views.sql` first.

## Repo layout

| Path | Contents |
|---|---|
| `sql/` | `00_setup.sql` (schema and synthetic data), `01_views.sql` (reporting views), `02_deploy_app.sql` (deploy), `99_checks.sql` (tests C1–C12) |
| `app/` | `streamlit_app.py` (UI), `queries.py` (all SQL) |
| `deploy/snowflake/` | `environment.yml`: package pins for Streamlit in Snowflake (kept out of `app/` so Community Cloud uses `requirements.txt`, D-014) |
| `scripts/` | `run_sql.py`: run SQL files and checks from the terminal |
| `docs/` | `data-model.md` (rules), `decisions.md` (decision log), `interview-prep.md`, `screenshots/` |
| `powerbi/` | DAX measure design and report spec (reference; not deployed, D-009) |

## Limitations and next steps

**Simplifications.** Prices are static and collateral isn't re-marked daily. There are no cash-collateral rebates and no partial returns. The data is a one-off snapshot.

With more time I would:
- **Roll the snapshot forward nightly** with a Snowflake task (calendar, statuses, collateral re-marks).
- **Give the desk app its own least-privilege role** (read on views, insert on `RECALL_LOG` only) instead of `ACCOUNTADMIN`. The public demo already does this with a SELECT-only role (D-014).
- **Add row-level security by region** with a row access policy.
- **Make `V_DAILY_FEES` a dynamic table** if dashboards get slow (it has about 830k rows today).
- **Validate LLM output**: reject a Cortex summary that mentions any figure not in the facts it was given.
- **Build a Power BI version** of the Overview on the same views, once a tenant allows it.

---

Built as a one-day portfolio project, pairing with an AI coding agent. Progress, decisions and the session log are in [`TODO.md`](TODO.md), [`docs/decisions.md`](docs/decisions.md) and [`history.md`](history.md).
