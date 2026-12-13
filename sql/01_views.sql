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
-- Checks:  C1, C2, C3
-- ---------------------------------------------------------------------
-- TODO: CREATE OR REPLACE VIEW V_DAILY_FEES AS ...


-- ---------------------------------------------------------------------
-- V_UTILISATION
-- Grain:   one row per security, all 200 (zero if nothing is on loan)
-- Columns: SECURITY_ID, TICKER, SECTOR, DEMAND_TIER, LENDABLE_QTY,
--          ON_LOAN_QTY, UTILISATION_RATE
-- Rules:   open loans only; UTILISATION_RATE is a fraction
-- Checks:  C4, C5, C6
-- ---------------------------------------------------------------------
-- TODO: CREATE OR REPLACE VIEW V_UTILISATION AS ...


-- ---------------------------------------------------------------------
-- V_BORROWER_RISK
-- Grain:   one row per borrower
-- Columns: BORROWER_ID, BORROWER_NAME, CREDIT_RATING, REGION, OPEN_LOANS,
--          OPEN_EXPOSURE, COLLATERAL_VALUE, COVERAGE_RATIO,
--          LOANS_BELOW_MIN, COLLATERAL_SHORTFALL
-- Rules:   open loans only; a loan is below minimum if coverage < 1.02;
--          shortfall = 1.02 * LOAN_VALUE - COLLATERAL_VALUE for those loans
--          (0, not NULL, for a borrower with no loans below minimum)
-- Checks:  C7, C8
-- ---------------------------------------------------------------------
-- TODO: CREATE OR REPLACE VIEW V_BORROWER_RISK AS ...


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
