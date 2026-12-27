# Changelog

Notable changes of each version. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow [Semantic Versioning](https://semver.org/).

Data has its own releases, named after their cut-off (`data-202608`).

## [2.0.0] - 2026-12-27

The platform gets a public API and web app. The local pipeline works as before.

### Added

- **Web app:** search any Spanish investment fund, see its performance against its category and cash, compare its risk and return with its peers, and download the official files behind its figures.
- **REST API:** read-only access to funds, share classes, weekly NAV, peers, category medians, the watchlist, €STR and source files, with interactive documentation.
- **Public deployment:** every merge to `master` that passes CI is deployed, and the deployment is checked. The API image carries its data, verified by SHA-256.
- **Data lineage:** `meta_source_files` lists the CNMV and ECB files behind Gold, with their address and hash.
- **Build status:** `meta_test_results` saves how many data tests passed in each full build. The web app shows it.
- 1-year volatility and maximum drawdown.
- A warning when a source is older than its publication calendar allows.
- Key findings on the Spanish fund market, each backed by a query.

### Changed

- `fact_class_nav_weekly` and `fact_estr_weekly` cover the whole history of every class. Before, they had only the 3-year window of the classes with comparable metrics. Reports that read them must filter by date and by class status.
- Aggregate flows include fund launches, closures and mergers in a new column, `entry_exit_flows`.

### Fixed

- **New money was overstated by €29bn over three years,** because closed and merged funds disappeared without counting as an outflow.
- **The history of management groups used the current owner of each fund,** which moved takeovers back in time. Each month now uses the group reported then.
- A build with an earlier cut-off could read €STR values published after it.
- The health check of the Airflow API server.

### Known limitations

- Returns do not include the dividends of distribution classes ([#35](https://github.com/a-egealopez/cnmv-investment-funds-platform/issues/35)).
- Some compartments of umbrella funds are compared with the wrong category ([#36](https://github.com/a-egealopez/cnmv-investment-funds-platform/issues/36)).

## [1.0.0] - 2026-11-15

First release: an end-to-end pipeline that turns the CNMV's public fund filings into an analytical dataset.

### Added

- Incremental ingestion of every CNMV monthly file since January 2020 and of the ECB €STR rate, recorded with SHA-256 hashes.
- Silver layer in PySpark, with explicit schemas and a quality gate.
- Gold layer in dbt and DuckDB: a star schema, the fund panorama and the data quality models.
- Metrics: volatility, Sortino ratio against €STR and drawdown at 3 and 5 years, peer ranking, flows, fees, concentration and anomaly flags.
- Weekly orchestration with Airflow, and Docker Compose to run the pipeline without it.
- CI/CD with linting, security scans, tests and image publishing.

[2.0.0]: https://github.com/a-egealopez/cnmv-investment-funds-platform/compare/v1.0.0...v2.0.0
[1.0.0]: https://github.com/a-egealopez/cnmv-investment-funds-platform/releases/tag/v1.0.0
