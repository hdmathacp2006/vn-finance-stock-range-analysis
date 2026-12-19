"""Gom cac bang da tinh thanh mot dau vao cho bo ve bieu do."""

from typing import NamedTuple

import pandas as pd

from .do_nhay import RangeSensitivity
from .doi_chieu import ReportChecks
from .phan_ra_hf import HfSubgroupAnalyzer
from .phan_tich import AnalysisResult


class ChartData(NamedTuple):
    """Cac bang ma `ChartRenderer.render` chi doc de ve, khong tinh lai.

    Duong chinh dung `baseline`, `sensitivity`, `quarterly`, `subgroups` va
    `hf_tickers`. Duong du lieu chi co cot `group` dung `levels` va `gaps`.

    Tham so:
        baseline: Bang so sanh hai danh muc theo san.
        sensitivity: Bang truoc/sau khi tach ma uu tien, hoac None neu thieu nhan.
        quarterly: Bang chenh lech hai danh muc theo quy, hoac None.
        subgroups: Bang tong hop ba nhom con Hugging Face, hoac None.
        hf_tickers: Diem tung ma Hugging Face de ve cham, hoac None.
        levels: Bang muc theo san va nhom (duong du lieu chi co `group`).
        gaps: Bang do nhay theo nhom (duong du lieu chi co `group`).
    Tra ve:
        Doi tuong ChartData bat bien.
    Ngoai le:
        Khong co.
    """

    baseline: pd.DataFrame | None = None
    sensitivity: pd.DataFrame | None = None
    quarterly: pd.DataFrame | None = None
    subgroups: pd.DataFrame | None = None
    hf_tickers: pd.DataFrame | None = None
    levels: pd.DataFrame | None = None
    gaps: pd.DataFrame | None = None

    @property
    def group_only(self) -> bool:
        """Cho biet du lieu thuoc duong chi co cot `group`.

        Tham so:
            Khong co.
        Tra ve:
            True khi chi co bang muc va do nhay theo nhom.
        Ngoai le:
            Khong co.
        """
        return self.baseline is None and self.levels is not None


def prepare_chart_data(
    df: pd.DataFrame,
    checks: ReportChecks,
    *,
    result: AnalysisResult | None = None,
    quarterly: pd.DataFrame | None = None,
    hf_subgroups: pd.DataFrame | None = None,
) -> ChartData:
    """Lay bang co san hoac goi dung phep tinh nghiep vu cho bang con thieu.

    Tham so:
        df: Bang phien sach.
        checks: Bo doi chieu dung chung voi buoc phan tich.
        result: Ket qua phan tich da co; khi co thi khong tinh lai bang nao.
        quarterly: Bang theo quy tinh san (bo qua neu da co `result`).
        hf_subgroups: Bang nhom con HF tinh san (bo qua neu da co `result`).
    Tra ve:
        ChartData day du cho `ChartRenderer.render`.
    Ngoai le:
        ProjectError: Du lieu, nhan hoac nhom con khong hop le.
    """
    analyzer = checks.analyzer
    if "subgroup" not in df:
        return ChartData(levels=analyzer.group_levels(df), gaps=analyzer.sensitivity(df))
    stocks = None
    hf_tickers = None
    if result is None:
        stocks = checks.stocks(df)
        catalogs = checks.tables(df, stocks=stocks)
    else:
        catalogs = result.catalogs
        quarterly = result.tables["b14"]
        hf_subgroups = result.tables.get("b10")
        hf_tickers = result.hf_tickers
    baseline, review, sensitivity = catalogs
    if quarterly is None and "date" in df:
        quarterly = RangeSensitivity(analyzer, checks).quarterly_catalogs(df, stocks)
    if review is not None and baseline["so_ma_hf"].sum():
        hf = HfSubgroupAnalyzer(analyzer, checks)
        if hf_tickers is None:
            hf_tickers = hf.ticker_subgroups(df, stocks)
        if hf_subgroups is None or hf_subgroups.empty:
            hf_subgroups = hf.summarize_subgroups(df, tickers=hf_tickers)
    else:
        hf_tickers = hf_subgroups = None
    return ChartData(baseline, sensitivity, quarterly, hf_subgroups, hf_tickers)
