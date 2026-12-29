# API Decisions

Decisions behind the read-only API over the Gold export: the query layer
(`api/queries.py`) and the FastAPI application built on it. Each entry: the
problem, what was decided, and why.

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
`^[1-9][0-9]{0,17}-(0|[1-9][0-9]{0,17})$`, checked with `re.fullmatch`. Internal keys
never leave the query layer.

**Why.** One URL per fund: `04841-0` or `4841-00` are rejected rather than
treated as aliases. `[0-9]` instead of `\d` because `\d` accepts non-ASCII
digits; `fullmatch` instead of `match` with `$` because `$` accepts a trailing
newline; at most 18 digits because a longer number does not fit in a `BIGINT`
and the query would fail; no `int()` before the regex because `int()` accepts
spaces, `_` and `+`.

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

## The test results travel inside Gold

**Problem.** The landing page shows how many data tests passed. dbt writes that in
`run_results.json`, but each stage runs in its own container, so the file is lost
when dbt ends. A copy on disk could also belong to another run.

**Decision.** The dbt macro `save_test_results` runs at the end of `dbt build` and
writes `meta_test_results`, one row in Gold with `built_at` and the number of
tests run, passed and with a warning. `/pipeline` joins it with `meta_run` on
`built_at` and returns null counts if they do not match.

**Why.** The result is exported and read like any other Gold table, and it always
belongs to the data being served. A build with `--select` does not write it, so a
partial run never looks like a full one.

**Limits.** A failed test stops the pipeline before the export, so what a visitor
can see is a warning, not a failure. dbt does not document the table as a model;
its columns are described in `dbt/macros/_macros.yml`.

## Default share class

**Problem.** A fund page has to open on one share class, but only funds in the
panorama have a representative one.

**Decision.** `get_fund` returns `default_class_number`: the representative
class; if there is none, the lowest-numbered active class; if none is active,
the lowest-numbered class.

**Why.** Every fund gets a value, including closed ones. It is a navigation
rule, not an analytical one: "representative" keeps its meaning in Gold.

## One connection per process, one cursor per request

**Problem.** FastAPI serves requests from several threads, and a DuckDB
connection is not safe to share between them.

**Decision.** The application opens Gold once at startup and gives each request
its own cursor (`api/deps.py`). Startup runs `get_meta` and fails if Gold is
missing or incomplete.

**Why.** Cursors are cheap and share the same views. `connect` accepts an empty
directory, so without the startup check the API would run with no data and
`/health` would still answer `ok`.

## The connection only reaches the Gold files

**Problem.** DuckDB can also read any file, write to disk, download extensions
and change its own limits from SQL. That is harmless while every query is
written here, but the assistant will run SQL written by a model.

**Decision.** `connect` creates the views and then locks the connection: only
the exported Parquet files can be read, external access is off and the
configuration cannot change.

**Why.** The SQL will also be checked before it runs, but the database must not
depend on that check. The allowed list names each file instead of the folder,
because allowing the folder also allows writing new files in it. All API queries
use the same locked connection.

## The API fits in 512 MB

**Problem.** The API will run on a hosting plan with 512 MB of memory. By
default DuckDB can take 80 % of the memory it sees and starts one thread per
core, which leaves little for Python and concurrent requests.

**Decision.** `connect` limits DuckDB to 256 MB and 2 threads. The `api` service
in Compose has the same 512 MB limit as the hosting plan.

**Why.** A query that needs too much memory fails on its own instead of putting
the whole API at risk, and a memory problem shows up locally before deployment.

**Measured** on the real export (August 2026) with `docker stats` and the
container's peak memory counter, after 3,000 requests, 40 at a time:

| | DuckDB defaults | 256 MB, 2 threads |
|---|---|---|
| Idle | 56 MB | 53 MB |
| Peak | 264 MB | 203 MB |
| Headroom | 248 MB | 309 MB |

No request failed in either case, and the typical response time under that load
went from 0.43 s to 0.48 s.

**Measured again** with the fund profile endpoints (26 December 2026, 3,000
requests over random funds, 40 at a time): peak 328 MB, of which about 110 MB is
file cache that the system can reclaim, so 184 MB of headroom. No request
failed. The typical response took 0.63 s under that load and 40 to 70 ms for a
single request.

## The image is built from code and a published export

**Problem.** The API needs the Gold export, which is not in the repository and
does not exist in CI, where the image is built.

**Decision.** `docker/api/Dockerfile` installs only `requirements/api.txt` and
copies `config.py` and `api/`. The Gold export comes from a data release, and
Compose mounts the local one on top of it. The process runs as a non-root user.

**Why.** It follows the same convention as the other stages, and the published
image works on its own. The reasons and the steps to publish new data are in
[deployment.md](deployment.md).

## The deployed version is set at build time

**Problem.** Once deployed, there has to be a way to know which code is running.

**Decision.** `/health` returns two values. `version` is the release number,
written by hand in `api/__init__.py`. `commit` comes from the `APP_COMMIT` build
argument: CD passes `sha-<commit>`, the same value as the image tag, and local
builds and runs report `dev`.

**Why.** The version is for people, and the web app shows it. The commit
identifies the exact image, which is what a deployment check needs, because
several commits share one version.

