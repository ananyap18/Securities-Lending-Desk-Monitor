-- ============================================================================
-- 03_public_viewer.sql: read-only identity for the public demo (D-014)
--
-- The public copy of the app (Streamlit Community Cloud) connects as
-- DESK_PUBLIC_APP, a key-pair service user whose only role is DESK_VIEWER:
--   * SELECT on SECLENDING.DESK tables and views, and nothing else
--     (no INSERT on RECALL_LOG, so the public app can't write even if the UI is bypassed)
--   * its own XS warehouse, auto-suspend 60s, capped by a resource monitor
--     so internet traffic can't burn more than a few credits a month
--
-- Re-runnable. <public-key> is replaced at run time with the body of the
-- public key (base64, no PEM header lines). The private key never enters the repo.
-- Run as ACCOUNTADMIN (resource monitors and users need it).
-- ============================================================================
USE ROLE ACCOUNTADMIN;

-- Cost guardrail: 5 credits a month, then the warehouse suspends
CREATE OR REPLACE RESOURCE MONITOR DESK_PUBLIC_RM
    WITH CREDIT_QUOTA = 5
    FREQUENCY = MONTHLY
    START_TIMESTAMP = IMMEDIATELY
    TRIGGERS ON 80 PERCENT DO NOTIFY
             ON 100 PERCENT DO SUSPEND_IMMEDIATE;

CREATE WAREHOUSE IF NOT EXISTS DESK_PUBLIC_WH
    WAREHOUSE_SIZE = XSMALL
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    INITIALLY_SUSPENDED = TRUE
    COMMENT = 'Public demo app only (D-014)';
ALTER WAREHOUSE DESK_PUBLIC_WH SET RESOURCE_MONITOR = DESK_PUBLIC_RM;

-- Read-only role
CREATE ROLE IF NOT EXISTS DESK_VIEWER COMMENT = 'Read-only access to SECLENDING.DESK (D-014)';
GRANT USAGE ON WAREHOUSE DESK_PUBLIC_WH TO ROLE DESK_VIEWER;
GRANT USAGE ON DATABASE SECLENDING TO ROLE DESK_VIEWER;
GRANT USAGE ON SCHEMA SECLENDING.DESK TO ROLE DESK_VIEWER;
GRANT SELECT ON ALL TABLES IN SCHEMA SECLENDING.DESK TO ROLE DESK_VIEWER;
GRANT SELECT ON ALL VIEWS  IN SCHEMA SECLENDING.DESK TO ROLE DESK_VIEWER;
-- 01_views.sql uses CREATE OR REPLACE, which drops grants on the replaced views:
GRANT SELECT ON FUTURE VIEWS  IN SCHEMA SECLENDING.DESK TO ROLE DESK_VIEWER;
GRANT SELECT ON FUTURE TABLES IN SCHEMA SECLENDING.DESK TO ROLE DESK_VIEWER;

-- Service user: key-pair only, no password, can't log in to Snowsight
CREATE USER IF NOT EXISTS DESK_PUBLIC_APP
    TYPE = SERVICE
    COMMENT = 'Public demo app (Streamlit Community Cloud), read-only (D-014)';
ALTER USER DESK_PUBLIC_APP SET
    RSA_PUBLIC_KEY = '<public-key>'
    DEFAULT_ROLE = DESK_VIEWER
    DEFAULT_WAREHOUSE = DESK_PUBLIC_WH
    DEFAULT_NAMESPACE = SECLENDING.DESK;
GRANT ROLE DESK_VIEWER TO USER DESK_PUBLIC_APP;

SHOW GRANTS TO ROLE DESK_VIEWER;
