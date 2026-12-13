-- =====================================================================
-- 00_setup.sql: Securities Lending Desk Monitor, Snowflake setup
-- Creates a database with synthetic (fake) securities lending data.
-- All borrower names are fictional. Run the whole script in a worksheet.
-- If your warehouse is not called COMPUTE_WH, change the next line.
-- =====================================================================

USE WAREHOUSE COMPUTE_WH;

CREATE OR REPLACE DATABASE SECLENDING;
CREATE OR REPLACE SCHEMA SECLENDING.DESK;
USE SCHEMA SECLENDING.DESK;

-- ---------------------------------------------------------------------
-- 1. Securities: 200 names. IDs 1-30 are "HOT" (hard to borrow, high fees),
--    the rest are "GC" (general collateral, low fees).
--    HOT names get a larger lendable pool (4-8M) so heavy demand stays
--    under 100% utilisation: a lender can't lend more than it holds (D-006).
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE DIM_SECURITY AS
WITH ids AS (
    SELECT ROW_NUMBER() OVER (ORDER BY SEQ4()) AS ID
    FROM TABLE(GENERATOR(ROWCOUNT => 200))
)
SELECT
    ID                                                    AS SECURITY_ID,
    'SEC' || LPAD(ID::STRING, 4, '0')                     AS TICKER,
    DECODE(MOD(ID, 8),
        0, 'Technology', 1, 'Financials', 2, 'Healthcare', 3, 'Energy',
        4, 'Consumer',   5, 'Industrials', 6, 'Utilities', 7, 'Real Estate')
                                                          AS SECTOR,
    DECODE(UNIFORM(0, 5, RANDOM()),
        0, 'US', 1, 'UK', 2, 'DE', 3, 'JP', 4, 'IN', 5, 'FR')
                                                          AS COUNTRY,
    ROUND(UNIFORM(10::FLOAT, 500::FLOAT, RANDOM()), 2)    AS PRICE,
    IFF(ID <= 30,
        UNIFORM(4000000, 8000000, RANDOM()),
        UNIFORM(2000000, 6000000, RANDOM()))              AS LENDABLE_QTY,
    IFF(ID <= 30, 'HOT', 'GC')                            AS DEMAND_TIER
FROM ids;

-- ---------------------------------------------------------------------
-- 2. Borrowers: 12 fictional counterparties
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE DIM_BORROWER (
    BORROWER_ID    INT,
    BORROWER_NAME  STRING,
    CREDIT_RATING  STRING,
    REGION         STRING
);

INSERT INTO DIM_BORROWER VALUES
    (1,  'Northbridge Securities',   'AA',   'Americas'),
    (2,  'Harborline Capital',       'A',    'Americas'),
    (3,  'Crescent Prime Brokerage', 'AA-',  'EMEA'),
    (4,  'Silverfen Markets',        'A+',   'EMEA'),
    (5,  'Eastgate Financial',       'A',    'APAC'),
    (6,  'Redcliff Clearing',        'BBB+', 'Americas'),
    (7,  'Meridale Prime',           'AA',   'EMEA'),
    (8,  'Lotusbay Capital Markets', 'A-',   'APAC'),
    (9,  'Ironvale Securities',      'BBB',  'Americas'),
    (10, 'Summitwater Partners',     'A',    'EMEA'),
    (11, 'Kestrelmoor Trading',      'BBB+', 'APAC'),
    (12, 'Orionfield Prime',         'AA-',  'Americas');

-- ---------------------------------------------------------------------
-- 3. Calendar: last 365 days up to today (use as the Power BI date table)
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE DIM_DATE AS
WITH d AS (
    SELECT DATEADD(day,
                   ROW_NUMBER() OVER (ORDER BY SEQ4()) - 1,
                   DATEADD(day, -364, CURRENT_DATE())) AS DT
    FROM TABLE(GENERATOR(ROWCOUNT => 365))
)
SELECT
    DT                                   AS DATE_KEY,
    YEAR(DT)                             AS CAL_YEAR,
    MONTH(DT)                            AS CAL_MONTH,
    MONTHNAME(DT)                        AS MONTH_NAME,
    TO_CHAR(DT, 'YYYY-MM')               AS YEAR_MONTH,
    DAYOFWEEKISO(DT)                     AS DAY_OF_WEEK,
    IFF(DAYOFWEEKISO(DT) IN (6, 7), FALSE, TRUE) AS IS_WEEKDAY
