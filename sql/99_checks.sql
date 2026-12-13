-- =====================================================================
-- 99_checks.sql: tests for the reporting views
-- Every check returns NO ROWS when the view is correct.
-- Any row that comes back is a failure and shows the evidence.
-- Run the checks for a view right after creating it (see 01_views.sql).
-- =====================================================================

USE SCHEMA SECLENDING.DESK;

-- =========================== V_DAILY_FEES ============================

-- C1  Grain: one row per loan per day
SELECT LOAN_ID, DATE_KEY, COUNT(*) AS N
FROM V_DAILY_FEES
GROUP BY LOAN_ID, DATE_KEY
HAVING COUNT(*) > 1;

-- C2  Total fees reconcile to the loan-level expectation (within 0.01%)
WITH expected AS (
    SELECT SUM(LOAN_VALUE * FEE_BPS / 10000 / 360
               * DATEDIFF(day, START_DATE,
                          LEAST(END_DATE, DATEADD(day, 1, CURRENT_DATE())))) AS FEES
    FROM FACT_LOAN
),
actual AS (
    SELECT SUM(DAILY_FEE) AS FEES FROM V_DAILY_FEES
)
SELECT e.FEES AS EXPECTED_FEES, a.FEES AS ACTUAL_FEES
FROM expected e CROSS JOIN actual a
WHERE a.FEES IS NULL OR ABS(e.FEES - a.FEES) > 0.0001 * e.FEES;

-- C3  Every row sits inside its loan's accrual window and has a positive fee
SELECT f.LOAN_ID, f.DATE_KEY, l.START_DATE, l.END_DATE, f.DAILY_FEE
FROM V_DAILY_FEES f
JOIN FACT_LOAN l ON l.LOAN_ID = f.LOAN_ID
WHERE f.DATE_KEY < l.START_DATE
   OR f.DATE_KEY >= l.END_DATE
   OR f.DATE_KEY > CURRENT_DATE()
   OR f.DAILY_FEE IS NULL
   OR f.DAILY_FEE <= 0
LIMIT 100;

-- =========================== V_UTILISATION ===========================

-- C4  Every security appears exactly once
SELECT COUNT(*) AS N, COUNT(DISTINCT SECURITY_ID) AS N_DISTINCT
FROM V_UTILISATION
HAVING COUNT(*) <> 200 OR COUNT(DISTINCT SECURITY_ID) <> 200;

-- C5  Quantity on loan reconciles to open loans in FACT_LOAN
SELECT u.QTY AS VIEW_QTY, f.QTY AS FACT_QTY
FROM (SELECT SUM(ON_LOAN_QTY) AS QTY FROM V_UTILISATION) u
CROSS JOIN (SELECT SUM(QUANTITY) AS QTY FROM FACT_LOAN WHERE STATUS = 'OPEN') f
WHERE u.QTY IS DISTINCT FROM f.QTY;

-- C6  Utilisation is a fraction between 0 and 1, never NULL
--     (If a few rows exceed 1, the synthetic data over-lent that name.
--      Decide whether to cap or flag it, and log it in docs/decisions.md.)
SELECT SECURITY_ID, TICKER, ON_LOAN_QTY, LENDABLE_QTY, UTILISATION_RATE
FROM V_UTILISATION
WHERE UTILISATION_RATE IS NULL
   OR UTILISATION_RATE < 0
   OR UTILISATION_RATE > 1;

-- ========================== V_BORROWER_RISK ==========================

-- C7  Exposure and below-minimum counts reconcile to FACT_LOAN
WITH v AS (
    SELECT SUM(OPEN_EXPOSURE) AS EXPOSURE, SUM(LOANS_BELOW_MIN) AS BELOW_MIN
    FROM V_BORROWER_RISK
),
f AS (
    SELECT SUM(LOAN_VALUE) AS EXPOSURE,
           COUNT_IF(COLLATERAL_VALUE / LOAN_VALUE < 1.02) AS BELOW_MIN
    FROM FACT_LOAN
    WHERE STATUS = 'OPEN'
)
SELECT v.EXPOSURE AS VIEW_EXPOSURE, f.EXPOSURE AS FACT_EXPOSURE,
       v.BELOW_MIN AS VIEW_BELOW_MIN, f.BELOW_MIN AS FACT_BELOW_MIN