## Response models are separate from the query types

**Problem.** The query layer already returns typed dicts, and the API needs a
documented contract.

**Decision.** `api/schemas.py` defines the Pydantic response models. Field names
follow the Gold columns, and fund responses include `as_of_period`.

**Why.** A new column in a query is not published until it is added to the
model. Flags such as `is_active` only make sense at a known date.

## Status codes: 422, 404 and empty results

**Problem.** A malformed request, an unknown fund and a search with no matches
are different situations for the client.

**Decision.** Malformed fund IDs and invalid parameters return 422, including a
`limit` above 100. A well-formed ID with no fund returns 404. A search with no
matches, or with an empty `q`, returns 200 and an empty list.

**Why.** The API rejects a `limit` above 100 instead of lowering it silently, so
no client assumes it received more funds than it did. `search_funds` keeps its
own cap for callers that do not go through the API.

## Endpoints are grouped in routers

**Problem.** Most endpoints will be about funds, and they need the same cursor
dependency as the ones in `main.py`.

**Decision.** Fund endpoints live in `api/routers/funds.py`, the watchlist in
`api/routers/watchlist.py`, the €STR in `api/routers/benchmark.py`, shared dependencies in `api/deps.py`, and
`/health` and `/meta` in `api/main.py`.

**Why.** `main.py` imports the routers, so a dependency defined there would
create a circular import.

## Share classes are a sub-resource of the fund

**Problem.** Each share class has its own NAV and expenses, and its ISIN does
not always identify it: two classes of one fund can share an ISIN.

**Decision.** A class is `/funds/{id}/classes/{class_number}`, with its weekly
NAV under `/nav`. An unknown class returns 404, never the representative one. A
class that exists but has no NAV returns 200 and an empty list. The fund
endpoint does not repeat the class list.

**Why.** The URL shows what belongs to the class and what to the fund. The list
includes inactive classes, with their status, so the client decides which ones
to offer.

## Fund metrics may be missing, and the response says why

**Problem.** About half of the funds have no comparable metrics: closed, too
recent, or without reliable prices. Others have metrics but no rank, because
their category (guaranteed, passive or uncategorised funds) is not ranked.

**Decision.** `/funds/{id}` always returns 200 for a known fund. `metrics` is
null outside the panorama, and `status` with `status_reason` explain it for the
default class. `peers` is null when dbt gives the fund no percentile. The 5-year
values are null without five years of clean history.

**Why.** A null is not a zero, and a missing fund is not a fund without metrics.
Grouping the values in objects makes each case one check for the client.

## Peers are returned with their values

**Problem.** The page compares a fund with its category on four metrics, but Gold
only has a percentile for the Sortino.

**Decision.** `/funds/{id}/peers` returns the 3-year values of every ranked fund
in the category, the fund itself included, best percentile first. It returns an
empty list for a fund that is not ranked.

**Why.** The client can draw the whole distribution, and the API does not compute
new percentiles, which would be business logic outside dbt. The largest category
has 279 funds, so the response needs no pagination.

## The category median is computed for the period requested

**Problem.** The performance chart needs the median growth of the category, and
it changes with the base week, which depends on the period and on the age of the
fund.

**Decision.** `/funds/{id}/peers/growth?since=` takes the base week and returns
the weekly median on a base of 100, with the number of funds behind it. It is
empty for a fund that is not ranked. The definition is in
[financial_metrics.md](../analytics/financial_metrics.md#category-median-over-time).

**Why.** A median cannot be rebased afterwards, so a dbt table would need one
series per category and base week. dbt still decides who is ranked. The largest
category takes less than 0.1 seconds.

## Sources list the months a fund reports

**Problem.** Each CNMV file covers every fund for one month, so there is no file
per fund.

**Decision.** `/funds/{id}/sources` returns the CNMV files of the months in which
the fund has a daily NAV, latest first, and the €STR file used by the Sortino
ratio, each with its address, SHA-256 and download time.

**Why.** A fund created in 2024 does not cite files from 2020, and anyone can
download the same file and compare its hash. The months come from
`fact_nav_daily`: the weekly table is keyed by the Sunday that closes the week,
which can fall in the next month.

## The API returns series as published, not rebased

**Problem.** The performance chart compares the NAV with €STR on a base of 100,
and the base depends on the period the user picks.

**Decision.** `/nav` and `/benchmark/estr` return the original values, keyed by
the Sunday that closes each week. The client rebases them.

**Why.** One response serves every period, and the values can be checked against
the source. The last week can close after the cut-off, but its value never does:
it is the last one available by then.

**Note.** `total_expense_ratio_rate` is the CNMV figure for one quarter. The API
returns it with its date and does not annualise it.

## The watchlist is selected in dbt, not in the API

**Problem.** `/watchlist` needs a selection rule and an order, and the Sortino
of a bond fund is not comparable with that of an equity fund.

**Decision.** `list_watchlist` only reads `watchlist_status` and `rnk` from
`mart_fund_panorama`. dbt ranks each fund within its own category and keeps
the best two per category, up to 20 in total.

**Why.** The rule lives in one place, with its thresholds in
`dbt_project.yml`. Sortino values are not in order in the response, because
the rank compares position among peers. Fund size plays no part, except to
break ties.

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
