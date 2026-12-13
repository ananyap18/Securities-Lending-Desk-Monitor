"""Securities Lending Desk Monitor: Streamlit app (UI only; SQL is in queries.py).

Two tabs on one governed data layer (SECLENDING.DESK):
- Desk Overview: read-only management reporting (D-009, replaces Power BI).
- Desk Ops: find loans below 102% coverage and log recalls / margin calls.

Business rules live in docs/data-model.md and are implemented in the SQL views.
"""

import os

import altair as alt
import pandas as pd
import streamlit as st

import queries as q

st.set_page_config(page_title="SecLending Desk Monitor", layout="wide")

# Fixed colours on every chart: HOT = strong colour, GC = neutral grey, red only for risk.
TIER_COLOURS = alt.Scale(domain=["HOT", "GC"], range=["#1f77b4", "#9aa0a6"])
RISK_RED = "#d62728"
MIN_COVERAGE = 1.02  # display only (reference line); the SQL holds the rule itself
ACTIONS = ["MARGIN CALL", "RECALL"]
MAX_REASON = 500
# Public demo (Streamlit Community Cloud, D-014): no write-back UI, no usernames.
# The real control is the DESK_VIEWER role, which has no INSERT; this just keeps the UI honest.
def _read_only():
    flag = os.environ.get("DESK_READ_ONLY")
    if flag is None:
        try:
            flag = st.secrets.get("DESK_READ_ONLY")
        except Exception:   # no secrets file at all (e.g. Streamlit in Snowflake)
            flag = None
    return str(flag or "").strip().lower() in ("1", "true", "yes")


READ_ONLY = _read_only()


# ---- Formatting helpers: NULL-safe, so an empty filter never crashes a card ----
def money(x):
    """$1.2bn / $69.8m / $12.3k style for KPI cards; n/a for NULL."""
    if x is None or pd.isna(x):
        return "n/a"
    x = float(x)
    for div, unit in ((1e9, "bn"), (1e6, "m"), (1e3, "k")):
        if abs(x) >= div:
            return f"${x / div:,.1f}{unit}"
    return f"${x:,.0f}"


def pct(x, signed=False):
    if x is None or pd.isna(x):
        return "n/a"
    return f"{float(x):+.1%}" if signed else f"{float(x):.1%}"


def count(x):
    return "0" if x is None or pd.isna(x) else f"{int(x):,}"


def red_if_positive(styler, column):
    """Shortfall in red. Styler.map is pandas >= 2.1; older runtimes only have applymap."""
    apply = getattr(styler, "map", None) or styler.applymap
    return apply(lambda v: f"color: {RISK_RED}" if pd.notna(v) and v > 0 else "", subset=[column])


# ============================================================================
# Desk summary: Cortex LLM commentary, with a rule-based fallback
# ============================================================================
def summary_facts(k, risk, util):
    """The only figures the summary may use, all taken from the views."""
    gaps = risk[risk["COLLATERAL_SHORTFALL"] > 0].sort_values("COLLATERAL_SHORTFALL", ascending=False)
    hot_df = (util[util["DEMAND_TIER"] == "HOT"].dropna(subset=["UTILISATION_RATE"])
              .sort_values("UTILISATION_RATE", ascending=False))
    top_borrower = gaps.iloc[0] if not gaps.empty else None
    hot = hot_df.iloc[0] if not hot_df.empty else None
    mom = k["MOM_LAST_FULL_MONTH"]
    return {
        "as_of": f"{k['AS_OF_DATE']:%d %b %Y}",
        "revenue_12m": money(k["TOTAL_REVENUE"]),
        "revenue_mtd": money(k["REVENUE_MTD"]),
        "last_full_month": str(k["LAST_FULL_MONTH"]),
        "mom": None if pd.isna(mom) else float(mom),
        "utilisation": pct(k["UTILISATION_RATE"]),
        "top_hot_sector": None if hot is None else str(hot["SECTOR"]),
        "top_hot_sector_util": None if hot is None else pct(hot["UTILISATION_RATE"]),
        "loans_below_min": count(k["LOANS_BELOW_MIN"]),
        "shortfall": money(k["COLLATERAL_SHORTFALL"]),
        "top_borrower": None if top_borrower is None else str(top_borrower["BORROWER_NAME"]),
        "top_borrower_shortfall": None if top_borrower is None else money(top_borrower["COLLATERAL_SHORTFALL"]),
    }


