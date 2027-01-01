# IberForge

**CNMV Investment Funds Platform**

[![ci](https://github.com/a-egealopez/cnmv-investment-funds-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/a-egealopez/cnmv-investment-funds-platform/actions/workflows/ci.yml)
[![cd](https://github.com/a-egealopez/cnmv-investment-funds-platform/actions/workflows/cd.yml/badge.svg)](https://github.com/a-egealopez/cnmv-investment-funds-platform/actions/workflows/cd.yml)
[![Release](https://img.shields.io/github/v/release/a-egealopez/cnmv-investment-funds-platform)](https://github.com/a-egealopez/cnmv-investment-funds-platform/releases)
[![License: MIT](https://img.shields.io/github/license/a-egealopez/cnmv-investment-funds-platform)](LICENSE)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PySpark](https://img.shields.io/badge/PySpark-4.3-E25A1C?logo=apachespark&logoColor=white)
![dbt](https://img.shields.io/badge/dbt--core-1.12-FF694B?logo=dbt&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-dbt--duckdb_1.12-FFF000?logo=duckdb&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white)
![Airflow](https://img.shields.io/badge/Airflow-3.4-017CEE?logo=apacheairflow&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

**Search and compare every Spanish investment fund, using the regulator's own data.**

Pick a fund and see how it has performed, how it ranks against similar funds, and which official file each figure comes from.

### [Open the app](https://iberforge.streamlit.app) · [See an example fund](https://iberforge.streamlit.app/fund?fund=4841-0) · [API docs](https://iberforge-api.onrender.com/docs)

*Free hosting: the first visit can take up to a minute to wake up.*

![Tour of the app: watchlist, fund search, performance, comparison with peers and official sources](docs/images/demo.gif)

Behind it is a complete data platform. Every month the CNMV, Spain's securities regulator, publishes raw files on every registered fund: thousands of funds with several share classes each, different reporting frequencies and data errors. The platform downloads them, cleans them with PySpark, models them with dbt into a dataset an analyst can trust, and serves it through an API.

**By the numbers:** €493bn in assets under management · 2,543 fund compartments and 4,739 share classes · 123 management groups · 7.2M daily NAV records · 1.2M portfolio positions · 80 monthly periods (Jan 2020 – Aug 2026) · 297 automated data tests

> Analytical signals built on public data, not investment advice. Metrics are this project's own calculations, not official CNMV figures.

## What it answers

**In the app**

- **Performance vs peers.** How does a fund rank on past risk-adjusted returns (Sortino vs €STR, drawdown, volatility) within its CNMV category?
- **Watchlist.** Which 20 funds rank best in their category after strict data-quality screening?
- **Traceability.** Which official files are behind a fund's figures?

**In the dataset**, ready to query but not in the app yet

- **Growth vs flows.** Is a fund growing from returns or from net new money?
- **Market structure.** Which fund groups lead by assets, and which are gaining or losing market share?
- **Fees.** How much of its cost is management and custody fees, and how concentrated is fee revenue across fund groups?
- **Concentration.** How concentrated is its portfolio, and in which asset types? (semiannual)
- **Anomalies.** Which funds show unusual price, flow or fee behaviour, or figures that don't reconcile?

## Key findings (August 2026)

- **Spanish funds nearly doubled since 2020**, from €280bn to €493bn in assets.
- **Half of the growth of the last three years is new money**: of the €152bn added, €79bn came from investors putting in new money and €72bn from market gains (the remaining €1bn comes from mergers and other corporate operations).
- **Five banking groups manage two thirds of the market**: CaixaBank 22.9 %, Santander 14.3 %, BBVA 13.0 %, Kutxabank 8.0 % and Ibercaja 7.4 %. Together they hold 65.5 % of assets, up from 59.3 % in 2020, and collect 60 % of management fee revenue.
- **Kutxabank and Ibercaja grew without takeovers**: both more than doubled their assets since 2020 (+135 % and +118 %), as fast as CaixaBank (+137 %), which absorbed Bankia's €20bn on the way. In the last three years, both took in new money worth about 30 % of what they managed at the start, against 8–19 % for the three largest.
- **The three largest funds are all CaixaBank's**: CaixaBank Monetario Rendimiento (€19.0bn), CaixaBank Master Renta Fija Deuda Pública 3-10 (€9.6bn) and CaixaBank Master Renta Variable USA (€9.5bn).
- **Large funds charge less**: funds above €1bn, 109 out of 1,667, hold 57 % of the money and charge a median 0.62 % a year in management fees. Funds below €50m, half of all funds, charge 1.06 %. So the average euro pays 0.78 %, less than the typical fund's 0.90 %.

Internal analytical figures built from official CNMV data, not official CNMV statistics. Every figure comes from a query in [key_findings.sql](docs/analytics/key_findings.sql).

**Known limitations.** Returns leave out the dividends of the few classes that pay them, and some compartments of umbrella funds are ranked in the wrong category. Both are measured and explained in [financial_metrics.md](docs/analytics/financial_metrics.md#known-limitations).

## Architecture

```mermaid
flowchart LR
    SRC["<b>Public sources</b><br/>CNMV regulatory filings<br/>ECB €STR Reference Rate"]

    subgraph PLATFORM["Data platform"]
        %% dbt Core is declared first so the Airflow arrow anchors to the middle of the box
        DBT["<b>dbt Core</b><br/>SQL transformations<br/>and metrics"]
        ING["<b>Ingestion</b><br/>Incremental HTTP extraction<br/>with manifest-based<br/>deduplication"]
        BRONZE[("<b>Bronze</b><br/>raw files (XML)")]
        SPARK["<b>PySpark</b><br/>XML parsing<br/>and typing"]
        SILVER[("<b>Silver</b><br/>typed tables (Parquet)")]
        GOLD[("<b>Gold</b><br/>star-schema models (DuckDB)")]
        EXP["<b>Gold export</b><br/>Gold-layer Parquet<br/>materialization<br/>for the API"]
        ING --> BRONZE --> SPARK --> SILVER --> DBT --> GOLD --> EXP
    end

    subgraph PUBLIC["Public demo"]
        API["<b>REST API</b><br/>FastAPI on Render"]
        WEB["<b>Web app</b><br/>Streamlit<br/>Community Cloud"]
        API -->|HTTP| WEB
    end

    SRC --> ING
    EXP -->|data release<br/>+ SHA-256| API

    AF["<b>Apache Airflow</b><br/>weekly DAG<br/>DockerOperator"]
    AF -. orchestrates .-> PLATFORM
```

**[See the full animated diagram](docs/images/architecture.svg)**, with the quality checks, traceability and CI/CD.

Each stage runs in its own Docker container and Airflow runs the whole chain every week. The web app never touches the data: it asks the API for everything. The public demo serves a fixed copy of Gold, published as a release and verified when the API image is built, so new data goes online only on purpose. More detail in [architecture.md](docs/technical/architecture.md) and [deployment.md](docs/technical/deployment.md).

## Modern data stack

| Tool | Role | Why |
|---|---|---|
| **Python** | Ingestion | Downloading files is just HTTP, so plain Python is enough |
| **PySpark** | XML parsing | It handles deeply nested XML with explicit schemas, and at this volume it runs fine on a single machine |
| **Parquet** | Storage format | Columnar, typed and compact, and Spark, DuckDB and Power BI all read it |
| **dbt Core** | Transformations | SQL models with tests, documentation and lineage built in |
| **DuckDB** | Analytical database | Fast analytical SQL inside the process, with no server to run |
| **FastAPI** | REST API | Validates every request and response, and generates the interactive documentation from the code |
| **Streamlit** | Web app | Search, charts and tables in Python, without a separate frontend to maintain |
| **Apache Airflow** | Orchestration | Scheduling and retries, with each stage in its own container so Airflow stays clean |
| **Docker Compose** | Packaging | Every stage runs the same way on a laptop, in CI and under Airflow |
| **GitHub Actions** | CI/CD | Every push is linted, scanned and tested, and every merge is published to GHCR and deployed |

## Data layers

Every CNMV and ECB file lands in **Bronze** exactly as it was published, with a SHA-256 hash so it can always be traced back. PySpark turns those files into six typed Parquet tables in **Silver**, and dbt builds **Gold** on top of them in DuckDB, with a star schema and the analytical marts. The sources are described in [sources.md](docs/analytics/sources.md).

```mermaid
flowchart LR
    subgraph STG["<b>STAGING</b>"]
        S["stg_fund_nav_daily<br/>stg_fund_metadata<br/>stg_fund_holdings<br/>…"]
    end

    subgraph INT["<b>INTERMEDIATE</b>"]
        I["int_weekly_nav_returns<br/>int_class_metrics<br/>int_fund_peer_ranking<br/>…"]
    end

    subgraph MRT["<b>MARTS</b>"]
        direction TB
        subgraph DIMS["Dimensions"]
            D["dim_class<br/>…"]
        end
        subgraph FACTS["Facts"]
            F["fact_nav_daily<br/>…"]
        end
        subgraph MARTS["Marts"]
            R["mart_fund_panorama<br/>…"]
        end
        DIMS ~~~ FACTS ~~~ MARTS
    end

    STG --> INT --> MRT
```

## Data model

A constellation of star schemas: one fact table per business process, each at its own grain, sharing fully denormalized conformed dimensions. Columns, grains and tests for every model are in the [dbt docs](https://a-egealopez.github.io/cnmv-investment-funds-platform/).

```mermaid
flowchart TB
    DD["<b>dim_date</b>"]

    F1["<b>fact_nav_daily</b><br/>(daily, per class)"]
    F2["<b>fact_class_nav_weekly</b><br/>(weekly, per class)"]
    F3["<b>fact_fund_quarterly_metrics</b><br/>(quarterly, per class)"]
    F4["<b>fact_fund_anomalies</b><br/>(one row per flag)"]
    F5["<b>fact_compartment_monthly</b><br/>(monthly, per compartment)"]
    F6["<b>fact_holdings</b><br/>(semiannual, per position)"]
    F7["<b>fact_fund_period_financials</b><br/>(semiannual, per compartment)"]
    F8["<b>fact_manager_group_monthly</b><br/>(monthly, per group)"]
    F9["<b>fact_market_fee_and_aum</b><br/>(monthly, market)"]
    F10["<b>fact_estr_weekly</b><br/>(weekly, risk-free rate)"]

    DC["<b>dim_class</b>"]
    DCO["<b>dim_compartment</b>"]
    DMG["<b>dim_manager_group</b>"]

    DD --- F1 & F2 & F3 & F4 & F5 & F6 & F7 & F8 & F9 & F10

    F1 --- DC
    F2 --- DC
    F3 --- DC
    F4 --- DC
    F4 --- DCO
    F5 --- DCO
    F6 --- DCO
    F7 --- DCO
    F8 --- DMG

    classDef dim fill:none,stroke:#e8a33d,stroke-width:2px
    classDef fact fill:none,stroke:#3b82c4,stroke-width:2px
    class DD,DC,DCO,DMG dim
    class F1,F2,F3,F4,F5,F6,F7,F8,F9,F10 fact
```

## Data engineering practices

### Lineage and reproducibility

- **Traceable to the source.** Every Gold row carries its reporting period and fund keys, which lead to one Silver partition and one Bronze archive, recorded with its source URL, download time and SHA-256 hash.
- **One cut-off date.** A single `meta_run` model defines the reporting date that every dbt model reads, so any past month can be rebuilt exactly as it was.

### Reliable runs

- **Safe to rerun.** Downloads are written atomically, Silver partitions are overwritten rather than appended, and a period is only marked as built once it succeeds.
- **Incremental by default.** Ingestion fetches only new periods and Spark rebuilds only new or changed ones, instead of reprocessing all years.

### Validation

- **Explicit schemas.** Each parser reads the XML with a declared input schema and checks its output against a Silver contract.
- **A quality gate before dbt.** Structural problems in Silver, such as missing periods, duplicate keys or wrong types, stop the pipeline. Semantic issues are reported as warnings instead.
- **Stale data is flagged.** `dbt source freshness` warns when a CNMV or ECB source falls behind its publication cadence (monthly, semiannual or daily), so a late release never goes unnoticed.
- **Nothing is silently dropped.** Suspicious records are quarantined with a reason and surfaced as anomalies, never deleted.

### Testing

- **Checked against official figures.** 297 dbt tests cover keys, value ranges, accounting identities and reconciliation with CNMV figures, and integration tests match the official quarterly returns within a median 0.003 pp.
- **Rules as code.** A dbt test enforces the layer conventions on the model graph, and every threshold in `dbt_project.yml` documents its origin.

## Design trade-offs

Each choice fits today's volume and is designed so that scaling it is a contained change.

| Today | Why it is enough now | How it scales |
|---|---|---|
| PySpark in local mode | About 7M NAV rows fit on one machine | Point the Spark session to a cluster (EMR); the jobs stay the same |
| DuckDB file for Gold | Fast analytics with no server; one pipeline run at a time | The dbt models move to a warehouse adapter (Athena, Redshift) |
| Full Gold rebuild per run | A rebuild takes minutes and keeps every run idempotent | dbt incremental models on the largest facts |
| Airflow through the local Docker socket | Simple and enough on one machine | ECS tasks launched by EcsRunTaskOperator; same DAG, no socket |
| Portfolio data is semiannual | That is how often the CNMV publishes it since 2023 | Nothing to change: it is a property of the source |

## Security and CI/CD

Every push and pull request runs the full CI pipeline in GitHub Actions. When it passes on `master`, a separate CD workflow publishes the images and deploys the API.

| Check | Tool | What it does |
|---|---|---|
| Lint and format | Ruff | Style and common bugs in all Python code |
| Type check | Pyright | Type errors in the pipeline code and unit tests, with the same engine as VS Code |
| SAST | Bandit | Static security analysis of ingestion, Spark, DAG and API code |
| SCA | pip-audit | Known vulnerabilities in Python dependencies |
| Secret scanning | Gitleaks | Blocks credentials committed by mistake |
| Commit convention | Commitizen | Every commit message follows Conventional Commits |
| Unit tests | pytest + Spark | Parsers, quality gate, incremental runs and atomic downloads |
| Data tests | dbt build | Builds and tests every model on a small fixture dataset |
| Container build | Docker Buildx | Builds the pipeline, API and Airflow images, and loads the DAG in the Airflow one to check its tasks |
| Image scanning | Trivy | Reports critical and high vulnerabilities in every image; base images are patched at build time |
| Continuous delivery | GHCR, Render | Publishes each image tagged with its commit SHA and `latest`, deploys the API and waits until the new version answers |
| Dependency updates | Dependabot | Monthly grouped update PRs for Actions, Python packages and base images |

Workflows run with a read-only token by default, and only the publish job can write packages. Tool versions are pinned so runs are reproducible.

## Results

**Orchestration.** The weekly DAG in Airflow: six containerized tasks from ingestion to the Gold export, run in order, with retries and never two runs at once.

![Airflow DAG](docs/images/airflow_dag.png)

**Lineage of the risk metrics.** How a fund's Sortino, volatility and drawdown are built from the CNMV daily prices and the €STR rate, and how they feed the peer ranking, the anomaly flags and the fund panorama, as generated by dbt. Shared dimensions are hidden; the star schema is shown in [Data model](#data-model).

![Lineage of the risk metrics](docs/images/dbt_lineage.png)

## Documentation

| Area | Document | What's inside |
|---|---|---|
| Business | [product.md](docs/business/product.md) | Problem, users, the questions the platform answers and the risks behind them |
| Analytics | [sources.md](docs/analytics/sources.md) | Every CNMV and ECB dataset: structure, frequency, known issues |
| | [financial_metrics.md](docs/analytics/financial_metrics.md) | Definition, formula and assumptions of every metric, and how they were validated |
| | [key_findings.sql](docs/analytics/key_findings.sql) | The queries behind every figure in Key findings |
| Technical | [architecture.md](docs/technical/architecture.md) | Stack, data layers, pipeline and design decisions |
| | [parsing_decisions.md](docs/technical/parsing_decisions.md) | How each CNMV XML file is turned into a Silver table, and why |
| | [api.md](docs/technical/api.md) | How the read-only API and its query layer over Gold work, and why |
| | [assistant.md](docs/technical/assistant.md) | How the assistant turns a question into safe SQL, and why |
| | [web_app.md](docs/technical/web_app.md) | How the web app is built, and why |
| | [deployment.md](docs/technical/deployment.md) | How the API and the web app are deployed, and how to publish new data |
| dbt | [dbt docs](https://a-egealopez.github.io/cnmv-investment-funds-platform/) | Every model and column, tests and the interactive lineage graph (descriptions in Spanish) |
| Notebooks | [exploration/](notebooks/exploration/) | Profiling of the raw sources that set the cleaning rules and thresholds |

## Quickstart

Requires Docker (Docker Desktop on Windows and macOS) and about 4 GB of free disk.

```bash
git clone https://github.com/a-egealopez/cnmv-investment-funds-platform.git
cd cnmv-investment-funds-platform
docker compose build
docker compose up
```

This runs the whole pipeline from January 2020 and leaves the Gold database in `data/gold/cnmv.duckdb` and the Gold export in `data/exports/gold_bi/`. Later runs only process new periods.

Optional settings go in a `.env` file at the repo root: `SINCE` (first period to download, default `202001`) and `SPARK_DRIVER_MEMORY` (default `3g`).

To run only part of the pipeline:

```bash
# Rerun a single stage, here dbt, without the ones before it
docker compose run --rm --no-deps dbt

# Rebuild Gold as it stood at the end of a past month
docker compose run --rm --no-deps dbt build --vars "{as_of_period: 202512}"

# Skip the local build and use the images published by CD
docker compose -f docker-compose.yml -f docker-compose.ghcr.yml up
```

### Optional: weekly runs with Airflow

```bash
docker compose run --rm airflow-setup
docker compose -f airflow/docker-compose.yml up -d
```

Open http://localhost:8080 (user and password `airflow`), unpause `cnmv_pipeline` and trigger it. The first command only configures `airflow/.env` once. Intended for local use.

### Run the API

A read-only REST API serves the Gold export. It needs the data from a pipeline run:

```bash
docker compose up --build api
```

Interactive documentation is then available at <http://localhost:8000/docs>.

| Endpoint | Returns |
|---|---|
| `/funds?q=` | Funds matching a name, manager or ISIN; accents and case are ignored |
| `/funds/{fund_id}` | Fund profile: header, 1, 3 and 5-year metrics and peer position, e.g. `/funds/4720-0` |
| `/funds/{fund_id}/classes` | Share classes of the fund: ISIN, currency, status and expense ratio |
| `/funds/{fund_id}/classes/{class_number}` | One share class |
| `/funds/{fund_id}/classes/{class_number}/nav` | Weekly NAV history of one share class |
| `/funds/{fund_id}/peers` | Ranked funds of the same category with their 3-year metrics |
| `/funds/{fund_id}/peers/growth?since=` | Weekly median growth of the category since a given week, on a base of 100 |
| `/funds/{fund_id}/sources` | Official files behind the fund, with their SHA-256 |
| `/benchmark/estr` | Weekly compounded €STR index |
| `/watchlist` | The two funds with the best 3-year Sortino in each category, ranked |
| `/meta` | Data cut-off, build time and headline figures |
| `/pipeline` | Last build: date, data cut-off and data test results |
| `/health` | Application status and version |

The published image includes the data of the latest data release, so the API can also be tried without running the pipeline:

```bash
docker run --rm -p 8000:8000 ghcr.io/a-egealopez/cnmv-investment-funds-platform/cnmv-api
```

It is not part of the pipeline, so a plain `docker compose up` does not start it. To work on the code without Docker, run `uvicorn api.main:app --reload` in the Python environment from [Development](#development).

### Run the web app

The web app searches funds, shows the watchlist and opens a profile per fund: performance, peers and official sources. It reads everything from the API, so start the API first. Then, in the Python environment from [Development](#development):

```bash
streamlit run app/streamlit_app.py
```

Open <http://localhost:8501>. Set `API_URL` if the API is not on `http://127.0.0.1:8000`. Design decisions are in [docs/technical/web_app.md](docs/technical/web_app.md).

## Development

Everything CI checks can also be run locally, without Docker and without downloading any CNMV data. You need Python 3.12 and Java 17 or later (PySpark runs on the JVM).

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

**Code.** Ruff checks style and common bugs, and Pyright checks types with the same engine VS Code uses. The unit tests then cover the parsers, the quality gate, incremental runs and atomic downloads, and run against a real local Spark session, so they exercise the same engine as production.

```bash
ruff check . && ruff format --check .
pyright
pytest -q
```

The DAG tests need Airflow, so they are skipped here and run in CI inside the Airflow image.

**Data models.** A small synthetic Silver dataset, generated by a script, is enough to build and test every dbt model. A change to the SQL is therefore checked in under a minute, before it touches the real data.

```bash
python tests/fixtures/build_silver_fixture.py
mkdir data/gold
dbt deps  --project-dir dbt --profiles-dir dbt
dbt build --project-dir dbt --profiles-dir dbt --target ci --exclude assert_panorama_not_empty --vars "{as_of_period: 202605, silver_root: tests/fixtures/silver}"
```

The fixture covers less than three years, so the panorama is empty by design and the test that expects rows in it is skipped.

**API.** The queries and the endpoints run against a small synthetic Gold dataset that pytest builds on the fly, so `pytest -q` covers them with no extra step and no running server. After a full pipeline run, the same suite also checks that the fixture's columns and types still match the real Gold export, so a change in dbt cannot leave the queries tested against an outdated copy.

**Against official figures.** After a full pipeline run, the scripts in `tests/integration/` compare the results with the returns and flows the CNMV publishes, which confirms the calculations on the real data and not only on the fixture.

## Repository structure

```text
├── ingestion/            Download of CNMV archives and ECB €STR
├── spark/
│   ├── parsing/          One parser per source file
│   ├── jobs/             Silver build and quality gate
│   └── common/           Spark session and reporting cadence
├── dbt/
│   ├── models/           staging, intermediate, dimensions, facts, marts, quality, meta
│   ├── macros/
│   ├── seeds/
│   └── tests/            Singular data tests
├── bi/                   Gold export to Parquet
├── api/                  Read-only REST API over Gold (FastAPI)
├── app/                  Web app (Streamlit)
├── dags/                 Airflow DAG
├── airflow/              Airflow image and Compose file
├── docker/               One Dockerfile per stage, plus the API
├── requirements/         Pinned dependencies per stage, the API and the web app
├── tests/
│   ├── unit/             pytest suite
│   ├── integration/      Validation against official CNMV figures
│   └── fixtures/         Small Silver and Gold datasets for CI
├── notebooks/            Exploration of the raw sources
├── docs/
│   ├── business/
│   ├── analytics/
│   ├── technical/
│   └── images/
└── .github/              CI, CD and Dependabot
```

## Roadmap

Work is planned on a public [Kanban board](https://github.com/users/a-egealopez/projects/1), with at most two items in progress at a time. Each item is a user story with acceptance criteria, and reaches `master` through a pull request that must pass CI. [Milestones](https://github.com/a-egealopez/cnmv-investment-funds-platform/milestones) map to releases, and the [changelog](CHANGELOG.md) lists what changed in each one.

**v1.0.0: data platform**
- [x] End-to-end pipeline from the CNMV files to Gold
- [x] Orchestration with Airflow
- [x] CI/CD with security scanning and image publishing

**v2.0.0: fund analytics API and web app**
- [x] Read-only REST API over Gold
- [x] Streamlit web app: fund search, comparison with peers and source drill-down
- [x] Public deployment of both

**v3.0.0: natural-language analytics assistant**
- [ ] Questions in plain language, answered with SQL over Gold (text-to-SQL)
- [ ] Answers from official fund prospectuses, with citations (RAG)

**v4.0.0: lakehouse and cloud**
- [ ] Silver on Delta Lake and a proof of concept on Databricks
- [ ] Deployment on AWS, with the infrastructure defined in Terraform

## Disclaimer and license

The data comes from public files published by the CNMV and the European Central Bank. This project is not affiliated with either institution. Every metric is this project's own calculation, and nothing here is investment advice.

The code is released under the [MIT License](LICENSE).
