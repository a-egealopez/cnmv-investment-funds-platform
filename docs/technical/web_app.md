# Web app: design decisions

The web app (`app/`, Streamlit) is the interface of IberForge. It searches
funds, shows the watchlist and opens a page per fund.

## The web app only talks to the API

**Decision.** Every request goes through `app/client.py`. The app never reads
Gold or runs SQL. `API_URL` sets the address (default `http://127.0.0.1:8000`).

**Why.** Queries, limits and validation stay in one place, and the app can be
deployed on its own. Timeouts, caching and errors are handled once.

## A sleeping API is noticed before the page loads

**Problem.** The hosting puts the API to sleep after 15 minutes without
requests, and it needs about a minute to wake up.

**Decision.** Every page first asks `/health` for the version and keeps the
answer for 10 minutes. If the API does not answer in 3 seconds, the page shows
"Waking up the API…" and retries every 3 seconds for up to 2 minutes. The other
requests wait up to 10 seconds.

**Why.** Ten minutes is less than the 15 the API stays awake, so the wait
happens in one place, with a message, and not halfway down a page.

If the API still fails, `streamlit_app.py` shows one error message for every
page. Data is cached for an hour, because it only changes with a release.

## Colours come from the theme, plus a small stylesheet

**Decision.** The palette lives in `app/.streamlit/config.toml`.
`app/assets/style.css` adds only what the theme cannot do: the top bar, the
coloured edge of the boxes and the header of the static tables.

**Why.** The stylesheet depends on names internal to Streamlit, so it is kept
short. If a new version changes them, the page loses some colour but still works.

## Links can be shared

**Decision.** The search is in the URL (`/?q=magallanes`) and so is the fund
(`/fund?fund=4841-0`), with the same identifier as the API.

**Why.** A link opens the same view for anyone. An unknown or malformed fund
shows a message, not an error.

In the tables, the fund name opens the fund and the management group searches
its funds. They are button columns, not cell selections: sorting a table
selects a cell on its own, which would open a fund nobody clicked.

## The fund page says what each figure belongs to

**Problem.** The metrics exist for one class per fund, the representative one,
but each class has its own NAV and expenses.

**Decision.** The selector offers active classes only and starts on the default
one. The chart, the TER and the CSV follow the selection; the rating and the
table do not, and with another class selected a line under the selector says so. The TER carries its quarter
and "CNMV" in the label, because the figure is not annual.

**Why.** Showing the metrics of one class next to the name of another would be
wrong without anyone noticing.

A fund without metrics or without rating shows the reason, and
keeps the other tabs. The reasons are translated from the codes of dbt in
`app/app_pages/fund.py`.

## Performance is compared with the category and cash, on a base of 100

**Decision.** `growth_of_100` in `app/charts.py` sets the fund, the median of its
category and the €STR to 100 on the last week on or before the start of the period (1, 3 or 5 years, or
the whole history). A younger fund starts with its first price. The €STR is
labelled as a cash alternative, not as a benchmark, and is left out if the class is not in
euros. The last week closes on a Sunday that can fall after the cut-off, so it is
shown on the cut-off date.

The median comes from `/peers/growth` and is left out if the fund is not ranked or
the class is not in euros. The number of funds behind it is written below.

**Why.** The sources have no market indices, and none is made up. The median
answers whether the fund did better than its peers.

## Peers are shown as a distribution

**Decision.** A risk and return map (3-year volatility against return) shows
the whole category, with this fund and the medians marked. Below it, one strip of
dots per metric, with the fund highlighted, the median
marked and both values written below. The vertical position of a dot means
nothing: it only keeps the dots apart.

**Why.** A percentile hides whether the group is spread out or close together.
The colours were checked for colour-blind readers, and size and text repeat what
colour says.

Only the open tab asks the API for its data.

## Tests run against the real API

**Decision.** `tests/unit/test_app.py` runs the pages with Streamlit's
`AppTest` and sends their requests to the FastAPI app over the Gold fixture.

**Why.** A renamed field in the API breaks these tests, which hand-written
responses would hide. Clicks inside a table cannot be simulated, so only the
function behind the fund name is tested.