def rule_based_summary(f):
    """Deterministic 3-sentence commentary from the same facts."""
    mom = f["mom"]
    if mom is None:
        trend = "has no prior month to compare with"
    elif abs(mom) < 0.01:
        trend = f"was broadly flat ({mom:+.1%}) on the month before"
    else:
        trend = f"was {'up' if mom > 0 else 'down'} {abs(mom):.1%} on the month before"
    demand = f"Overall utilisation is {f['utilisation']}"
    if f["top_hot_sector"]:
        demand += f"; the most utilised HOT names are in {f['top_hot_sector']}, at {f['top_hot_sector_util']}"
    if f["top_borrower"]:
        risk = (f"{f['loans_below_min']} open loans sit below the 102% minimum, a {f['shortfall']} collateral shortfall, "
                f"and {f['top_borrower']} has the largest gap at {f['top_borrower_shortfall']}, so margin calls there come first.")
    else:
        risk = "No open loans are below the 102% minimum, so no margin calls are needed."
    return (
        f"The desk earned {f['revenue_12m']} in fees over the last 12 months; "
        f"{f['last_full_month']} revenue {trend}, and {f['revenue_mtd']} has accrued so far this month. "
        f"{demand}. {risk}"
    )


@st.cache_data(ttl=3600, show_spinner=False)
def desk_summary(facts):
    """Returns (text, source). Cached per set of facts, so repeat clicks cost nothing."""
    lines = "\n".join(f"- {k}: {v}" for k, v in facts.items())
    prompt = (
        "You are writing a daily note for the head of a securities lending desk. "
        "Write exactly 3 sentences: revenue trend, where demand is, and collateral risk with the first action to take. "
        "Use only the figures below, exactly as written. Do not invent or recalculate numbers.\n"
        f"{lines}"
    )
    text = q.cortex_complete(prompt)
    if text:
        return text, f"Snowflake Cortex ({q.CORTEX_MODEL})"
    return rule_based_summary(facts), "rule-based (Cortex LLM functions aren't available on this account)"


def render_summary(k):
    if st.button("Generate desk summary", type="primary"):
        with st.spinner("Writing the summary..."):
            facts = summary_facts(k, q.borrower_risk(), q.utilisation_by_sector())
            st.session_state["desk_summary"] = desk_summary(facts)   # survives reruns (e.g. Ops filters)
    if "desk_summary" in st.session_state:
        text, source = st.session_state["desk_summary"]
        st.info(text.replace("$", r"\$"))   # unescaped $...$ pairs render as LaTeX
        st.caption(f"Source: {source}. Figures come from the views on this page.")


