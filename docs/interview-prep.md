# Interview prep

Filled in as we go: the `checkpoint` skill adds talking points, and `interview-drill` adds questions and weak spots.

## 60-second pitch (draft, rewrite in your own words)

> I built a securities lending desk monitor end to end. Snowflake holds a star schema of loans, securities and counterparties, with SQL views for fee accrual, utilisation and collateral coverage. A Streamlit app running in Snowflake sits on top with two tabs. A read-only Desk Overview for management: revenue trends, utilisation of hard-to-borrow names, and counterparties below 102% collateral. And a Desk Ops tab where the desk acts on it: find under-collateralised loans and log recalls or margin calls, written back to Snowflake. Reporting is read-only, actions are audited, and both run off the same governed data.

## Domain basics (securities lending)

| Term | Meaning |
|---|---|
| Lendable | Securities a lender's clients have made available to lend |
| Utilisation | Share of lendable that is currently on loan |
| GC vs HOT ("specials") | GC is easy to borrow and earns low fees. Hard-to-borrow names earn high fees. |
| Fee (bps) | Annual fee the borrower pays, in basis points of the loan value |
| Collateral and margin | The borrower posts collateral worth more than the loan. 102% is a common minimum (105% for cross-currency). |
| Margin call | A request for more collateral when coverage falls below the minimum |
| Recall | The lender asks for the securities back, e.g. to sell them or to vote |

## Phase notes

### Phase 1: Data

- **Built:** one re-runnable script makes a star schema (3 dimensions, a 20,000-row loan fact and an action log) from Snowflake's `GENERATOR` and `UNIFORM`. There's no file upload, and no real client data.
- **Trade-off:** `DIM_DATE` and `STATUS` are fixed on the day the script runs, so "today" is a snapshot. Checks that use `CURRENT_DATE()` must run the same day as setup, or after re-running setup. In production a scheduled task would roll the calendar forward and set statuses each night.
- **With more time:** a fixed random seed for reproducible data, and realistic skew (a few borrowers holding most of the exposure).

### Phase 2: SQL views

- **V_DAILY_FEES, what was built:** each loan is expanded into one row per accrual day by range-joining to `DIM_DATE` on `[START_DATE, END_DATE)` (a date spine). Every revenue figure later (30-day, monthly, per security, per borrower) is then a plain `SUM(DAILY_FEE)`.
- **How it's tested:** C2 recalculates fees per loan with `DATEDIFF` and checks that the total matches the view's. Two independent methods agree, which is stronger than eyeballing the numbers.
- **Size:** 832,654 rows (2,505 open loans at setup time).
- **Trade-off:** it's a view with about 900k rows, computed at query time. That's fine on an XS warehouse. If the dashboard gets slow, materialise it as a dynamic table. The fee isn't rounded, because rounding each row would make the totals drift.

- **V_UTILISATION:** open quantity per security ÷ lendable, with all 200 kept by a LEFT JOIN from `DIM_SECURITY`. Check C6 caught SEC0010 at 117.5%. The cause was the synthetic data (lendable drawn too low), not the view. I fixed it at the source (D-006) rather than capping with `LEAST(rate, 1)`, which would hide a real breach. Max utilisation is now 58%.
- **V_BORROWER_RISK:** one pass of conditional aggregation (`COUNT_IF`, `SUM(IFF(...))`) per borrower. Coverage is Σcollateral ÷ Σexposure, not an average of ratios, so big loans weigh more. 505 of 2,505 open loans are below 102%, with a total shortfall of about $69.8m, which is the margin-call amount.
- **Below-minimum test:** written exactly as the checks write it (`COLLATERAL_VALUE / LOAN_VALUE < 1.02`), so the view and its tests can't disagree on a loan right at the boundary.
- **Testing workflow:** checks run from the terminal (`scripts/run_sql.py --checks C1-C8`), so each view is tested in seconds. The connection uses key-pair auth, with no stored password and no MFA prompts, the same way service accounts connect.

