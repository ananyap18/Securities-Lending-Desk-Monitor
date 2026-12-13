---
name: streamlit-in-snowflake
description: Patterns for this project's Streamlit desk-ops app in app/, which runs locally and in Streamlit in Snowflake. Covers the connection, caching, safe write-back with bind parameters, layout and deployment. Use before writing, reviewing or deploying app code.
---

# Streamlit desk-ops app (local and in Streamlit in Snowflake)

## Layout of `app/streamlit_app.py`

Keep it to one file until it passes about 250 lines. Then move the SQL into `app/queries.py` and keep the UI in `streamlit_app.py`.

From top to bottom:
1. Page config and title
2. Sidebar filters: borrower, sector, demand tier
3. KPI row: three `st.metric` values (open loans, on-loan value, last 30 days' revenue)
4. Loans below minimum coverage (`st.dataframe`, sorted by shortfall, largest first)
5. Action form (`st.form`): loan, RECALL or MARGIN CALL, reason. It inserts into `RECALL_LOG`
6. Recent actions from `RECALL_LOG`

## Connection: one approach for both places

```python
conn = st.connection("snowflake")
```

- **Locally**, it reads `[connections.snowflake]` from `.streamlit/secrets.toml` (git-ignored; see the `.example` file). Run from the repo root.
- **In Snowflake**, it uses the app's own session, so no secrets file is needed.

Reads use `conn.query(sql, params=..., ttl=...)`, which returns a cached pandas DataFrame.
- Dimension lists for filters: `ttl=3600`
- KPI and loan queries: `ttl=600`
- `RECALL_LOG`: `ttl=0`, so a new action shows up straight away

Writes go through the Snowpark session, with bind parameters:

```python
session = conn.session()
session.sql(
    "INSERT INTO SECLENDING.DESK.RECALL_LOG (LOAN_ID, ACTION, REASON) VALUES (?, ?, ?)",
    params=[loan_id, action, reason],
).collect()
```

Check the exact placeholder style against the installed library versions the first time it runs, and log what worked in `docs/decisions.md`.

## Rules

- Never put widget values into SQL with f-strings, `.format()` or `+`. Always use parameters.
- Fully qualify every object: `SECLENDING.DESK.<NAME>`.
- Push filters into SQL `WHERE` clauses for the fact tables. The small dimension lists are fine in pandas.
- Snowflake returns UPPERCASE column names. Keep them in code, and rename only for display (`column_config`).
- Format money as currency and ratios as % (they're stored as fractions, D-005).
- Handle the empty state: if the filters return no rows, show `st.info`, not an empty table or an error.
- The form must validate input (reason required), submit once, and confirm with `st.success`.

## Run locally

```bash
source .venv/bin/activate
streamlit run app/streamlit_app.py
```

## Deploy to Streamlit in Snowflake

1. Snowsight → Projects → Streamlit → **+ Streamlit App**. Choose `SECLENDING.DESK` and a warehouse.
2. Paste in `app/streamlit_app.py` (and `app/queries.py` if it exists).
3. Your role needs USAGE on the warehouse, database and schema, CREATE STREAMLIT on the schema, and INSERT on `RECALL_LOG`.
4. Snowflake offers two runtimes (warehouse and container). Use the default Snowsight offers, and log it in `docs/decisions.md`.
5. Before relying on anything beyond core widgets, check Snowflake's unsupported-features list for that runtime.

## Hand-off

1. Run `python3 -m py_compile app/streamlit_app.py`, then the owner runs the app and reports what they see.
2. Ask the `app-reviewer` subagent to review before deploying.
3. Run the `checkpoint` skill.
