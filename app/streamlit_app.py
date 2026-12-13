"""Securities Lending Desk Ops: Streamlit app.

Phase 4 in TODO.md builds this out step by step. For now it is a connection
smoke test: if you see row counts, Snowflake access works both locally and
in Streamlit in Snowflake.
"""

import streamlit as st

st.set_page_config(page_title="SecLending Desk Ops", layout="wide")
st.title("Securities Lending Desk Ops")

# Locally this reads [connections.snowflake] from .streamlit/secrets.toml.
# In Streamlit in Snowflake it uses the app's own session, so no secrets are needed.
conn = st.connection("snowflake")

counts = conn.query(
    """
    SELECT 'DIM_SECURITY' AS TABLE_NAME, COUNT(*) AS ROW_COUNT FROM SECLENDING.DESK.DIM_SECURITY
    UNION ALL SELECT 'DIM_BORROWER', COUNT(*) FROM SECLENDING.DESK.DIM_BORROWER
    UNION ALL SELECT 'DIM_DATE',     COUNT(*) FROM SECLENDING.DESK.DIM_DATE
    UNION ALL SELECT 'FACT_LOAN',    COUNT(*) FROM SECLENDING.DESK.FACT_LOAN
    UNION ALL SELECT 'RECALL_LOG',   COUNT(*) FROM SECLENDING.DESK.RECALL_LOG
    """,
    ttl=600,
)

st.subheader("Connection check")
st.dataframe(counts, hide_index=True)
st.caption("Next: TODO.md Phase 4. Add filters, KPIs, below-minimum loans and the action form.")
