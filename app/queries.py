"""All SQL for the app. The UI lives in streamlit_app.py.

Rules (see .agents/skills/streamlit-in-snowflake):
- Every object is fully qualified: SECLENDING.DESK.<NAME>.
- Widget values never go into SQL text. They are passed as bind parameters
  (`?` placeholders, sent separately to Snowflake via the Snowpark session).
- Reporting windows anchor on the as-of date, MAX(DIM_DATE.DATE_KEY) (D-010).
- Columns that feed charts or maths are cast ::FLOAT, because Snowflake NUMBER
  arrives in pandas as Decimal, which charts and formatters mishandle.
"""

import streamlit as st

# Locally: [connections.snowflake] in .streamlit/secrets.toml.
# In Streamlit in Snowflake: the app's own session, no secrets file.
conn = st.connection("snowflake")

AS_OF = "(SELECT MAX(DATE_KEY) FROM SECLENDING.DESK.DIM_DATE)"


def _run(sql, params=None):
    """Run SQL with server-side bind parameters and return a pandas DataFrame."""
    return conn.session().sql(sql, params=params or []).to_pandas()


def _filters(borrowers, sectors, tiers):
    """Build ' AND col IN (?, ?)' clauses for the chosen filter values.

    Only the number of `?` placeholders depends on the input; the values
    themselves travel as bind parameters. Column names are fixed in code.
    So the f-strings that splice `clause` / `AS_OF` into SQL only ever
    insert code constants and `?`, never user text.
    An empty selection means "all", so it adds no clause.
    """
    sql, params = "", []
    for column, values in (
        ("b.BORROWER_NAME", borrowers),
        ("s.SECTOR", sectors),
        ("s.DEMAND_TIER", tiers),
    ):
        if values:
            sql += f" AND {column} IN ({', '.join('?' for _ in values)})"
            params += list(values)
    return sql, params


# ============================================================================
# Desk Overview (read-only, no user input in SQL)
# ============================================================================
def overview_kpis():
    return conn.query(
        f"""
        WITH as_of AS (
            SELECT {AS_OF} AS AS_OF_DATE
        ),
        revenue AS (
            SELECT SUM(f.DAILY_FEE)::FLOAT                                                   AS TOTAL_REVENUE,
                   SUM(IFF(f.DATE_KEY >= DATE_TRUNC('month', a.AS_OF_DATE), f.DAILY_FEE, 0))::FLOAT AS REVENUE_MTD
            FROM SECLENDING.DESK.V_DAILY_FEES f
            CROSS JOIN as_of a
        ),
        last_full_month AS (
            SELECT m.MOM_CHANGE_RATE::FLOAT                                 AS MOM_LAST_FULL_MONTH,
                   TO_CHAR(DATEADD(month, -1, a.AS_OF_DATE), 'Mon YYYY')    AS LAST_FULL_MONTH
            FROM as_of a
            LEFT JOIN SECLENDING.DESK.V_MONTHLY_REVENUE m
              ON m.YEAR_MONTH = TO_CHAR(DATEADD(month, -1, a.AS_OF_DATE), 'YYYY-MM')
        ),
        utilisation AS (
            SELECT (SUM(ON_LOAN_QTY) / NULLIF(SUM(LENDABLE_QTY), 0))::FLOAT AS UTILISATION_RATE
            FROM SECLENDING.DESK.V_UTILISATION
        ),
        risk AS (
            SELECT SUM(OPEN_EXPOSURE)::FLOAT                                         AS OPEN_EXPOSURE,
                   (SUM(COLLATERAL_VALUE) / NULLIF(SUM(OPEN_EXPOSURE), 0))::FLOAT    AS COVERAGE_RATIO,
                   SUM(LOANS_BELOW_MIN)                                              AS LOANS_BELOW_MIN,
                   SUM(COLLATERAL_SHORTFALL)::FLOAT                                  AS COLLATERAL_SHORTFALL
            FROM SECLENDING.DESK.V_BORROWER_RISK
        )
        SELECT a.AS_OF_DATE, r.TOTAL_REVENUE, r.REVENUE_MTD,
               l.MOM_LAST_FULL_MONTH, l.LAST_FULL_MONTH,
               u.UTILISATION_RATE,
               k.OPEN_EXPOSURE, k.COVERAGE_RATIO, k.LOANS_BELOW_MIN, k.COLLATERAL_SHORTFALL
        FROM as_of a
        CROSS JOIN revenue r
        CROSS JOIN last_full_month l
        CROSS JOIN utilisation u
        CROSS JOIN risk k
        """,
        ttl=600,
    ).iloc[0]


