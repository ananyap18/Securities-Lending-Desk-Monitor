> **Status (D-009):** Power BI isn't deployed. This spec is now the layout for the Streamlit **Desk Overview** tab: the same three questions, metrics and reconciliation, built from the SQL views.

# Power BI report spec

Three pages, one question per page. Measures come from `powerbi/measures.dax`.

## Model

| Table | Role | Relationship |
|---|---|---|
| `DIM_DATE` | Date dimension (mark as date table) | DATE_KEY → V_DAILY_FEES[DATE_KEY] |
| `DIM_SECURITY` | Dimension | SECURITY_ID → V_DAILY_FEES, FACT_LOAN |
| `DIM_BORROWER` | Dimension | BORROWER_ID → V_DAILY_FEES, FACT_LOAN |
| `V_DAILY_FEES` | Fact (loan × day) | many side |
| `FACT_LOAN` | Fact (loan) | many side; not related to DIM_DATE |

All relationships are one-to-many, single direction, from dimension to fact. Hide the ID columns on the fact tables.

## Page 1: Desk Overview — "How is the desk earning?"

- KPI cards: Total Revenue, Revenue MTD, Revenue MoM % Last Full Month, Utilisation % (note: utilisation is as of today; the date slicer doesn't apply)
- Line chart: Total Revenue by DIM_DATE[DATE_KEY] (or by month), split by DEMAND_TIER
- Bar chart: Total Revenue by SECTOR
- Slicer: date range
- Footnote: the first and current months are partial, and Dec–Feb is book ramp-up (see docs/data-model.md)

## Page 2: Borrower Risk — "Who owes us collateral?"

- KPI cards: Open Exposure, Coverage %, Loans Below Min, Collateral Shortfall
- Bar chart: Coverage % by BORROWER_NAME, with a 102% reference line
- Table: borrower, rating, Open Exposure, Coverage %, Loans Below Min, Collateral Shortfall (shortfall > 0 shown in red)
- Slicer: REGION
- Note on the page: figures are as of today, so date filters don't apply

## Page 3: Securities — "Where is the demand?"

- Bar chart: top 10 securities by Total Revenue (Top N filter)
- Column chart: Utilisation % by DEMAND_TIER, then by SECTOR
- Table: ticker, sector, tier, Utilisation %, Total Revenue
- Slicers: SECTOR, DEMAND_TIER

## Style

- Fixed colours: HOT = one strong colour, GC = neutral grey, used on every page
- Use red only for below-minimum or shortfall values
- At most 6 visuals per page, with KPI cards across the top row
- Every page title is the question the page answers

## Reconciliation (Phase 3 spot-checks)

| Number | Power BI measure | SQL |
|---|---|---|
| Total revenue, all dates | [Total Revenue] | `SELECT SUM(DAILY_FEE) FROM V_DAILY_FEES` |
| Collateral shortfall | [Collateral Shortfall] | `SELECT SUM(COLLATERAL_SHORTFALL) FROM V_BORROWER_RISK` |
| Loans below minimum | [Loans Below Min] | `SELECT SUM(LOANS_BELOW_MIN) FROM V_BORROWER_RISK` |
| Utilisation per security | [Utilisation %] by TICKER | `SELECT TICKER, UTILISATION_RATE FROM V_UTILISATION` |
| Revenue by month | [Total Revenue] by YEAR_MONTH | `V_MONTHLY_REVENUE.FEE_REVENUE` (MoM matches except the current month: DAX compares the same days of the prior month, SQL the full prior month) |