# ============================================================================
# Desk Overview
# ============================================================================
def render_overview():
    k = q.overview_kpis()
    as_of = f"{k['AS_OF_DATE']:%d %b %Y}"
    st.caption(f"Data as of {as_of}. All data is synthetic.")
    render_summary(k)

    # --- How is the desk earning? -------------------------------------------
    st.subheader("How is the desk earning?")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total revenue (12 months)", money(k["TOTAL_REVENUE"]))
    c2.metric("Revenue month to date", money(k["REVENUE_MTD"]))
    c3.metric(
        f"MoM change, {k['LAST_FULL_MONTH']}",
        pct(k["MOM_LAST_FULL_MONTH"], signed=True),
        help="Latest complete month vs the month before. The current month is partial, so it isn't used.",
    )
    c4.metric("Utilisation", pct(k["UTILISATION_RATE"]),
              help=f"Quantity on loan / lendable quantity, open loans as of {as_of}.")

    left, right = st.columns([3, 2])
    left.altair_chart(
        alt.Chart(q.monthly_by_tier(), title="Monthly fee revenue by demand tier")
        .mark_bar()
        .encode(
            x=alt.X("YEAR_MONTH:O", title=None),
            y=alt.Y("FEE_REVENUE:Q", title="Fee revenue", axis=alt.Axis(format="$~s")),
            color=alt.Color("DEMAND_TIER:N", title="Tier", scale=TIER_COLOURS),
            order=alt.Order("DEMAND_TIER:N", sort="descending"),
            tooltip=["YEAR_MONTH", "DEMAND_TIER", alt.Tooltip("FEE_REVENUE:Q", format="$,.0f")],
        ),
        use_container_width=True,
    )
    left.caption(
        "The first and current months are partial. Dec–Feb is the loan book building up, "
        "not real growth (see docs/data-model.md)."
    )
    right.altair_chart(
        alt.Chart(q.revenue_by_sector(), title="Fee revenue by sector")
        .mark_bar()
        .encode(
            y=alt.Y("SECTOR:N", title=None, sort="-x"),
            x=alt.X("sum(FEE_REVENUE):Q", title="Fee revenue", axis=alt.Axis(format="$~s")),
            color=alt.Color("DEMAND_TIER:N", title="Tier", scale=TIER_COLOURS),
            order=alt.Order("DEMAND_TIER:N", sort="descending"),
            tooltip=["SECTOR", "DEMAND_TIER", alt.Tooltip("FEE_REVENUE:Q", format="$,.0f")],
        ),
        use_container_width=True,
    )

    # --- Who owes us collateral? --------------------------------------------
    st.divider()
    st.subheader("Who owes us collateral?")
    st.caption(f"Open loans as of {as_of}. Minimum coverage is 102% (red dashed line).")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Open exposure", money(k["OPEN_EXPOSURE"]))
    c2.metric("Coverage", pct(k["COVERAGE_RATIO"]))
    c3.metric("Loans below 102%", count(k["LOANS_BELOW_MIN"]))
    c4.metric("Collateral shortfall", money(k["COLLATERAL_SHORTFALL"]),
              help="Sum of 1.02 × loan value − collateral over loans below minimum: the margin-call amount.")

    risk = q.borrower_risk()
    left, right = st.columns([2, 3])
    # Dot plot, not bars: coverage sits in a narrow band above 100%, and bars
    # on an axis that doesn't start at 0 would exaggerate the differences.
    dots = (
        alt.Chart(risk, title="Coverage by borrower")
        .mark_circle(size=120, color="#1f77b4", opacity=1)
        .encode(
            y=alt.Y("BORROWER_NAME:N", title=None, sort="x"),
            x=alt.X("COVERAGE_RATIO:Q", title="Coverage", axis=alt.Axis(format="%"),
                    scale=alt.Scale(zero=False, padding=20)),
            tooltip=["BORROWER_NAME", alt.Tooltip("COVERAGE_RATIO:Q", format=".2%")],
        )
    )
    rule = alt.Chart(pd.DataFrame({"MIN": [MIN_COVERAGE]})).mark_rule(
        color=RISK_RED, strokeDash=[4, 4]
    ).encode(x="MIN:Q")
    left.altair_chart(dots + rule, use_container_width=True)

    styled = risk.style.format(
        {
            "OPEN_EXPOSURE": "${:,.0f}",
            "COLLATERAL_VALUE": "${:,.0f}",
            "COVERAGE_RATIO": "{:.2%}",
            "COLLATERAL_SHORTFALL": "${:,.0f}",
        },
        na_rep="n/a",
    )
    right.dataframe(
        red_if_positive(styled, "COLLATERAL_SHORTFALL"),
        hide_index=True,
        use_container_width=True,
        column_config={
            "BORROWER_NAME": "Borrower",
            "CREDIT_RATING": "Rating",
            "REGION": "Region",
            "OPEN_LOANS": "Open loans",
            "OPEN_EXPOSURE": "Exposure",
            "COLLATERAL_VALUE": "Collateral",
            "COVERAGE_RATIO": "Coverage",
            "LOANS_BELOW_MIN": "Below 102%",
            "COLLATERAL_SHORTFALL": "Shortfall",
        },
    )

    # --- Where is the demand? -----------------------------------------------
    st.divider()
    st.subheader("Where is the demand?")
    left, right = st.columns([3, 2])
    left.altair_chart(
        alt.Chart(q.utilisation_by_sector(), title=f"Utilisation by sector and tier (open loans, {as_of})")
        .mark_bar()
        .encode(
            x=alt.X("SECTOR:N", title=None),
            xOffset="DEMAND_TIER:N",
            y=alt.Y("UTILISATION_RATE:Q", title="Utilisation", axis=alt.Axis(format="%")),
            color=alt.Color("DEMAND_TIER:N", title="Tier", scale=TIER_COLOURS),
            tooltip=["SECTOR", "DEMAND_TIER", alt.Tooltip("UTILISATION_RATE:Q", format=".1%")],
        ),
        use_container_width=True,
    )
    right.markdown(f"**Top 5 earners per sector, 30 days to {as_of}**")
    right.dataframe(
        q.top_earners().style.format({"FEE_REVENUE_30D": "${:,.0f}"}, na_rep="n/a"),
        hide_index=True,
        use_container_width=True,
        height=300,
        column_config={
            "SECTOR": "Sector",
            "SECTOR_RANK": "Rank",
            "TICKER": "Ticker",
            "DEMAND_TIER": "Tier",
            "FEE_REVENUE_30D": "30-day revenue",
        },
    )


