"""IberForge web app: shared frame (header, footer, errors) around each page."""

from datetime import date
from pathlib import Path

import client
import streamlit as st

ASSETS = Path(__file__).parent / "assets"
METHODOLOGY_URL = (
    "https://github.com/a-egealopez/cnmv-investment-funds-platform/"
    "blob/master/docs/analytics/financial_metrics.md"
)

st.set_page_config(page_icon=str(ASSETS / "favicon.svg"), layout="wide")
st.logo(str(ASSETS / "logo.svg"), size="large")
st.html(ASSETS / "style.css")

page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="IberForge · Spanish investment funds",
            default=True,
        ),
        # Opened from a search result or a link, never from a menu.
        st.Page("app_pages/fund.py", title="Fund · IberForge"),
    ],
    position="hidden",
)

try:
    try:
        version = client.get_version()
    except client.ApiError:
        with st.spinner(
            "**Waking up the API…** The free server sleeps when idle. "
            "This takes about a minute.",
            show_time=True,
        ):
            version = client.wait_until_awake()

    as_of = date.fromisoformat(client.get_meta()["as_of_date"])
    st.caption(
        f"Data as of {as_of.day} {as_of:%B %Y} · v{version}",
        text_alignment="right",
    )
    page.run()
except client.ApiError:
    st.error(
        "The data service is not responding. Reload the page in a minute.",
        title="Something went wrong",
        icon=":material/cloud_off:",
    )

st.caption(
    "Source: [CNMV](https://www.cnmv.es) and [ECB](https://data.ecb.europa.eu) (€STR). "
    "Analytical signals built on public data, not investment advice. "
    f"Metrics are IberForge's own calculations ([methodology]({METHODOLOGY_URL})), "
    "not official CNMV figures."
)
