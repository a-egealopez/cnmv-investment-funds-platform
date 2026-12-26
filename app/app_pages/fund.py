"""Fund page, opened with a shareable ?fund=<registration>-<compartment> link."""

import client
import streamlit as st

st.page_link("app_pages/home.py", label="Back to search", icon=":material/arrow_back:")

fund_id = st.query_params.get("fund", "").strip()
fund = client.get_fund(fund_id) if fund_id else None

if not fund_id:
    st.info("Choose a fund from the search or the watchlist to see its profile.")
elif fund is None:
    st.warning("This fund does not exist. Check the link or search by name.")
else:
    st.title(fund["display_name"])
    if not fund["is_active"]:
        st.badge("Inactive", icon=":material/block:", color="gray")
    st.table(
        {
            "Management company": fund["manager_name"],
            "Management group": fund["manager_group_name"],
            "Category": fund["vocation"],
            "CNMV registration": fund["fund_id"],
        },
        border="horizontal",
        width="content",
        alt="Fund details",
    )
