---
name: snowflake-sql
description: Conventions and patterns for writing, changing and testing Snowflake SQL in this project (sql/*.sql, objects in SECLENDING.DESK). Use before writing or reviewing any SQL, view or Snowflake object.
---

# Snowflake SQL for SECLENDING.DESK

## Before writing

1. Read `docs/data-model.md` for the target's grain, its exact column list and the business formulas. Never invent a formula or rename a column.
2. Views go in `sql/01_views.sql`, under their stub header. Their tests are already written in `sql/99_checks.sql`.
3. A new script takes the next free number (`02_...`). `99_checks.sql` always stays last.

## File conventions (match `00_setup.sql`)

- Every object gets a header comment with its grain ("one row per ..."), columns, rules and check IDs.
- Write SQL keywords in UPPERCASE and objects and columns in UPPER_SNAKE_CASE.
- Use `CREATE OR REPLACE VIEW` so the script re-runs cleanly.
- Use one CTE per logical step, named for what it holds (`open_loans`, `accrual_days`), never `t1`.
- List columns explicitly. No `SELECT *` in views.
- Store ratios as fractions (D-005). Round money to 2 dp, and ratios to 4 dp only in the final SELECT, if at all.
- Make NULL vs 0 a deliberate choice: use `COALESCE(x, 0)` for counts and amounts, and `NULLIF(den, 0)` for ratios (NULL means "not applicable"). `DIV0()` returns 0, so use it only when 0 is the true answer.

## Patterns used in this project

```sql
-- Date spine: expand each loan into the days it accrues
JOIN DIM_DATE d
  ON d.DATE_KEY >= l.START_DATE
 AND d.DATE_KEY <  l.END_DATE

-- Keep every security, including those with nothing on loan
FROM DIM_SECURITY s
LEFT JOIN open_qty o ON o.SECURITY_ID = s.SECURITY_ID

-- Conditional aggregation instead of a second pass
COUNT_IF(COLLATERAL_VALUE / LOAN_VALUE < 1.02)
SUM(IFF(cond, amount, 0))

-- Top N per group: filter on the window function with QUALIFY
RANK() OVER (PARTITION BY SECTOR ORDER BY FEE_REVENUE_30D DESC) AS SECTOR_RANK
...
QUALIFY SECTOR_RANK <= 5

-- Period over period
LAG(FEE_REVENUE) OVER (ORDER BY YEAR_MONTH) AS PREV_MONTH_REVENUE
```

## Testing

- After creating a view, run its checks (the IDs are in the header). **No rows = pass.**
- If a check fails, read the returned row as evidence (grain, boundary or rounding), fix the view, then re-run the view and the check.
- A new view needs a new check in `99_checks.sql` in the same style: return only the failing rows, and reconcile against base tables.

## Performance talking points

- An XS warehouse is enough: `V_DAILY_FEES` is about 900k rows.
- Filter early, in the CTE that reads the base table, not after the joins.
- In the Query Profile, look for row counts that jump after a join (a fan-out) and for "bytes spilled".
- Views compute at query time. If Power BI refresh gets slow, materialise `V_DAILY_FEES` as a table or dynamic table, and log that in `docs/decisions.md`.

## Hand-off

1. The owner runs the view and its checks in a Snowflake worksheet. Agents can't reach Snowflake from here, so ask for the output and don't assume it.
2. Ask the `sql-reviewer` subagent to review the change.
3. Run the `checkpoint` skill.