def monthly_by_tier():
    return conn.query(
        """
        SELECT d.YEAR_MONTH, s.DEMAND_TIER, SUM(f.DAILY_FEE)::FLOAT AS FEE_REVENUE
        FROM SECLENDING.DESK.V_DAILY_FEES f
        JOIN SECLENDING.DESK.DIM_DATE d     ON d.DATE_KEY = f.DATE_KEY
        JOIN SECLENDING.DESK.DIM_SECURITY s ON s.SECURITY_ID = f.SECURITY_ID
        GROUP BY d.YEAR_MONTH, s.DEMAND_TIER
        ORDER BY d.YEAR_MONTH
        """,
        ttl=600,
    )


def revenue_by_sector():
    return conn.query(
        """
        SELECT s.SECTOR, s.DEMAND_TIER, SUM(f.DAILY_FEE)::FLOAT AS FEE_REVENUE
        FROM SECLENDING.DESK.V_DAILY_FEES f
        JOIN SECLENDING.DESK.DIM_SECURITY s ON s.SECURITY_ID = f.SECURITY_ID
        GROUP BY s.SECTOR, s.DEMAND_TIER
        """,
        ttl=600,
    )


def borrower_risk():
    return conn.query(
        """
        SELECT BORROWER_NAME, CREDIT_RATING, REGION, OPEN_LOANS,
               OPEN_EXPOSURE::FLOAT        AS OPEN_EXPOSURE,
               COLLATERAL_VALUE::FLOAT     AS COLLATERAL_VALUE,
               COVERAGE_RATIO::FLOAT       AS COVERAGE_RATIO,
               LOANS_BELOW_MIN,
               COLLATERAL_SHORTFALL::FLOAT AS COLLATERAL_SHORTFALL
        FROM SECLENDING.DESK.V_BORROWER_RISK
        ORDER BY COLLATERAL_SHORTFALL DESC
        """,
        ttl=600,
    )


def top_earners():
    return conn.query(
        """
        SELECT SECTOR, SECTOR_RANK, TICKER, DEMAND_TIER, FEE_REVENUE_30D::FLOAT AS FEE_REVENUE_30D
        FROM SECLENDING.DESK.V_TOP_EARNERS
        ORDER BY SECTOR, SECTOR_RANK
        """,
        ttl=600,
    )


def utilisation_by_sector():
    return conn.query(
        """
        SELECT SECTOR, DEMAND_TIER,
               (SUM(ON_LOAN_QTY) / NULLIF(SUM(LENDABLE_QTY), 0))::FLOAT AS UTILISATION_RATE
        FROM SECLENDING.DESK.V_UTILISATION
        GROUP BY SECTOR, DEMAND_TIER
        """,
        ttl=600,
    )


# ============================================================================
# Desk Ops (filtered by the user: bind parameters only)
# ============================================================================
def filter_options():
    """Small dimension lists for the filter widgets."""
    return conn.query(
        """
        SELECT 'BORROWER' AS KIND, BORROWER_NAME AS VALUE FROM SECLENDING.DESK.DIM_BORROWER
        UNION SELECT 'SECTOR', SECTOR FROM SECLENDING.DESK.DIM_SECURITY
        UNION SELECT 'TIER', DEMAND_TIER FROM SECLENDING.DESK.DIM_SECURITY
        ORDER BY KIND, VALUE
        """,
        ttl=3600,
    )


@st.cache_data(ttl=600)
def ops_kpis(borrowers, sectors, tiers):
    clause, params = _filters(borrowers, sectors, tiers)
    sql = f"""
        WITH open_loans AS (
            SELECT l.LOAN_VALUE
            FROM SECLENDING.DESK.FACT_LOAN l
            JOIN SECLENDING.DESK.DIM_SECURITY s ON s.SECURITY_ID = l.SECURITY_ID
            JOIN SECLENDING.DESK.DIM_BORROWER b ON b.BORROWER_ID = l.BORROWER_ID
            WHERE l.STATUS = 'OPEN' {clause}
        ),
        fees_30d AS (
            SELECT f.DAILY_FEE
            FROM SECLENDING.DESK.V_DAILY_FEES f
            JOIN SECLENDING.DESK.DIM_SECURITY s ON s.SECURITY_ID = f.SECURITY_ID
            JOIN SECLENDING.DESK.DIM_BORROWER b ON b.BORROWER_ID = f.BORROWER_ID
            WHERE f.DATE_KEY >= DATEADD(day, -29, {AS_OF}) {clause}
        )
        SELECT
            (SELECT COUNT(*) FROM open_loans)                 AS OPEN_LOANS,
            (SELECT SUM(LOAN_VALUE) FROM open_loans)::FLOAT   AS ON_LOAN_VALUE,
            (SELECT SUM(DAILY_FEE) FROM fees_30d)::FLOAT      AS REVENUE_30D
    """
    return _run(sql, params + params).iloc[0]   # the clause appears twice


