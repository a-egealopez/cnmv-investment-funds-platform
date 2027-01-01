# Assistant

The assistant turns a plain-language question into one SQL query over Gold. It is
in progress: today it writes and checks the query, but does not run it yet.

| File | What it does |
| --- | --- |
| `assistant/build_schema_prompt.py` | Builds `schema_prompt.md`: rules, tables and examples |
| `assistant/sql_gen.py` | Sends the question to the model and reads its answer |
| `assistant/guardrails.py` | Checks the SQL and limits its rows |

## The model fills in a form

**Problem.** Free text mixes the query with explanations, and a program cannot
reliably tell them apart.

**Decision.** The model returns four fields: whether it can answer, the SQL, the
assumptions it made and a reason. The answer is read only if the model finished.

**Why.** An ambiguous question still gets an answer, and the user can see how it
was understood. A refusal or a truncated answer is never taken as valid.

## The SQL is checked before it runs

**Problem.** The model may write a query that is unsafe or too large, by mistake
or because a question tricked it.

**Decision.** `validate` parses the query and accepts only one `SELECT`, on
allowed tables and with allowed functions. Results stop at 200 rows.

**Why.** Lists of what is allowed also block what nobody thought of. The database
connection is locked as well (see [api.md](api.md)), so safety does not depend on
this check alone.

**Limits.** It does not check column names or whether the figures answer the
question. DuckDB reports a wrong column when the query runs. Wrong figures can
only be found by evaluating the assistant against known answers.

## What the questions mean

These rules are part of the prompt, because the model chose differently without them:

- **Manager** means the management company, not its group.
- **Totals** come from `fact_compartment_monthly`. `mart_fund_panorama` leaves out
  many funds: with the August 2026 data, 34% of the assets of Santander Asset
  Management.
- **Best funds** means the watchlist, and the answer must explain how it is built.
  If the question names a category, it means its top 10 by 3-year Sortino.
