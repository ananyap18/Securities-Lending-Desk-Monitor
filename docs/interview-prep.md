# Interview prep

Filled in as we go: the `checkpoint` skill adds talking points, and `interview-drill` adds questions and weak spots.

## 60-second pitch (draft, rewrite in your own words)

> I built a securities lending desk monitor end to end. Snowflake holds a star schema of loans, securities and counterparties, with SQL views for fee accrual, utilisation and collateral coverage. Power BI sits on top for management reporting: revenue trends, utilisation of hard-to-borrow names, and counterparties below 102% collateral. Alongside it, a Streamlit app running in Snowflake lets the desk act on that: find under-collateralised loans and log recalls or margin calls, written back to Snowflake. Reporting is read-only, actions are audited, and both run off the same governed data.

## Domain basics (securities lending)

| Term | Meaning |
|---|---|
| Lendable | Securities a lender's clients have made available to lend |
| Utilisation | Share of lendable that is currently on loan |
| GC vs HOT ("specials") | GC is easy to borrow and earns low fees. Hard-to-borrow names earn high fees. |
| Fee (bps) | Annual fee the borrower pays, in basis points of the loan value |
| Collateral and margin | The borrower posts collateral worth more than the loan. 102% is a common minimum (105% for cross-currency). |
| Margin call | A request for more collateral when coverage falls below the minimum |
| Recall | The lender asks for the securities back, e.g. to sell them or to vote |

## Phase notes

### Phase 1: Data

### Phase 2: SQL views

### Phase 3: Power BI

### Phase 4: Streamlit

### Phase 5: GenAI

## Weak spots to revisit