FROM d;

-- ---------------------------------------------------------------------
-- 4. Loans: 20,000 loans over the last year.
--    40% of loans go to the 30 HOT names, so their utilisation is high.
--    Collateral is 100-110% of loan value, so some loans fall below the
--    usual 102% minimum and should be flagged.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE FACT_LOAN AS
WITH base AS (
    SELECT
        ROW_NUMBER() OVER (ORDER BY SEQ4())                       AS LOAN_ID,
        IFF(UNIFORM(1, 100, RANDOM()) <= 40,
            UNIFORM(1, 30, RANDOM()),
            UNIFORM(1, 200, RANDOM()))                            AS SECURITY_ID,
        UNIFORM(1, 12, RANDOM())                                  AS BORROWER_ID,
        DATEADD(day, -UNIFORM(0, 364, RANDOM()), CURRENT_DATE())  AS START_DATE,
        UNIFORM(1, 90, RANDOM())                                  AS TERM_DAYS,
        UNIFORM(5000, 100000, RANDOM())                           AS QUANTITY,
        DECODE(UNIFORM(0, 2, RANDOM()),
            0, 'Cash', 1, 'Govt Bonds', 2, 'Equities')            AS COLLATERAL_TYPE,
        UNIFORM(100::FLOAT, 110::FLOAT, RANDOM())                 AS COLLATERAL_PCT
    FROM TABLE(GENERATOR(ROWCOUNT => 20000))
)
SELECT
    b.LOAN_ID,
    b.SECURITY_ID,
    b.BORROWER_ID,
    b.START_DATE,
    DATEADD(day, b.TERM_DAYS, b.START_DATE)                       AS END_DATE,
    b.QUANTITY,
    ROUND(b.QUANTITY * s.PRICE, 2)                                AS LOAN_VALUE,
    IFF(s.DEMAND_TIER = 'HOT',
        UNIFORM(100, 800, RANDOM()),
        UNIFORM(5, 50, RANDOM()))                                 AS FEE_BPS,
    b.COLLATERAL_TYPE,
    ROUND(b.QUANTITY * s.PRICE * b.COLLATERAL_PCT / 100, 2)       AS COLLATERAL_VALUE,
    IFF(DATEADD(day, b.TERM_DAYS, b.START_DATE) > CURRENT_DATE(),
        'OPEN', 'RETURNED')                                       AS STATUS
FROM base b
JOIN DIM_SECURITY s
  ON s.SECURITY_ID = b.SECURITY_ID;

-- ---------------------------------------------------------------------
-- 5. Action log: the Streamlit app writes recalls / margin calls here
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE RECALL_LOG (
    RECALL_ID     INT AUTOINCREMENT,
    LOAN_ID       INT,
    ACTION        STRING,          -- 'RECALL' or 'MARGIN CALL'
    REASON        STRING,
    REQUESTED_BY  STRING        DEFAULT CURRENT_USER(),
    REQUESTED_AT  TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

-- ---------------------------------------------------------------------
-- 6. Sanity check: expect 200 / 12 / 365 / 20000, and roughly 2,500 open
--    (OPEN means END_DATE > today; see docs/data-model.md)
-- ---------------------------------------------------------------------
SELECT 'securities' AS ITEM, COUNT(*) AS N FROM DIM_SECURITY
UNION ALL SELECT 'borrowers',  COUNT(*) FROM DIM_BORROWER
UNION ALL SELECT 'dates',      COUNT(*) FROM DIM_DATE
UNION ALL SELECT 'loans',      COUNT(*) FROM FACT_LOAN
UNION ALL SELECT 'open loans', COUNT(*) FROM FACT_LOAN WHERE STATUS = 'OPEN';
