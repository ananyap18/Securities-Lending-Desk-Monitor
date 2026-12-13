# Securities Lending Desk Monitor

> Status: in progress. See `TODO.md`.

A one-day portfolio project. It puts one Snowflake data layer behind two tools a securities lending desk actually needs:

- **Power BI** for management reporting: fee revenue, utilisation, counterparty collateral coverage.
- **Streamlit in Snowflake** for desk operations: find under-collateralised loans and log recalls or margin calls back to Snowflake.

```
Snowflake (SECLENDING.DESK)
  tables ─► SQL views ─┬─► Power BI report   (read-only reporting)
                       └─► Streamlit app     (read + write-back)
```

All data is synthetic and generated in Snowflake by `sql/00_setup.sql`. Counterparty names are fictional.

## Repo layout

| Path | Contents |
|---|---|
| `sql/` | `00_setup.sql` (data), `01_views.sql` (reporting views), `99_checks.sql` (tests) |
| `app/` | Streamlit app |
| `powerbi/` | DAX measures and report spec |
| `docs/` | Data model and business rules, decision log, screenshots |

## Run it

1. Run `sql/00_setup.sql`, then `sql/01_views.sql`, in a Snowflake worksheet.
2. `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
3. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill it in.
4. `streamlit run app/streamlit_app.py`

<!-- Phase 6: add screenshots, design decisions and next steps -->
