-- =====================================================================
-- 01_views.sql: reporting views on SECLENDING.DESK
-- Business rules and column lists: docs/data-model.md
-- Tests: sql/99_checks.sql (each check returns NO rows when the view is right)
--
-- Workflow per view: write it, run it, run its checks, then ask sql-reviewer.
-- =====================================================================

USE SCHEMA SECLENDING.DESK;

-- ---------------------------------------------------------------------
-- V_DAILY_FEES
-- Grain:   one row per loan per day the loan accrues
-- Columns: DATE_KEY, LOAN_ID, SECURITY_ID, BORROWER_ID, LOAN_VALUE, FEE_BPS, DAILY_FEE
-- Rules:   accrues where START_DATE <= DATE_KEY < END_DATE (DIM_DATE stops at today)
--          DAILY_FEE = LOAN_VALUE * FEE_BPS / 10000 / 360
-- Checks:  C1, C2, C3 (run on the same day as 00_setup.sql: DIM_DATE ends at that day)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW V_DAILY_FEES AS
WITH loans AS (
    SELECT LOAN_ID, SECURITY_ID, BORROWER_ID, START_DATE, END_DATE, LOAN_VALUE, FEE_BPS
    FROM FACT_LOAN
),
accrual_days AS (
    -- Date spine: one row per day in [START_DATE, END_DATE).
    -- DIM_DATE ends at today, so open loans stop accruing at today.
    SELECT
        d.DATE_KEY,
        l.LOAN_ID,
        l.SECURITY_ID,
        l.BORROWER_ID,
        l.LOAN_VALUE,
        l.FEE_BPS
    FROM loans l
    INNER JOIN DIM_DATE d   -- every loan has >= 1 day inside DIM_DATE
      ON d.DATE_KEY >= l.START_DATE
     AND d.DATE_KEY <  l.END_DATE
)
SELECT
    DATE_KEY,
    LOAN_ID,
    SECURITY_ID,
    BORROWER_ID,
    LOAN_VALUE,
    FEE_BPS,
    LOAN_VALUE * FEE_BPS / 10000 / 360 AS DAILY_FEE   -- ACT/360, not rounded (sums stay exact)
FROM accrual_days;


-- ---------------------------------------------------------------------
-- V_UTILISATION
-- Grain:   one row per security, all 200 (zero if nothing is on loan)
-- Columns: SECURITY_ID, TICKER, SECTOR, DEMAND_TIER, LENDABLE_QTY,
--          ON_LOAN_QTY, UTILISATION_RATE
-- Rules:   open loans only; UTILISATION_RATE is a fraction
-- Checks:  C4, C5, C6 (STATUS is set when 00_setup.sql runs; run checks the same day)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW V_UTILISATION AS
WITH open_qty AS (
    -- Filter to open loans first, then aggregate to the security grain
    SELECT
        SECURITY_ID,
        SUM(QUANTITY) AS ON_LOAN_QTY
    FROM FACT_LOAN
    WHERE STATUS = 'OPEN'
    GROUP BY SECURITY_ID
)
SELECT
    s.SECURITY_ID,
    s.TICKER,
    s.SECTOR,
    s.DEMAND_TIER,
    s.LENDABLE_QTY,
    COALESCE(o.ON_LOAN_QTY, 0)                               AS ON_LOAN_QTY,       -- 0, not NULL: nothing on loan
    COALESCE(o.ON_LOAN_QTY, 0) / NULLIF(s.LENDABLE_QTY, 0)   AS UTILISATION_RATE   -- fraction (D-005)
FROM DIM_SECURITY s
LEFT JOIN open_qty o   -- LEFT: keep all 200 securities
  ON o.SECURITY_ID = s.SECURITY_ID;


