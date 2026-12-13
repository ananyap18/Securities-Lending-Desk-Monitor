# Decision log

Add a row whenever a choice is made about a tool, a formula, a name or a workaround. Newest at the bottom.

| ID | Date | Decision | Why | Alternatives considered |
|---|---|---|---|---|
| D-001 | 2026-12-13 | Generate synthetic data inside Snowflake with `GENERATOR` and `UNIFORM` | One re-runnable script, no file upload step, no real client data | Python + CSV upload (slower, more moving parts) |
| D-002 | 2026-12-13 | Power BI for read-only reporting; Streamlit for operational actions with write-back | Mirrors how a desk separates reporting from tooling, and gives each tool a clear job | Power BI only (no write-back); Streamlit only (weaker for governed reporting) |
| D-003 | 2026-12-13 | Build the Power BI semantic model, DAX and report in the **Power BI service in the browser** (app.powerbi.com), in Import mode | Power BI Desktop is Windows-only and the owner is on a Mac; browser modelling supports Import mode, relationships and DAX measures, with no VM to set up | Power BI Desktop on a Windows PC; a Windows VM on the Mac (Parallels) |
| D-004 | 2026-12-13 | Fees accrue ACT/360 with the end date exclusive; a loan is OPEN while `END_DATE > today` | Standard money-market convention; keeps accrual and status consistent | End date inclusive (counts one extra day of fee) |
| D-005 | 2026-12-13 | Store ratios as fractions (0.45), and format as % in Power BI and the app | One convention across SQL, DAX and Python; avoids ×100 bugs | Store percentages (45.0) |
