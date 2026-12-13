# Interview prep

Filled in as we go: the `checkpoint` skill adds talking points, and `interview-drill` adds questions and weak spots.

## 60-second pitch (draft, rewrite in your own words)

> I built a securities lending desk monitor end to end. Snowflake holds a star schema of loans, securities and counterparties, with SQL views for fee accrual, utilisation and collateral coverage. Power BI sits on top for management reporting: revenue trends, utilisation of hard-to-borrow names, and counterparties below 102% collateral. Alongside it, a Streamlit app running in Snowflake lets the desk act on that: find under-collateralised loans and log recalls or margin calls, written back to Snowflake. Reporting is read-only, actions are audited, and both run off the same governed data.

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
- **Trade-off:** it's a view with about 900k rows, computed at query time. That's fine on an XS warehouse. If Power BI refresh gets slow, materialise it as a dynamic table. The fee isn't rounded, because rounding each row would make the totals drift.

- **V_UTILISATION:** open quantity per security ÷ lendable, with all 200 kept by a LEFT JOIN from `DIM_SECURITY`. Check C6 caught SEC0010 at 117.5%. The cause was the synthetic data (lendable drawn too low), not the view. I fixed it at the source (D-006) rather than capping with `LEAST(rate, 1)`, which would hide a real breach. Max utilisation is now 58%.
- **V_BORROWER_RISK:** one pass of conditional aggregation (`COUNT_IF`, `SUM(IFF(...))`) per borrower. Coverage is Σcollateral ÷ Σexposure, not an average of ratios, so big loans weigh more. 505 of 2,505 open loans are below 102%, with a total shortfall of about $69.8m, which is the margin-call amount.
- **Below-minimum test:** written exactly as the checks write it (`COLLATERAL_VALUE / LOAN_VALUE < 1.02`), so the view and its tests can't disagree on a loan right at the boundary.
- **Testing workflow:** checks run from the terminal (`scripts/run_sql.py --checks C1-C8`), so each view is tested in seconds. The connection uses key-pair auth, with no stored password and no MFA prompts, the same way service accounts connect.

### Phase 3: Power BI

### Phase 4: Streamlit

### Phase 5: GenAI

## Weak spots to revisit
