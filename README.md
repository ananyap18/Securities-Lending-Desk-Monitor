# Securities Lending Desk Monitor

> Status: in progress. See `TODO.md`.

A one-day portfolio project. It puts one Snowflake data layer behind two tools a securities lending desk actually needs:

- **Desk Overview** (management reporting, read-only): fee revenue, utilisation, counterparty collateral coverage.
- **Desk Ops** (operations): find under-collateralised loans and log recalls or margin calls back to Snowflake.

Both are tabs of one Streamlit app that runs locally and in Streamlit in Snowflake.

```
Snowflake (SECLENDING.DESK)
  tables ─► SQL views ─► Streamlit app ─┬─► Desk Overview tab  (read-only reporting)
                                        └─► Desk Ops tab       (read + write-back)
```

All data is synthetic and generated in Snowflake by `sql/00_setup.sql`. Counterparty names are fictional.

## Repo layout

| Path | Contents |
|---|---|
| `sql/` | `00_setup.sql` (data), `01_views.sql` (reporting views), `99_checks.sql` (tests) |
| `app/` | Streamlit app |
| `powerbi/` | DAX measure design (reference; Power BI not deployed, see D-009) |
| `docs/` | Data model and business rules, decision log, screenshots |

## Run it

1. Run `sql/00_setup.sql`, then `sql/01_views.sql`, in a Snowflake worksheet.
2. `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
3. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill it in.
4. `streamlit run app/streamlit_app.py`
5. Deploy to Streamlit in Snowflake: `python scripts/run_sql.py sql/02_deploy_app.sql`

<!-- Phase 6: add screenshots, design decisions and next steps -->
