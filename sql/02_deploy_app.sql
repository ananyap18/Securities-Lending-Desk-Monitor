-- =====================================================================
-- 02_deploy_app.sql: deploy app/ as a Streamlit in Snowflake app
-- Re-runnable. Files are uploaded to the stage with PUT, which needs a
-- client (it doesn't run in a Snowsight worksheet). From the repo root:
--   .venv/bin/python scripts/run_sql.py sql/02_deploy_app.sql
-- PUT paths are relative to the repo root (run_sql.py runs from there).
-- =====================================================================

USE SCHEMA SECLENDING.DESK;

CREATE STAGE IF NOT EXISTS APP_STAGE
    DIRECTORY = (ENABLE = TRUE)
    COMMENT = 'Source files for the DESK_MONITOR Streamlit app';

PUT file://app/streamlit_app.py @APP_STAGE AUTO_COMPRESS = FALSE OVERWRITE = TRUE;
PUT file://app/queries.py       @APP_STAGE AUTO_COMPRESS = FALSE OVERWRITE = TRUE;
PUT file://deploy/snowflake/environment.yml @APP_STAGE AUTO_COMPRESS = FALSE OVERWRITE = TRUE;

CREATE OR REPLACE STREAMLIT DESK_MONITOR
    FROM '@SECLENDING.DESK.APP_STAGE'
    MAIN_FILE = 'streamlit_app.py'
    QUERY_WAREHOUSE = COMPUTE_WH
    RUNTIME_NAME = 'SYSTEM$WAREHOUSE_RUNTIME'   -- explicit: the account default is the container runtime,
                                                -- which wants pyproject.toml instead of environment.yml (D-012)
    TITLE = 'Securities Lending Desk Monitor'
    COMMENT = 'Desk Overview (read-only reporting) + Desk Ops (RECALL_LOG write-back)';

LIST @APP_STAGE;
SHOW STREAMLITS LIKE 'DESK_MONITOR';
