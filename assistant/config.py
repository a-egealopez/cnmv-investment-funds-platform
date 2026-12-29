"""Settings of the assistant."""

from __future__ import annotations

import os

MODEL = os.environ.get("LLM_MODEL", "claude-haiku-5-5")

# Gold tables the model may query. A new table stays out until it is added here.
ALLOWED_TABLES = frozenset(
    {
        "dim_class",
        "dim_compartment",
        "dim_date",
        "dim_manager_group",
        "fact_class_nav_weekly",
        "fact_compartment_monthly",
        "fact_estr_weekly",
        "fact_fund_anomalies",
        "fact_fund_period_financials",
        "fact_fund_quarterly_metrics",
        "fact_holdings",
        "fact_manager_group_monthly",
        "fact_market_fee_and_aum",
        "fact_nav_daily",
        "mart_fund_class_status",
        "mart_fund_panorama",
    }
)


# Columns left out of the prompt: they add length or invite mistakes.
HIDDEN_COLUMNS = frozenset(
    {
        # Internal keys and origin
        "class_key",
        "compartment_key",
        "fund_key",
        "source",
        # Raw rates with the sign of the source; the *_yield_* columns are positive
        "charged_expenses_rate",
        "depositary_fee_rate",
        "external_services_expenses_rate",
        "income_rate",
        "management_fee_rate",
        "other_charged_expenses_rate",
        "other_management_expenses_rate",
        # Calendar details
        "is_weekend",
        "iso_dow",
        "iso_week",
        "month_label",
    }
)