- **V_TOP_EARNERS:** 30-day revenue per security from `V_DAILY_FEES`, then `RANK() OVER (PARTITION BY SECTOR ...)` and `QUALIFY SECTOR_RANK <= 5`. `QUALIFY` filters on a window function without wrapping it in a subquery. 30 of the 40 rows are HOT names, and GC only fills the gaps where a sector has fewer than 5 HOT names.
- **RANK vs ROW_NUMBER vs DENSE_RANK:** plain RANK keeps ties, so a tie at 5th would give 6 rows, and DENSE_RANK gives even more. I added `SECURITY_ID` as a tiebreaker so it's exactly 5 every time and deterministic (D-008). The reviewer caught this. C9 would only have failed on an actual tie.
- **V_MONTHLY_REVENUE:** monthly sum plus `LAG()` for the previous month. Months come from `DIM_DATE`, so a month with no fees still shows as 0. MoM is NULL in the first month (there's no prior month) and wherever the previous month is 0 (`NULLIF`).
- **Reading the trend honestly:** Jan shows +459%. That's book build-up in synthetic data whose loans all start inside the window, not real growth. Dec 2026 is a partial month. I'd say this before anyone else spots it.

### Phase 3: Management reporting

- **Why no Power BI:** my test tenant blocked self-service Fabric sign-up, so I made a scoped call. I built the reporting in Streamlit on the same views, and kept the DAX measures (reviewed) as the metric design (D-009). The data layer is tool-agnostic, so adding Power BI later is just a new consumer of the same views.
- **What I built:** a read-only Desk Overview tab with three sections, each answering one question ("How is the desk earning?", "Who owes us collateral?", "Where is the demand?"). It reads the views only. Business logic stays in SQL, and the app just formats it.
- **As-of date:** the dashboard anchors on `MAX(DIM_DATE.DATE_KEY)`, the data snapshot, not the wall clock. So the KPIs agree with the views and checks even if I open it tomorrow.
- **Chart choices:** coverage sits in a narrow 103–106% band, so I used a dot plot with a dashed 102% line. A bar chart on an axis that doesn't start at 0 would exaggerate the differences. HOT/GC colours are fixed on every chart, and red is used only for risk.
- **Bug I hit:** Snowflake `NUMBER` arrives in pandas as `Decimal`, and Altair rendered utilisation as 40,000,000%. I fixed it with `::FLOAT` in the SQL. Watch dtypes at the database/pandas boundary.
- **Reconciliation:** total revenue $768.5m, shortfall $69.8m, 505 below minimum and exposure $34.3bn all match the SQL views.
- **DAX I can still talk through:** `HASONEVALUE` guard on MoM % (a card with the whole year in context would compare 12 months with 11), `TOTALMTD` and `DATEADD` needing a marked contiguous date table, SUMX over a FILTER for the loan-level shortfall, and COALESCE for 0 vs BLANK.

### Phase 4: Streamlit

- **Bind parameters:** every user-chosen value goes to Snowflake as a `?` bind through the Snowpark session, never as SQL text. Multi-select filters build `IN (?, ?, ?)`. Only the *count* of placeholders depends on input, and column names are fixed in code.
- **Write-back:** the insert sends only LOAN_ID, ACTION and REASON. `REQUESTED_BY` and `REQUESTED_AT` come from column defaults (`CURRENT_USER()`, `CURRENT_TIMESTAMP()`), so the audit trail can't be spoofed from the UI.
- **Caching:** dimension lists cache for 1 hour and KPIs for 10 minutes. The action log isn't cached, so a new action appears straight away. The below-minimum list cache is cleared after an insert, because its "last action" column changed.
- **Code layout:** the SQL is in `queries.py` and the UI in `streamlit_app.py`. This keeps all the SQL reviewable in one place.

### Phase 5: GenAI

- **Built:** a "Generate desk summary" button. It sends the KPIs, already computed by the governed views, to Cortex `AI_COMPLETE` for a 3-sentence note to the desk head. The LLM writes prose but never computes numbers: it gets fixed figures and is told not to recalculate.
- **Trade-off:** the trial account refuses Cortex, so the app falls back to a deterministic template from the same facts and shows which source it used. It degrades gracefully instead of hiding the feature, and the same code uses the LLM on a paid account (D-013).
- **Gotcha:** Streamlit markdown read `$768.5m ... $30.0m` as a LaTeX formula, so dollar signs are escaped. Results are cached per set of facts, so repeat clicks don't cost credits.
- **With more time:** a "numbers check" that rejects any LLM output containing a figure not in the facts list.

## Weak spots to revisit
