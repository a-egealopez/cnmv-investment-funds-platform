"""Pydantic response models: the public contract of the API."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class Health(BaseModel):
    status: str = Field(description="Always `ok` while the API is up.", examples=["ok"])
    version: str = Field(description="Release version.", examples=["2.0.0"])
    commit: str = Field(
        description="Commit the image was built from; `dev` in a local run.",
        examples=["sha-32ca2be"],
    )


class Meta(BaseModel):
    as_of_period: str = Field(
        description="Data cut-off month (YYYYMM).", examples=["202608"]
    )
    as_of_date: date = Field(
        description="Last day with NAV data up to the cut-off.", examples=["2026-08-31"]
    )
    built_at: datetime = Field(
        description="When the Gold layer was built.",
        examples=["2026-12-15T15:00:00Z"],
    )
    total_aum_managed: float = Field(
        description="Total assets under management at the cut-off, in EUR.",
        examples=[493000000000.0],
    )
    n_manager_groups_active: int = Field(
        description="Management groups with assets in the cut-off month.", examples=[80]
    )
    n_funds_active: int = Field(
        description="Funds with at least one active share class at the cut-off.",
        examples=[1650],
    )
    n_months: int = Field(
        description="Months of history up to the cut-off.", examples=[80]
    )


class BuildStatus(BaseModel):
    as_of_period: str = Field(
        description="Data cut-off month (YYYYMM).", examples=["202608"]
    )
    built_at: datetime = Field(
        description="When the Gold layer was built.",
        examples=["2026-12-15T15:00:00Z"],
    )
    tests_total: int | None = Field(
        description=(
            "dbt data tests run in that build; null if Gold was rebuilt without "
            "running every test."
        ),
        examples=[297],
    )
    tests_passed: int | None = Field(
        description="Tests that passed; null as in `tests_total`.", examples=[296]
    )
    tests_warned: int | None = Field(
        description=(
            "Tests that found something to review but do not stop the pipeline; null "
            "as in `tests_total`."
        ),
        examples=[1],
    )


class FundMetrics(BaseModel):
    ret_1y: float = Field(
        description="Return over the last 52 weeks, as a fraction.",
        examples=[0.03],
    )
    vol_1y: float = Field(
        description="Annualised volatility over the last 52 weeks.",
        examples=[0.01],
    )
    max_drawdown_1y: float = Field(
        description="Largest fall from a peak in the last 52 weeks, as a positive fraction.",
        examples=[0.005],
    )
    cagr_3y: float = Field(
        description="3-year annualised return, as a fraction (0.05 is 5 %).",
        examples=[0.05],
    )
    vol_3y: float = Field(
        description="3-year annualised volatility.",
        examples=[0.02],
    )
    max_drawdown_3y: float = Field(
        description="Largest fall from a peak in 3 years, as a positive fraction.",
        examples=[0.02],
    )
    sortino_3y: float = Field(
        description="3-year Sortino ratio: return above the risk-free rate per unit of downside risk.",
        examples=[1.9],
    )
    cagr_5y: float | None = Field(
        description="5-year annualised return; null without 5 years of clean history.",
        examples=[0.04],
    )
    vol_5y: float | None = Field(
        description="5-year annualised volatility; null without 5 years of clean history.",
        examples=[0.03],
    )
    max_drawdown_5y: float | None = Field(
        description="Largest fall from a peak in 5 years; null without 5 years of clean history.",
        examples=[0.06],
    )
    sortino_5y: float | None = Field(
        description="5-year Sortino ratio; null without 5 years of clean history.",
        examples=[1.2],
    )
    srri_like_class: int = Field(
        description="Risk class from 1 to 7, similar to the SRRI but over 3 years.",
        examples=[3],
    )
    sortino_status_3y: str = Field(
        description="`ok`, or why the 3-year Sortino is not used for ranking.",
        examples=["ok"],
    )
    aum: float = Field(
        description="Assets of the whole fund at the cut-off, in EUR.",
        examples=[250000000.0],
    )
    participants: int = Field(
        description="Investors in the whole fund at the cut-off.", examples=[8400]
    )


class PeerPosition(BaseModel):
    n_peers: int = Field(
        description="Ranked funds in the same category, this one included.",
        examples=[155],
    )
    peer_percentile: float = Field(
        description="Position by 3-year Sortino, from 1 (best) to 100.", examples=[12]
    )
    peer_quartile: int = Field(
        description="Quartile, from 1 (best) to 4.", examples=[1]
    )
    star_rating: int = Field(
        description="Stars from 1 to 5 (best). Not an official or Morningstar rating.",
        examples=[4],
    )


class Fund(BaseModel):
    as_of_period: str = Field(
        description="Data cut-off month (YYYYMM).", examples=["202608"]
    )
    fund_id: str = Field(
        description="CNMV registration number and compartment number.",
        examples=["9990-0"],
    )
    display_name: str = Field(
        description="Fund name, with the compartment name if it has several.",
        examples=["EXAMPLE FIXED INCOME, FI"],
    )
    manager_name: str = Field(
        description="Management company.", examples=["EXAMPLE ASSET MANAGEMENT, SGIIC"]
    )
    manager_group_name: str = Field(
        description="Group the management company belongs to.",
        examples=["EXAMPLE GROUP"],
    )
    depositary_name: str = Field(
        description="Institution that holds the fund's assets.",
        examples=["EXAMPLE BANK, S.A."],
    )
    vocation: str = Field(
        description="CNMV investment category, in Spanish.",
        examples=["Renta Fija Euro"],
    )
    is_active: bool = Field(
        description="Whether any share class is active at the cut-off.", examples=[True]
    )
    is_in_panorama: bool = Field(
        description="Whether the fund can be compared with its peers.", examples=[True]
    )
    default_class_number: int = Field(
        description=(
            "Share class to show first: the representative one, else the lowest-numbered "
            "active one, else the lowest-numbered."
        ),
        examples=[1],
    )
    status: str | None = Field(
        description=(
            "`in_panorama`, or why the default class has no comparable metrics."
        ),
        examples=["in_panorama"],
    )
    status_reason: str | None = Field(
        description="Detail of the status, if any.", examples=[None]
    )
    metrics: FundMetrics | None = Field(
        description=(
            "Metrics of the representative class; null if the fund cannot be compared."
        )
    )
    peers: PeerPosition | None = Field(
        description=(
            "Position among funds of the same category; null if the fund is not ranked."
        )
    )


class PeerFund(BaseModel):
    fund_id: str = Field(
        description="CNMV registration number and compartment number.",
        examples=["9990-0"],
    )
    display_name: str = Field(
        description="Fund name, with the compartment name if it has several.",
        examples=["EXAMPLE FIXED INCOME, FI"],
    )
    peer_percentile: float = Field(
        description="Position by 3-year Sortino, from 1 (best) to 100.", examples=[12]
    )
    cagr_3y: float = Field(description="3-year annualised return.", examples=[0.05])
    vol_3y: float = Field(description="3-year annualised volatility.", examples=[0.02])
    max_drawdown_3y: float = Field(
        description="Largest fall from a peak in 3 years, as a positive fraction.",
        examples=[0.02],
    )
    sortino_3y: float = Field(description="3-year Sortino ratio.", examples=[1.9])


class FundPeers(BaseModel):
    as_of_period: str = Field(
        description="Data cut-off month (YYYYMM).", examples=["202608"]
    )
    fund_id: str = Field(
        description="CNMV registration number and compartment number.",
        examples=["9990-0"],
    )
    vocation: str = Field(
        description="CNMV investment category that defines the group, in Spanish.",
        examples=["Renta Fija Euro"],
    )
    count: int = Field(description="Number of funds in the group.", examples=[155])
    items: list[PeerFund] = Field(
        description=(
            "Ranked funds of the category, best first, including this one. Empty if "
            "the fund is not ranked."
        )
    )


class PeerGrowthPoint(BaseModel):
    week_end_date: date = Field(
        description="Sunday that closes the week.", examples=["2026-08-30"]
    )
    median_index: float = Field(
        description="Median growth of the peers since the base week, which is 100.",
        examples=[136.8],
    )
    n_funds: int = Field(
        description="Peers with a NAV both that week and in the base week.",
        examples=[236],
    )


class PeerGrowth(BaseModel):
    as_of_period: str = Field(
        description="Data cut-off month (YYYYMM).", examples=["202608"]
    )
    fund_id: str = Field(
        description="CNMV registration number and compartment number.",
        examples=["9990-0"],
    )
    vocation: str = Field(
        description="CNMV investment category that defines the group, in Spanish.",
        examples=["Renta Fija Euro"],
    )
    since: date = Field(description="Base week requested.", examples=["2021-09-05"])
    count: int = Field(description="Number of weeks.", examples=[262])
    items: list[PeerGrowthPoint] = Field(
        description=(
            "Weekly median, oldest first. Empty if the fund is not ranked or no peer "
            "has a NAV in the base week."
        )
    )


class SourceFile(BaseModel):
    source: str = Field(description="`cnmv` or `ecb`.", examples=["cnmv"])
    source_key: str = Field(
        description="Month of the CNMV file, or ECB series key.", examples=["202608"]
    )
    period: str | None = Field(
        description="Month the file covers (YYYYMM); null for the ECB series.",
        examples=["202608"],
    )
    file_name: str = Field(
        description="Name of the stored file.", examples=["cnmv_202608.zip"]
    )
    url: str = Field(
        description="Official address the file was downloaded from.",
        examples=["https://www.cnmv.es/webservices/verdocumento/ver?e=example"],
    )
    sha256: str = Field(
        description="SHA-256 of the file as downloaded.", examples=["f43558a8…"]
    )
    downloaded_at: datetime = Field(
        description="When the file was downloaded.", examples=["2026-11-14T14:42:22Z"]
    )


class FundSources(BaseModel):
    as_of_period: str = Field(
        description="Data cut-off month (YYYYMM).", examples=["202608"]
    )
    fund_id: str = Field(
        description="CNMV registration number and compartment number.",
        examples=["9990-0"],
    )
    count: int = Field(description="Number of files.", examples=[81])
    items: list[SourceFile] = Field(
        description=(
            "CNMV files of the months the fund reports, latest first, then the €STR "
            "file. Each CNMV file covers every fund."
        )
    )


class FundSearchItem(BaseModel):
    fund_id: str = Field(
        description="CNMV registration number and compartment number.",
        examples=["9990-0"],
    )
    display_name: str = Field(
        description="Fund name, with the compartment name if it has several.",
        examples=["EXAMPLE FIXED INCOME, FI"],
    )
    manager_group_name: str = Field(
        description="Group the management company belongs to.",
        examples=["EXAMPLE GROUP"],
    )
    vocation: str = Field(
        description="CNMV investment category, in Spanish.",
        examples=["Renta Fija Euro"],
    )
    is_active: bool = Field(
        description="Whether any share class is active at the cut-off.", examples=[True]
    )
    is_in_panorama: bool = Field(
        description="Whether the fund can be compared with its peers.", examples=[True]
    )


class FundSearch(BaseModel):
    as_of_period: str = Field(
        description="Data cut-off month (YYYYMM).", examples=["202608"]
    )
    count: int = Field(
        description="Number of funds returned, at most `limit`.", examples=[1]
    )
    items: list[FundSearchItem] = Field(
        description="Matching funds: active first, then by assets under management."
    )


class ShareClass(BaseModel):
    class_number: int = Field(
        description="Number of the share class within the fund.", examples=[1]
    )
    class_name: str = Field(
        description="Class name as reported to the CNMV.", examples=["CLASE A"]
    )
    isin: str = Field(
        description="ISIN; not always unique within a fund.", examples=["ES0999000010"]
    )
    class_currency_code: str = Field(
        description="Currency of the NAV.", examples=["EUR"]
    )
    is_active: bool = Field(
        description="Whether the class is active at the cut-off.", examples=[True]
    )
    is_representative: bool = Field(
        description="Whether the fund is compared with its peers through this class.",
        examples=[True],
    )
    status: str | None = Field(
        description="`in_panorama`, or why the class has no comparable metrics.",
        examples=["in_panorama"],
    )
    status_reason: str | None = Field(
        description="Detail of the status, if any.", examples=[None]
    )
    total_expense_ratio_rate: float | None = Field(
        description=(
            "Expense ratio published by the CNMV for one quarter, not annualised, as "
            "a fraction (0.0045 is 0.45 %)."
        ),
        examples=[0.0045],
    )
    total_expense_ratio_date: date | None = Field(
        description="Last day of the quarter the expense ratio refers to.",
        examples=["2026-06-30"],
    )


class ShareClassList(BaseModel):
    as_of_period: str = Field(
        description="Data cut-off month (YYYYMM).", examples=["202608"]
    )
    fund_id: str = Field(
        description="CNMV registration number and compartment number.",
        examples=["9990-0"],
    )
    count: int = Field(description="Number of share classes.", examples=[3])
    items: list[ShareClass] = Field(
        description="Every class of the fund, active or not, by class number."
    )


class ShareClassDetail(ShareClass):
    as_of_period: str = Field(
        description="Data cut-off month (YYYYMM).", examples=["202608"]
    )
    fund_id: str = Field(
        description="CNMV registration number and compartment number.",
        examples=["9990-0"],
    )


class NavPoint(BaseModel):
    week_end_date: date = Field(
        description="Sunday that closes the week.", examples=["2026-08-30"]
    )
    nav: float = Field(
        description="Last weekday NAV of the week, in the class currency.",
        examples=[10.25],
    )


class ClassNav(BaseModel):
    as_of_period: str = Field(
        description="Data cut-off month (YYYYMM).", examples=["202608"]
    )
    fund_id: str = Field(
        description="CNMV registration number and compartment number.",
        examples=["9990-0"],
    )
    class_number: int = Field(
        description="Number of the share class within the fund.", examples=[1]
    )
    count: int = Field(description="Number of weeks with a NAV.", examples=[348])
    items: list[NavPoint] = Field(
        description="Weekly NAV, oldest first. Weeks without a NAV are left out."
    )


class EstrPoint(BaseModel):
    week_end_date: date = Field(
        description="Sunday that closes the week.", examples=["2026-08-30"]
    )
    estr_date: date = Field(
        description="Day the index value refers to: the last one published by then.",
        examples=["2026-08-28"],
    )
    estr_index: float = Field(
        description="Compounded €STR index published by the ECB.", examples=[109.68]
    )


class EstrIndex(BaseModel):
    as_of_period: str = Field(
        description="Data cut-off month (YYYYMM).", examples=["202608"]
    )
    count: int = Field(description="Number of weeks.", examples=[349])
    items: list[EstrPoint] = Field(description="Weekly index, oldest first.")


class WatchlistItem(BaseModel):
    rnk: int = Field(description="Position in the watchlist; 1 is best.", examples=[1])
    fund_id: str = Field(
        description="CNMV registration number and compartment number.",
        examples=["9990-0"],
    )
    display_name: str = Field(
        description="Fund name, with the compartment name if it has several.",
        examples=["EXAMPLE FIXED INCOME, FI"],
    )
    vocation: str = Field(
        description="CNMV investment category, in Spanish.",
        examples=["Renta Fija Euro"],
    )
    cagr_3y: float = Field(
        description="3-year annualised return, as a fraction (0.05 is 5 %).",
        examples=[0.05],
    )
    max_drawdown_3y: float = Field(
        description=(
            "Largest fall from a peak in 3 years, as a positive fraction "
            "(0.02 is a 2 % fall)."
        ),
        examples=[0.02],
    )
    sortino_3y: float = Field(
        description=(
            "3-year Sortino ratio: return above the risk-free rate per unit of "
            "downside risk."
        ),
        examples=[1.9],
    )


class Watchlist(BaseModel):
    as_of_period: str = Field(
        description="Data cut-off month (YYYYMM).", examples=["202608"]
    )
    count: int = Field(description="Number of funds selected.", examples=[20])
    items: list[WatchlistItem] = Field(
        description=(
            "Selected funds, best rank first. The rank compares each fund with its "
            "own category, so Sortino values are not in order."
        )
    )
