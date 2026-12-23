# API Decisions

Decisions behind `api/queries.py`, the read-only query layer over the Gold export
that the v2 API and web app are built on. Each entry: the problem, what was
decided, and why. Endpoint and deployment decisions are added as the API grows.

## Queries read the Parquet export, not the dbt database

**Problem.** The API must not depend on the dbt build environment, and the Gold
export in `data/exports/gold_bi/` is what gets shipped.

**Decision.** `connect(gold_dir)` opens an in-memory DuckDB connection with one
view per Parquet file. Every query function takes that connection as its first
parameter and returns plain dicts typed with a `TypedDict`; Pydantic models
live only in the API.

**Why.** The same function runs against the real export, against the test
fixture or inside the container, and can be tested without a web server.

## Public fund ID: `<registration>-<compartment>`

**Problem.** Internal keys (`compartment_id`, `class_id`) are surrogate keys
that can change between builds, so they cannot appear in a URL or a bookmark.

**Decision.** A fund is identified by its CNMV registration number and
compartment number, e.g. `4841-0`, in a strict canonical form:
`^[1-9][0-9]*-(0|[1-9][0-9]*)$`, checked with `re.fullmatch`. Internal keys
never leave the query layer.

**Why.** One URL per fund: `04841-0` or `4841-00` are rejected rather than
treated as aliases. `[0-9]` instead of `\d` because `\d` accepts non-ASCII
digits; `fullmatch` instead of `match` with `$` because `$` accepts a trailing
newline; no `int()` before the regex because `int()` accepts spaces, `_` and `+`.

**Assumption.** The ID ignores the fund type: every compartment in Gold is an
`FI`, and `(registration_number, compartment_number)` is unique. If other IIC
types are added, the ID has to include the type.

## Resolvers return `None`; the API decides 422 or 404

**Problem.** A malformed ID and an unknown fund are different errors for the
client, but the query layer should not know about HTTP.

**Decision.** `resolve_fund_id` returns `None` for both. The API validates the
format first with the exported `FUND_ID_PATTERN` (422) and only then calls the
resolver (404). `resolve_class` resolves any class of the fund, active or not,
and never falls back to another class.

**Why.** One format rule shared by both layers. An inactive class exists, so
it gets its page with an explanation, not a "not found"; returning the
representative class instead of the requested one would show the wrong data
silently.

## Fund search

**Problem.** Users type names without accents, in any case, or paste an ISIN.

**Decision.** `search_funds` matches the fund name, manager and management
group with `contains(strip_accents(lower(...)))`, or an exact ISIN (case
-insensitive) through `EXISTS` on the share classes. Results are ordered:
active funds first, then AUM at the cut-off (descending), then name. An empty
query returns no results; `limit` defaults to 20 and is capped at 100.

**Why.** `contains` treats the input literally: with `LIKE`, `%` and `_` would
act as wildcards and `%` would match every fund. `EXISTS` returns a fund once
even if two of its classes share an ISIN. Every value is a query parameter;
the input is never formatted into the SQL.

## AUM is read at the cut-off date, not at the latest date

**Problem.** Fact tables can hold months on either side of the run's cut-off.

**Decision.** Queries that need "current" figures join on the `date_key` of
`meta_run.as_of_date`, converted the same way dbt does
(`cast(strftime(as_of_date, '%Y%m%d') as integer)`), never on
`max(date_key)`.

**Why.** `meta_run` is the single source of the cut-off for the whole build,
so the API shows the same period as the rest of Gold.

## Headline figures are a snapshot at the cut-off

**Problem.** "How many funds" has two valid answers: those covered since 2020,
or those active today.

**Decision.** `get_meta` returns the cut-off, the build time and four figures
at the cut-off: total AUM and active management groups (from
`fact_market_fee_and_aum`), active funds (compartments with an active share
class) and months of history up to the cut-off.

**Why.** All four describe the same moment, which AUM requires. They differ
on purpose from the coverage figures in the README, which count every
compartment and management group ever reported.

## Tests run against a hand-built Gold fixture

**Problem.** Tests need small, deterministic data with known edge cases, and
CI has no Gold export.

**Decision.** `tests/fixtures/build_gold_fixture.py` writes hand-written rows
with DuckDB (`create table` with explicit types, then `copy ... (format
parquet)`), only for the columns the queries use. pytest builds it in a
temporary directory, so `pytest -q` needs no previous step. Five fictional
funds (`999x`, not real CNMV registrations) cover the cases: duplicate ISIN
within a fund, inactive fund, class missing from the status mart, umbrella
compartment, AUM rows outside the cut-off.

**Why.** DuckDB keeps Gold's exact types (`INTEGER` date keys,
`DECIMAL(38,2)` AUM), which pandas would infer differently. Building inside
pytest means the tests never read a stale fixture.

**Guard.** `tests/unit/test_gold_fixture.py` checks that every fixture column
exists in the real export with the same type. It runs locally after a
pipeline run and is skipped in CI, where there is no export.