FROM v CROSS JOIN f
WHERE v.EXPOSURE IS NULL
   OR ABS(v.EXPOSURE - f.EXPOSURE) > 1
   OR v.BELOW_MIN <> f.BELOW_MIN;

-- C8  Collateral shortfall reconciles and is never negative
WITH v AS (
    SELECT SUM(COLLATERAL_SHORTFALL) AS SHORTFALL,
           MIN(COLLATERAL_SHORTFALL) AS MIN_SHORTFALL
    FROM V_BORROWER_RISK
),
f AS (
    SELECT SUM(1.02 * LOAN_VALUE - COLLATERAL_VALUE) AS SHORTFALL
    FROM FACT_LOAN
    WHERE STATUS = 'OPEN'
      AND COLLATERAL_VALUE / LOAN_VALUE < 1.02
)
SELECT v.SHORTFALL AS VIEW_SHORTFALL, f.SHORTFALL AS FACT_SHORTFALL, v.MIN_SHORTFALL
FROM v CROSS JOIN f
WHERE v.SHORTFALL IS NULL
   OR ABS(v.SHORTFALL - f.SHORTFALL) > 1
   OR v.MIN_SHORTFALL < 0;

-- =========================== V_TOP_EARNERS ===========================

-- C9  All 8 sectors present, at most 5 rows each, ranks start at 1
SELECT 'sector count' AS PROBLEM, COUNT(DISTINCT SECTOR) AS VALUE
FROM V_TOP_EARNERS
HAVING COUNT(DISTINCT SECTOR) <> 8
UNION ALL
SELECT 'more than 5 rows in ' || SECTOR, COUNT(*)
FROM V_TOP_EARNERS
GROUP BY SECTOR
HAVING COUNT(*) > 5
UNION ALL
SELECT 'rank does not start at 1 in ' || SECTOR, MIN(SECTOR_RANK)
FROM V_TOP_EARNERS
GROUP BY SECTOR
HAVING MIN(SECTOR_RANK) <> 1;

-- C10 FEE_REVENUE_30D matches a fresh calculation from V_DAILY_FEES
WITH recalc AS (
    SELECT SECURITY_ID, SUM(DAILY_FEE) AS REV
    FROM V_DAILY_FEES
    WHERE DATE_KEY >= (SELECT DATEADD(day, -29, MAX(DATE_KEY)) FROM DIM_DATE)   -- as-of date (D-010)
    GROUP BY SECURITY_ID
)
SELECT t.SECTOR, t.TICKER, t.FEE_REVENUE_30D, r.REV AS RECALC_REVENUE
FROM V_TOP_EARNERS t
LEFT JOIN recalc r ON r.SECURITY_ID = t.SECURITY_ID
WHERE r.REV IS NULL
   OR ABS(t.FEE_REVENUE_30D - r.REV) > 0.01;

-- ========================= V_MONTHLY_REVENUE =========================

-- C11 Monthly revenue reconciles to daily fees and covers every calendar month
WITH v AS (SELECT SUM(FEE_REVENUE) AS REV, COUNT(*) AS MONTHS FROM V_MONTHLY_REVENUE),
     d AS (SELECT SUM(DAILY_FEE) AS REV FROM V_DAILY_FEES),
     m AS (SELECT COUNT(DISTINCT YEAR_MONTH) AS MONTHS FROM DIM_DATE)
SELECT v.REV AS VIEW_REVENUE, d.REV AS DAILY_REVENUE,
       v.MONTHS AS VIEW_MONTHS, m.MONTHS AS CALENDAR_MONTHS
FROM v CROSS JOIN d CROSS JOIN m
WHERE v.REV IS NULL
   OR ABS(v.REV - d.REV) > 0.0001 * d.REV
   OR v.MONTHS <> m.MONTHS;

-- C12 Month-on-month change agrees with the revenue columns
SELECT YEAR_MONTH, FEE_REVENUE, PREV_MONTH_REVENUE, MOM_CHANGE_RATE
FROM V_MONTHLY_REVENUE
WHERE (PREV_MONTH_REVENUE IS NULL AND MOM_CHANGE_RATE IS NOT NULL)
   OR (PREV_MONTH_REVENUE IS NOT NULL
       AND ABS(MOM_CHANGE_RATE
               - (FEE_REVENUE - PREV_MONTH_REVENUE) / NULLIF(PREV_MONTH_REVENUE, 0)) > 0.0001);
