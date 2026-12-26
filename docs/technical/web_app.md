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
answer for 10 minutes. If the API does not answer, the page shows "Waking up
the API…" and retries every 3 seconds for up to 2 minutes.

**Why.** Ten minutes is less than the 15 the API stays awake, so the wait
happens in one place, with a message, and not halfway down a page.

If the API still fails, `streamlit_app.py` shows one error message for every
page. Data is cached for an hour, because it only changes with a release.

## Links can be shared

**Decision.** The search is in the URL (`/?q=magallanes`) and so is the fund
(`/fund?fund=4841-0`), with the same identifier as the API.

**Why.** A link opens the same view for anyone. An unknown or malformed fund
shows a message, not an error.

In the tables, the fund name opens the fund and the management group searches
its funds. They are button columns, not cell selections: sorting a table
selects a cell on its own, which would open a fund nobody clicked.

## Tests run against the real API

**Decision.** `tests/unit/test_app.py` runs the pages with Streamlit's
`AppTest` and sends their requests to the FastAPI app over the Gold fixture.

**Why.** A renamed field in the API breaks these tests, which hand-written
responses would hide. Clicks inside a table cannot be simulated, so only the
function behind the fund name is tested.