-- ---------------------------------------------------------------------
-- V_BORROWER_RISK
-- Grain:   one row per borrower
-- Columns: BORROWER_ID, BORROWER_NAME, CREDIT_RATING, REGION, OPEN_LOANS,
--          OPEN_EXPOSURE, COLLATERAL_VALUE, COVERAGE_RATIO,
--          LOANS_BELOW_MIN, COLLATERAL_SHORTFALL
-- Rules:   open loans only; a loan is below minimum if coverage < 1.02;
--          shortfall = 1.02 * LOAN_VALUE - COLLATERAL_VALUE for those loans
--          (0, not NULL, for a borrower with no loans below minimum)
-- Checks:  C7, C8 (STATUS is set when 00_setup.sql runs; run checks the same day)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW V_BORROWER_RISK AS
WITH open_loans AS (
    -- Filter first; flag each loan against the 102% minimum (docs/data-model.md)
    SELECT
        BORROWER_ID,
        LOAN_VALUE,
        COLLATERAL_VALUE,
        COLLATERAL_VALUE / LOAN_VALUE < 1.02 AS IS_BELOW_MIN
    FROM FACT_LOAN
    WHERE STATUS = 'OPEN'
),
borrower_totals AS (
    -- Conditional aggregation: totals and below-minimum figures in one pass
    SELECT
        BORROWER_ID,
        COUNT(*)                                                     AS OPEN_LOANS,
        SUM(LOAN_VALUE)                                              AS OPEN_EXPOSURE,
        SUM(COLLATERAL_VALUE)                                        AS COLLATERAL_VALUE,
        COUNT_IF(IS_BELOW_MIN)                                       AS LOANS_BELOW_MIN,
        SUM(IFF(IS_BELOW_MIN, 1.02 * LOAN_VALUE - COLLATERAL_VALUE, 0)) AS COLLATERAL_SHORTFALL
    FROM open_loans
    GROUP BY BORROWER_ID
)
SELECT
    b.BORROWER_ID,
    b.BORROWER_NAME,
    b.CREDIT_RATING,
    b.REGION,
    COALESCE(t.OPEN_LOANS, 0)                                   AS OPEN_LOANS,
    COALESCE(t.OPEN_EXPOSURE, 0)                                AS OPEN_EXPOSURE,
    COALESCE(t.COLLATERAL_VALUE, 0)                             AS COLLATERAL_VALUE,
    t.COLLATERAL_VALUE / NULLIF(t.OPEN_EXPOSURE, 0)             AS COVERAGE_RATIO,   -- aggregate: sum/sum, fraction; NULL if no exposure
    COALESCE(t.LOANS_BELOW_MIN, 0)                              AS LOANS_BELOW_MIN,
    COALESCE(t.COLLATERAL_SHORTFALL, 0)                         AS COLLATERAL_SHORTFALL   -- 0, not NULL
FROM DIM_BORROWER b
LEFT JOIN borrower_totals t   -- LEFT: keep all 12 borrowers
  ON t.BORROWER_ID = b.BORROWER_ID;


-- ---------------------------------------------------------------------
-- V_TOP_EARNERS
-- Grain:   one row per security, top 5 per sector by last 30 days' revenue
-- Columns: SECTOR, SECURITY_ID, TICKER, DEMAND_TIER, FEE_REVENUE_30D, SECTOR_RANK
-- Rules:   last 30 days = DATE_KEY >= today - 29; RANK() within SECTOR; QUALIFY
-- Checks:  C9, C10
-- ---------------------------------------------------------------------
-- TODO: CREATE OR REPLACE VIEW V_TOP_EARNERS AS ...


-- ---------------------------------------------------------------------
-- V_MONTHLY_REVENUE
-- Grain:   one row per calendar month (YEAR_MONTH)
-- Columns: YEAR_MONTH, FEE_REVENUE, PREV_MONTH_REVENUE, MOM_CHANGE_RATE
-- Rules:   LAG() over YEAR_MONTH; MOM_CHANGE_RATE is NULL for the first month
--          (first and current months are partial; see docs/data-model.md)
-- Checks:  C11, C12
-- ---------------------------------------------------------------------
-- TODO: CREATE OR REPLACE VIEW V_MONTHLY_REVENUE AS ...
