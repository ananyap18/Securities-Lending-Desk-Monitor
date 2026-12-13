# Data model and business rules

This is the single source of truth for grain, columns and formulas. The SQL, the DAX and the app all follow it.
If a rule changes, change it here first and log it in `docs/decisions.md`.

All data is synthetic, and the borrower names are fictional. Database and schema: `SECLENDING.DESK`.

## Base tables (created by `sql/00_setup.sql`)

| Table | Grain | Columns |
|---|---|---|
| `DIM_SECURITY` | one row per security (200) | SECURITY_ID, TICKER, SECTOR, COUNTRY, PRICE, LENDABLE_QTY, DEMAND_TIER |
| `DIM_BORROWER` | one row per counterparty (12) | BORROWER_ID, BORROWER_NAME, CREDIT_RATING, REGION |
| `DIM_DATE` | one row per day, for the last 365 days up to today | DATE_KEY, CAL_YEAR, CAL_MONTH, MONTH_NAME, YEAR_MONTH, DAY_OF_WEEK, IS_WEEKDAY |
| `FACT_LOAN` | one row per loan (20,000) | LOAN_ID, SECURITY_ID, BORROWER_ID, START_DATE, END_DATE, QUANTITY, LOAN_VALUE, FEE_BPS, COLLATERAL_TYPE, COLLATERAL_VALUE, STATUS |
| `RECALL_LOG` | one row per action taken in the app | RECALL_ID, LOAN_ID, ACTION, REASON, REQUESTED_BY, REQUESTED_AT |

## Business rules

| Rule | Definition |
|---|---|
| Demand tier | `HOT` = hard to borrow, high fee (SECURITY_ID 1–30). `GC` = general collateral, low fee. |
| Fee | FEE_BPS is an annual rate in basis points, charged on LOAN_VALUE. |
| Daily fee | `LOAN_VALUE × FEE_BPS / 10,000 / 360` (ACT/360 day count) |
| Accrual window | A loan accrues on every day where `START_DATE ≤ day < END_DATE`, up to and including today. |
| Open loan | `STATUS = 'OPEN'` exactly when `END_DATE > today` |
| Utilisation rate | Σ QUANTITY of open loans ÷ LENDABLE_QTY, per security. Stored as a fraction (0.45 = 45%). |
| Coverage ratio | COLLATERAL_VALUE ÷ LOAN_VALUE for one loan; Σ collateral ÷ Σ loan value in aggregate. Stored as a fraction. |
| Minimum coverage | 1.02 (102%). An open loan with coverage below 1.02 is **below minimum**. |
| Collateral shortfall | For loans below minimum: `1.02 × LOAN_VALUE − COLLATERAL_VALUE`. This is the margin call amount. |
| As-of date | The last day in `DIM_DATE` (the day `00_setup.sql` ran). Reporting windows anchor here, not on the wall clock, so results are reproducible (D-010) |
| Last 30 days | `DATE_KEY ≥ as-of date − 29`, i.e. 30 days including the as-of date |

**Simplifications** (mention these up front in an interview): prices are static, collateral isn't re-marked daily, there are no rebates on cash collateral and no partial returns.

## Reporting views (`sql/01_views.sql`)

| View | Grain | Columns |
|---|---|---|
| `V_DAILY_FEES` | loan × accrual day | DATE_KEY, LOAN_ID, SECURITY_ID, BORROWER_ID, LOAN_VALUE, FEE_BPS, DAILY_FEE |
| `V_UTILISATION` | security (all 200, including ones with nothing on loan) | SECURITY_ID, TICKER, SECTOR, DEMAND_TIER, LENDABLE_QTY, ON_LOAN_QTY, UTILISATION_RATE |
| `V_BORROWER_RISK` | borrower | BORROWER_ID, BORROWER_NAME, CREDIT_RATING, REGION, OPEN_LOANS, OPEN_EXPOSURE, COLLATERAL_VALUE, COVERAGE_RATIO, LOANS_BELOW_MIN, COLLATERAL_SHORTFALL |
| `V_TOP_EARNERS` | security, top 5 per sector | SECTOR, SECURITY_ID, TICKER, DEMAND_TIER, FEE_REVENUE_30D, SECTOR_RANK |
| `V_MONTHLY_REVENUE` | calendar month | YEAR_MONTH, FEE_REVENUE, PREV_MONTH_REVENUE, MOM_CHANGE_RATE |

The first month and the current month in `V_MONTHLY_REVENUE` are partial, because the data covers a rolling 365-day window. Say so in the report.

## What to expect from the data

- About 2,500 open loans. Roughly 20% of them are below minimum coverage, since collateral is generated at 100–110%.
- HOT securities carry about 40% of all loans and fees of 100–800 bps, so they dominate revenue and utilisation.
- GC securities have low utilisation and fees of 5–50 bps.
- Monthly revenue ramps up over the first ~3 months (Dec–Feb), because every loan starts inside the 365-day window and terms run up to 90 days, so the book is still filling up. It's flat at around 65–73m a month after that. The current month is partial. Treat the early months as a ramp-up, not real growth.
