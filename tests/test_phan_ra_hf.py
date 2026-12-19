"""Kiem thu phan ra nhom con Hugging Face va bo tung ma hai danh muc bang so tinh tay."""
import pandas as pd

from src.bien_do_co_phieu.do_nhay import RangeSensitivity
from src.bien_do_co_phieu.phan_tich import HfSubgroupAnalyzer, RangeAnalyzer, ReportChecks


def hf_frame(rows: list[tuple]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=[
        "ticker", "date", "close", "market", "group", "subgroup",
        "industry", "sector", "range_pct",
    ])


def test_hf_khong_co_nhom_dong_thuan_khac_chenh_bang_khong() -> None:
    """Khong co nhom dong thuan thi chenh khuyet, khong bi doi thanh 0."""
    df = hf_frame([
        ("BDS1", "2022-01-03", 15000.0, "HOSE", "chi_mot", "chi_hugging_face",
         "Bất động sản", "Finance", 4.0),
        ("KH1", "2022-01-03", 8000.0, "HOSE", "chi_mot", "chi_hugging_face",
         "Xây dựng", "Finance", 8.0),
    ])
    analyzer = HfSubgroupAnalyzer(RangeAnalyzer.from_config_path())
    table = analyzer.summarize_subgroups(df).set_index("nhom_hf")
    assert table["chenh_voi_dong_thuan_dpt"].isna().all()
    metrics = analyzer.summary_metrics(df, table=table.reset_index())
    assert metrics["hf_chenh_bds_chi_hf_dpt_hose"] == "khong_du_du_lieu"
    assert metrics["hf_chenh_khac_chi_hf_dpt_hose"] == "khong_du_du_lieu"


def test_hf_dung_bang_da_xac_minh_va_gia_dong_cua_khuyet() -> None:
    df = hf_frame([
        ("DT1", "2022-01-03", 10000.0, "HOSE", "ca_hai", "ca_hai", "Ngân hàng", "Finance", 2.0),
        ("DT1", "2022-01-04", 14000.0, "HOSE", "ca_hai", "ca_hai", "Ngân hàng", "Finance", 4.0),
        ("KH1", "2022-01-03", float("nan"), "HOSE", "chi_mot", "chi_hugging_face",
         "Xây dựng", "Finance", 8.0),
        ("KH1", "2022-01-04", float("inf"), "HOSE", "chi_mot", "chi_hugging_face",
         "Xây dựng", "Finance", 6.0),
    ])
    analyzer = HfSubgroupAnalyzer(RangeAnalyzer.from_config_path())
    calls: list[list[str]] = []
    original = analyzer.analyzer.per_ticker

    def record(frame: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        calls.append(by)
        return original(frame, by)

    analyzer.analyzer.per_ticker = record  # type: ignore[method-assign]
    stocks = analyzer.checks.stocks(df)
    assert len(calls) == 1
    tickers = analyzer.ticker_subgroups(df, stocks).set_index("ticker")
    assert len(calls) == 1
    assert tickers.loc["DT1", "median_pct"] == 3.0 and tickers.loc["DT1", "so_phien"] == 2
    assert tickers.loc["DT1", "med_close"] == 12000.0
    assert pd.isna(tickers.loc["KH1", "med_close"])
    assert analyzer.close_medians(df.drop(columns="close")).empty


def test_leave_one_out_danh_muc_bo_ma_cuoi_cua_mot_danh_muc() -> None:
    """Bo ma cuoi cua danh muc HF: hieu sau khuyet, ma chung bi bo khoi ca hai."""
    stocks = pd.DataFrame({
        "market": ["HOSE"] * 3,
        "ticker": ["A", "B", "C"],
        "subgroup": ["ca_hai", "chi_mendeley", "chi_hugging_face"],
        "range_pct": [2.0, 6.0, 10.0],
        "so_phien": [5, 5, 5],
    })
    checks = ReportChecks(RangeAnalyzer.from_config_path())
    sensitivity = RangeSensitivity(checks.analyzer, checks)
    baseline = checks.tables(stocks.assign(range_pct=stocks["range_pct"]), stocks=stocks).baseline
    assert baseline.loc[0, "chenh_nguon_dpt"] == 4.0 - 6.0
    out = sensitivity.leave_one_out_catalogs(stocks, baseline).set_index("ticker")
    assert out.loc["A", "so_ma_mendeley_sau"] == 1 and out.loc["A", "so_ma_hf_sau"] == 1
    assert out.loc["A", "chenh_moi_dpt"] == 6.0 - 10.0
    assert out.loc["C", "so_ma_hf_sau"] == 1
    assert out.loc["C", "chenh_moi_dpt"] == 4.0 - 2.0

    last = stocks.loc[stocks["ticker"].ne("A")]
    base = checks.tables(last, stocks=last).baseline
    out = sensitivity.leave_one_out_catalogs(last, base).set_index("ticker")
    assert out.loc["B", "so_ma_mendeley_sau"] == 0
    assert pd.isna(out.loc["B", "chenh_moi_dpt"]) and pd.isna(out.loc["B", "giu_nguyen_dau"])
    assert pd.isna(out.loc["C", "chenh_moi_dpt"])


def test_quarterly_catalogs_tinh_moi_theo_tung_quy() -> None:
    """Moi quy tinh moi trung vi theo ma va giu khuyet khi thieu mot danh muc."""
    df = hf_frame([
        ("A", "2021-07-01", 10000.0, "HOSE", "ca_hai", "ca_hai", "Ngân hàng", "Finance", 1.0),
        ("A", "2021-07-02", 10000.0, "HOSE", "ca_hai", "ca_hai", "Ngân hàng", "Finance", 3.0),
        ("B", "2021-07-01", 10000.0, "HOSE", "chi_mot", "chi_mendeley",
         "Ngân hàng", "Retail", 6.0),
        ("C", "2021-07-01", 10000.0, "HOSE", "chi_mot", "chi_hugging_face",
         "Bất động sản", "Finance", 10.0),
        ("A", "2021-10-01", 10000.0, "HOSE", "ca_hai", "ca_hai", "Ngân hàng", "Finance", 8.0),
        ("B", "2021-10-01", 10000.0, "HOSE", "chi_mot", "chi_mendeley",
         "Ngân hàng", "Retail", 10.0),
        ("C", "2021-10-01", 10000.0, "HOSE", "chi_mot", "chi_hugging_face",
         "Bất động sản", "Finance", 4.0),
        ("B", "2022-01-03", 10000.0, "HOSE", "chi_mot", "chi_mendeley",
         "Ngân hàng", "Retail", 5.0),
    ])
    checks = ReportChecks(RangeAnalyzer.from_config_path())
    out = RangeSensitivity(checks.analyzer, checks).quarterly_catalogs(df)
    by_q = out.set_index("quarter")
    assert by_q.loc["2021Q3", "mendeley_pct"] == 4.0
    assert by_q.loc["2021Q3", "hf_pct"] == 6.0
    assert by_q.loc["2021Q3", "chenh_nguon_dpt"] == -2.0
    assert by_q.loc["2021Q4", "mendeley_pct"] == 9.0
    assert by_q.loc["2021Q4", "hf_pct"] == 6.0
    assert by_q.loc["2021Q4", "chenh_nguon_dpt"] == 3.0
    assert by_q.loc["2022Q1", "so_ma_mendeley"] == 1
    assert by_q.loc["2022Q1", "so_ma_hf"] == 0
    assert pd.isna(by_q.loc["2022Q1", "chenh_nguon_dpt"])