# ============================================================================
# Desk Ops
# ============================================================================
def render_ops():
    flash = st.session_state.pop("flash", None)
    if flash:
        st.success(flash)

    # Filters sit in the tab, not the sidebar: the sidebar is shared by both
    # tabs, and the Overview is deliberately the whole, unfiltered desk.
    opts = q.filter_options()
    values = lambda kind: opts.loc[opts["KIND"] == kind, "VALUE"].tolist()
    f1, f2, f3 = st.columns(3)
    borrowers = f1.multiselect("Borrower", values("BORROWER"), placeholder="All borrowers")
    sectors = f2.multiselect("Sector", values("SECTOR"), placeholder="All sectors")
    tiers = f3.multiselect("Demand tier", values("TIER"), placeholder="All tiers")
    # Tuples, so the cached query functions can hash them
    chosen = (tuple(sorted(borrowers)), tuple(sorted(sectors)), tuple(sorted(tiers)))

    k = q.ops_kpis(*chosen)
    c1, c2, c3 = st.columns(3)
    c1.metric("Open loans", count(k["OPEN_LOANS"]))
    c2.metric("On-loan value", money(k["ON_LOAN_VALUE"]))
    c3.metric("Revenue, last 30 days", money(k["REVENUE_30D"]))

    # --- Loans below minimum coverage ---------------------------------------
    st.subheader("Loans below 102% coverage")
    below = q.loans_below_min(*chosen)
    if below.empty:
        st.info("No open loans below 102% coverage for these filters.")
    else:
        st.caption(f"{len(below):,} loans, total shortfall {money(below['SHORTFALL'].sum())}. "
                   "Largest shortfall first.")
        st.dataframe(
            red_if_positive(
                below.style.format(
                    {
                        "LOAN_VALUE": "${:,.0f}",
                        "COLLATERAL_VALUE": "${:,.0f}",
                        "COVERAGE_RATIO": "{:.2%}",
                        "SHORTFALL": "${:,.0f}",
                        "LAST_ACTION_AT": lambda t: "" if pd.isna(t) else f"{t:%d %b %H:%M}",
                    },
                    na_rep="",
                ),
                "SHORTFALL",
            ),
            hide_index=True,
            use_container_width=True,
            height=320,
            column_config={
                "LOAN_ID": "Loan",
                "BORROWER_NAME": "Borrower",
                "TICKER": "Ticker",
                "SECTOR": "Sector",
                "DEMAND_TIER": "Tier",
                "LOAN_VALUE": "Loan value",
                "COLLATERAL_VALUE": "Collateral",
                "COVERAGE_RATIO": "Coverage",
                "SHORTFALL": "Shortfall",
                "LAST_ACTION": "Last action",
                "LAST_ACTION_AT": "Logged at",
            },
        )

        # --- Action form ------------------------------------------------------
        st.subheader("Log an action")
        if READ_ONLY:
            st.info("Read-only public demo. In the desk's own deployment this form logs a margin call "
                    "or recall to RECALL_LOG; this copy's database role can only read.")
    if not below.empty and not READ_ONLY:
        labels = {
            int(r.LOAN_ID): f"{r.LOAN_ID} · {r.BORROWER_NAME} · {r.TICKER} · shortfall {money(r.SHORTFALL)}"
            for r in below.itertuples()
        }
        with st.form("action_form", clear_on_submit=True):
            loan_id = st.selectbox("Loan", list(labels), format_func=labels.get)
            action = st.radio("Action", ACTIONS, horizontal=True,
                              help="MARGIN CALL asks for more collateral. RECALL asks for the securities back.")
            reason = st.text_area("Reason", max_chars=MAX_REASON,
                                  placeholder="e.g. Coverage below 102% after price move")
            submitted = st.form_submit_button("Log action", type="primary")

        if submitted:
            reason = (reason or "").strip()
            # Validate in Python before anything touches the database
            if not reason:
                st.error("Enter a reason before logging the action.")
            elif len(reason) > MAX_REASON:   # max_chars is only enforced in the browser
                st.error(f"Keep the reason under {MAX_REASON} characters.")
            elif loan_id not in labels or action not in ACTIONS:
                st.error("Pick a loan and an action from the lists.")
            else:
                q.log_action(loan_id, action, reason)
                # Rerun so the below-minimum table shows the new "last action";
                # the message is carried across the rerun in session state.
                st.session_state["flash"] = f"Logged {action} for loan {loan_id}."
                st.rerun()

    # --- Recent actions -----------------------------------------------------
    st.subheader("Recent actions")
    log = q.recent_actions()
    if READ_ONLY:
        log = log.drop(columns=["REQUESTED_BY"])   # don't publish Snowflake usernames
    if log.empty:
        st.info("No actions logged yet.")
    else:
        st.dataframe(
            log,
            hide_index=True,
            use_container_width=True,
            column_config={
                "REQUESTED_AT": st.column_config.DatetimeColumn("Logged at", format="D MMM YYYY, HH:mm"),
                "LOAN_ID": "Loan",
                "BORROWER_NAME": "Borrower",
                "TICKER": "Ticker",
                "ACTION": "Action",
                "REASON": "Reason",
                "REQUESTED_BY": "By",
            },
        )


st.title("Securities Lending Desk Monitor")
if READ_ONLY:
    st.caption("Public read-only demo on synthetic data. Source: "
               "[github.com/ananyap18/Securities-Lending-Desk-Monitor](https://github.com/ananyap18/Securities-Lending-Desk-Monitor)")
overview_tab, ops_tab = st.tabs(["Desk Overview", "Desk Ops"])
with overview_tab:
    render_overview()
with ops_tab:
    render_ops()