@st.cache_data(ttl=600)
def loans_below_min(borrowers, sectors, tiers):
    """Open loans below 102% coverage (docs/data-model.md), largest shortfall first,
    with the latest action already logged against each loan."""
    clause, params = _filters(borrowers, sectors, tiers)
    sql = f"""
        WITH last_action AS (
            SELECT LOAN_ID, ACTION, REQUESTED_AT
            FROM SECLENDING.DESK.RECALL_LOG
            QUALIFY ROW_NUMBER() OVER (PARTITION BY LOAN_ID ORDER BY REQUESTED_AT DESC) = 1
        )
        SELECT
            l.LOAN_ID,
            b.BORROWER_NAME,
            s.TICKER,
            s.SECTOR,
            s.DEMAND_TIER,
            l.LOAN_VALUE::FLOAT                              AS LOAN_VALUE,
            l.COLLATERAL_VALUE::FLOAT                        AS COLLATERAL_VALUE,
            (l.COLLATERAL_VALUE / NULLIF(l.LOAN_VALUE, 0))::FLOAT AS COVERAGE_RATIO,
            (1.02 * l.LOAN_VALUE - l.COLLATERAL_VALUE)::FLOAT AS SHORTFALL,
            a.ACTION                                         AS LAST_ACTION,
            a.REQUESTED_AT                                   AS LAST_ACTION_AT
        FROM SECLENDING.DESK.FACT_LOAN l
        JOIN SECLENDING.DESK.DIM_SECURITY s ON s.SECURITY_ID = l.SECURITY_ID
        JOIN SECLENDING.DESK.DIM_BORROWER b ON b.BORROWER_ID = l.BORROWER_ID
        LEFT JOIN last_action a             ON a.LOAN_ID = l.LOAN_ID
        WHERE l.STATUS = 'OPEN'
          AND l.COLLATERAL_VALUE / NULLIF(l.LOAN_VALUE, 0) < 1.02   -- same test as V_BORROWER_RISK
          {clause}
        ORDER BY SHORTFALL DESC
    """
    return _run(sql, params)


def recent_actions(limit=50):
    """Not cached: a new action must show up straight away."""
    return _run(
        """
        SELECT r.REQUESTED_AT, r.LOAN_ID, b.BORROWER_NAME, s.TICKER,
               r.ACTION, r.REASON, r.REQUESTED_BY
        FROM SECLENDING.DESK.RECALL_LOG r
        LEFT JOIN SECLENDING.DESK.FACT_LOAN l    ON l.LOAN_ID = r.LOAN_ID
        LEFT JOIN SECLENDING.DESK.DIM_SECURITY s ON s.SECURITY_ID = l.SECURITY_ID
        LEFT JOIN SECLENDING.DESK.DIM_BORROWER b ON b.BORROWER_ID = l.BORROWER_ID
        ORDER BY r.REQUESTED_AT DESC
        LIMIT ?
        """,
        [int(limit)],
    )


def log_action(loan_id, action, reason):
    """Write one action to RECALL_LOG. REQUESTED_BY and REQUESTED_AT come from
    column defaults (CURRENT_USER(), CURRENT_TIMESTAMP()), so they can't be spoofed."""
    conn.session().sql(
        "INSERT INTO SECLENDING.DESK.RECALL_LOG (LOAN_ID, ACTION, REASON) VALUES (?, ?, ?)",
        params=[int(loan_id), action, reason],
    ).collect()
    loans_below_min.clear()   # LAST_ACTION column changed


# ============================================================================
# Desk summary (Cortex)
# ============================================================================
CORTEX_MODEL = "mistral-large2"


def cortex_complete(prompt, model=CORTEX_MODEL):
    """Ask a Cortex LLM for text. Returns None when Cortex isn't available on the
    account (e.g. trial accounts), so the caller can fall back gracefully.
    The model name and prompt travel as bind parameters, like any other input."""
    from snowflake.snowpark.exceptions import SnowparkSQLException

    try:
        out = _run("SELECT AI_COMPLETE(?, ?) AS RESPONSE", [model, prompt])
        val = out.iloc[0, 0]
        if val is None or (isinstance(val, float) and val != val):   # NULL from the LLM
            return None
        return str(val).strip() or None
    except SnowparkSQLException:
        return None
