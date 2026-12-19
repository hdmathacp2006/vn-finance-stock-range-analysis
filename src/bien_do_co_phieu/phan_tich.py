"""Thong ke bien do hai cap, do nhay theo quy va leave-one-out."""
from typing import NamedTuple

import pandas as pd

from .do_nhay import MARKET_GROUP, RangeSensitivity
from .doi_chieu import CatalogTables, ReportChecks
from .lop_co_so import order_markets

from .phan_ra_hf import HfSubgroupAnalyzer as HfSubgroupAnalyzer
from .thong_ke import RangeAnalyzer as RangeAnalyzer

__all__ = [
    "AnalysisResult",
    "analyze_sessions",
    "HfSubgroupAnalyzer",
    "RangeAnalyzer",
    "ReportChecks",
    "tong_hop",
    "tra_loi_cau_hoi",
]


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tong hop so lieu theo cac cot duoc chi dinh.

    Tham so:
        df: bang du lieu da lam sach.
        theo: danh sach ten cot dung de nhom.

    Tra ve:
        Bang moi, moi dong la mot nhom, kem cac cot thong ke mo ta.

    Ngoai le:
        ProjectError: khi thieu cot trong `theo` hoac du lieu loi.
    """
    return RangeAnalyzer.from_config_path().summarize(df, theo)


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tra loi cau hoi nghien cuu tu trung vi tinh qua hai cap.

    Tham so:
        df: bang du lieu da lam sach.

    Tra ve:
        Tu dien chi so tra loi cau hoi phan tich.

    Ngoai le:
        ProjectError: khi du lieu khong du de so sanh.
    """
    return ReportChecks(RangeAnalyzer.from_config_path()).answer(df)


class AnalysisResult(NamedTuple):
    """Tap hop ket qua cua mot dau vao duy nhat.

    Tham so:
        catalogs: Ba bang doi chieu.
        tables: Cac bang bo tro theo ma so.
        metrics: Chi so rut tu cac bang.
        hf_tickers: Bang tung ma de ve diem tren hinh HF.
    Tra ve:
        Ket qua de ban giao cho tang xuat va ve.
    Ngoai le:
        Khong co.
    """

    catalogs: CatalogTables
    tables: dict[str, pd.DataFrame]
    metrics: dict[str, object]
    hf_tickers: pd.DataFrame | None


def analyze_sessions(clean: pd.DataFrame, checks: ReportChecks) -> AnalysisResult:
    """Tinh cac bang tren cung mau phien, khong ghi tep.

    Tham so:
        clean: Bang phien sach cua CLI.
        checks: Bo doi chieu da ghep voi bo tinh hai cap.
    Tra ve:
        Cac bang va chi so cua lan tinh hien tai.
    Ngoai le:
        ProjectError: Nhan hoac du lieu khong hop le.
    """
    analyzer = checks.analyzer
    sensitivity = RangeSensitivity(analyzer, checks)
    stocks = checks.stocks(clean)
    catalogs = checks.tables(clean, stocks=stocks)
    baseline = catalogs.baseline
    analyzer.validate_classification(clean)
    groups = clean[["ticker", "group"]].drop_duplicates()
    tickers = stocks.merge(groups, on="ticker", validate="one_to_one")
    tickers = tickers.rename(columns={"range_pct": "median_pct"})[
        ["market", "group", "subgroup", "ticker", "median_pct", "so_phien"]
    ].sort_values(["market", "group", "subgroup", "ticker"]).reset_index(drop=True)
    levels = analyzer.summarize_tickers(tickers, MARKET_GROUP)
    gaps = analyzer.differences(levels)
    tables = {
        "b1": levels,
        "b2": gaps,
        "b3": analyzer.summarize_tickers(tickers, ["market", "subgroup"]),
        "b4": sensitivity.sensitivity(clean, tickers),
        "b7": tickers,
        "b8": sensitivity.quarterly_summary(clean),
        "b13": checks.weighting_sensitivity(clean, stocks=stocks, baseline=baseline),
        "b14": sensitivity.quarterly_catalogs(clean, stocks),
        "b15": sensitivity.leave_one_out_catalogs(stocks, baseline),
    }
    valid = gaps.dropna(subset=["chenh_dpt"])
    if valid.empty:
        tables["b9"] = pd.DataFrame(columns=[
            "market", "nhan_san", "ticker", "group", "median_ma_pct", "so_phien",
            "chenh_goc_dpt", "chenh_moi_dpt", "thay_doi_dpt", "giu_nguyen_dau",
        ])
    else:
        ordered = order_markets(valid["market"], analyzer.markets)
        values = valid.set_index("market").loc[ordered, "chenh_dpt"]
        market = values.abs().idxmax()
        tables["b9"] = sensitivity.leave_one_out_tickers(
            tickers.loc[tickers["market"].eq(market)].sort_values(["group", "ticker"]),
            float(values.loc[market]),
        )
    metrics = checks.answer(catalogs)
    hf_tickers = None
    if catalogs.review is not None and not checks.members(stocks, "hf").empty:
        hf = HfSubgroupAnalyzer(analyzer, checks)
        hf_tickers = hf.ticker_subgroups(clean, stocks)
        tables["b10"] = hf.summarize_subgroups(clean, tickers=hf_tickers)
        metrics.update(hf.summary_metrics(clean, table=tables["b10"]))
    metrics.update(HfSubgroupAnalyzer.quarterly_summary_metrics(tables["b14"]))
    return AnalysisResult(catalogs, tables, metrics, hf_tickers)
