# Decision log

Add a row whenever a choice is made about a tool, a formula, a name or a workaround. Newest at the bottom.

| ID | Date | Decision | Why | Alternatives considered |
|---|---|---|---|---|
| D-001 | 2026-12-13 | Generate synthetic data inside Snowflake with `GENERATOR` and `UNIFORM` | One re-runnable script, no file upload step, no real client data | Python + CSV upload (slower, more moving parts) |
| D-002 | 2026-12-13 | Power BI for read-only reporting; Streamlit for operational actions with write-back | Mirrors how a desk separates reporting from tooling, and gives each tool a clear job | Power BI only (no write-back); Streamlit only (weaker for governed reporting) |
| D-003 | 2026-12-13 | Build the Power BI semantic model, DAX and report in the **Power BI service in the browser** (app.powerbi.com), in Import mode | Power BI Desktop is Windows-only and the owner is on a Mac; browser modelling supports Import mode, relationships and DAX measures, with no VM to set up | Power BI Desktop on a Windows PC; a Windows VM on the Mac (Parallels) |
| D-004 | 2026-12-13 | Fees accrue ACT/360 with the end date exclusive; a loan is OPEN while `END_DATE > today` | Standard money-market convention; keeps accrual and status consistent | End date inclusive (counts one extra day of fee) |
| D-005 | 2026-12-13 | Store ratios as fractions (0.45), and format as % in Power BI and the app | One convention across SQL, DAX and Python; avoids ×100 bugs | Store percentages (45.0) |
| D-006 | 2026-12-13 | HOT securities get LENDABLE_QTY 4–8M (GC keeps 2–6M); C6 stays strict (utilisation must be ≤ 1) | First run had SEC0010 at 117.5% utilisation: HOT names average ~2.1M on loan, and a 2M lendable draw could fall below that. A lender can't lend more than it holds, so the data was unrealistic, not the view | Cap the rate with `LEAST(rate, 1)` (hides a breach); relax C6 to report over-lent names as exceptions (weakens the test) |
| D-007 | 2026-12-13 | Agent runs SQL and checks itself via `scripts/run_sql.py`, with key-pair auth (private key in `~/.snowflake/`, settings in git-ignored `.streamlit/secrets.toml`, no password) | Copying SQL into Snowsight and screenshotting results was slowing every step; the app needs the same local connection in Phase 4 anyway | Owner runs everything in Snowsight (slow); password auth (stored secret, MFA prompts) |
