---
name: powerbi-dax
description: How to build this project's Power BI semantic model, DAX measures and report pages (powerbi/). Use before writing DAX, changing relationships or laying out a report page, in Power BI Desktop or the Power BI service in a browser.
---

# Power BI: model, DAX and pages

## Which tool

Check `docs/decisions.md` D-003 for the chosen route: the Power BI service in a browser (Mac) or Power BI Desktop (Windows).
Everything below works in both, because browser modelling supports Import mode, relationships and DAX measures.
Agents can't see Power BI, so ask the owner for screenshots or numbers.

## Model

Follow the model table in `powerbi/report-spec.md`:

- Use Import mode, and load only DIM_DATE, DIM_SECURITY, DIM_BORROWER, FACT_LOAN and V_DAILY_FEES. The other views are for SQL reconciliation, not for the model.
- All relationships are one-to-many, single direction, from dimension to fact. Never use bi-directional filtering here.
- Mark DIM_DATE as the date table, using DATE_KEY. Time intelligence depends on it.
- FACT_LOAN has no relationship to DIM_DATE, so open-position measures are as of today. Say so on the page; don't put them on a date axis.
- Hide the foreign-key columns on the facts, so users slice by dimension attributes.

## Writing measures

- Write each measure in `powerbi/measures.dax` under its catalogue line first, so it's version-controlled. Then run `dax-reviewer`, then paste it into Power BI.
- Build base measures first (plain sums), then derived measures that reference measures, not columns.
- Use `DIVIDE(n, d)`, never `/`.
- Use `VAR ... RETURN` for any expression used twice, and to make the logic readable.
- Group measures into display folders: Revenue, Utilisation, Risk. Set the format strings from the catalogue.

## DAX patterns (adapt them; don't paste blindly)

```DAX
-- Filtered sum
CALCULATE ( SUM ( 'T'[Col] ), 'T'[STATUS] = "OPEN" )

-- Row-by-row condition, then aggregate (loan-level coverage test)
SUMX (
    FILTER ( 'T', 'T'[STATUS] = "OPEN" && 'T'[A] < 1.02 * 'T'[B] ),
    1.02 * 'T'[B] - 'T'[A]
)

-- Time intelligence (needs DIM_DATE marked as the date table)
TOTALMTD ( [Base Measure], DIM_DATE[DATE_KEY] )
CALCULATE ( [Base Measure], DATEADD ( DIM_DATE[DATE_KEY], -1, MONTH ) )
```

## Interview concepts to be ready for

- Row context vs filter context, and how CALCULATE triggers context transition
- Why a star schema with single-direction relationships is better than one flat table
- Why time intelligence needs a contiguous date table
- Import vs DirectQuery: refresh, latency and cost on Snowflake

## Pages

Follow `powerbi/report-spec.md`: one question per page, KPI cards on top, at most 6 visuals, fixed HOT/GC colours, and red only for risk.

## Verify, then hand off

1. Spot-check the two numbers in the reconciliation table of `report-spec.md` against SQL.
2. Screenshot each page to `docs/screenshots/03-<page>.png`.
3. Run the `checkpoint` skill.
