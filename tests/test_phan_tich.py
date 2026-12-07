"""Unit, edge-case, and invariant tests for phan_tich_sql and phan_tich."""
import numpy as np
import pandas as pd
import pytest

from src.bien_do_co_phieu.lop_co_so import ProjectError
from src.bien_do_co_phieu.phan_tich import (
    phan_tich_do_nhay,
    phan_tich_theo_quy,
    tom_tat_pheu_sql,
    tong_hop,
    tra_loi_cau_hoi,
)
from src.bien_do_co_phieu.phan_tich_sql import (
    MarketSummary,
    PandasNumpyBackend,
    QuerySpec,
    SqliteBackend,
    StockRangeAnalyzer,
)


def make_sample_df() -> pd.DataFrame:
    """Tao tap du lieu gia lap gom 3 san va 2 nhom tai chinh."""
    rows = [
        # HOSE - ca_hai: VCB (median 2.0), BID (median 4.0) -> group med 3.0
        ("VCB", "2022-01-03", "HOSE", "ca_hai", 1.0),
        ("VCB", "2022-01-04", "HOSE", "ca_hai", 2.0),
        ("VCB", "2022-01-05", "HOSE", "ca_hai", 3.0),
        ("BID", "2022-01-03", "HOSE", "ca_hai", 4.0),
        # HOSE - chi_mot: TCB (median 1.0) -> spread HOSE = |3.0 - 1.0| = 2.0
        ("TCB", "2022-01-03", "HOSE", "chi_mot", 1.0),
        # HNX - ca_hai: SHS (5.0), chi_mot: PVS (2.0) -> spread 3.0
        ("SHS", "2022-02-01", "HNX", "ca_hai", 5.0),
        ("PVS", "2022-02-01", "HNX", "chi_mot", 2.0),
        # UPCOM - ca_hai: ABB (6.0), chi_mot: BSR (1.5) -> spread 4.5
        ("ABB", "2022-03-01", "UPCOM", "ca_hai", 6.0),
        ("BSR", "2022-03-01", "UPCOM", "chi_mot", 1.5),
    ]
    return pd.DataFrame(
        rows,
        columns=["ticker", "date", "market", "group", "range_pct"],
    )


def test_sqlite_matches_pandas_numpy_backend() -> None:
    """Bat bien: SqliteBackend va PandasNumpyBackend cho ket qua giong nhau."""
    df = make_sample_df()
    sql_res = StockRangeAnalyzer(SqliteBackend()).summarize(
        df, ["market", "group"]
    )
    pd_res = StockRangeAnalyzer(PandasNumpyBackend()).summarize(
        df, ["market", "group"]
    )
    pd.testing.assert_frame_equal(sql_res, pd_res)


def test_two_level_median_and_quartile_invariant() -> None:
    """Bat bien: q1 <= trung_vi <= q3 va nhan ban phien khong keo lech."""
    base = make_sample_df()
    # Nhan ban VCB len nhieu phien voi cung gia tri 2.0
    extra = pd.DataFrame(
        [
            ("VCB", f"2022-04-{d:02d}", "HOSE", "ca_hai", 2.0)
            for d in range(1, 10)
        ],
        columns=["ticker", "date", "market", "group", "range_pct"],
    )
    extended = pd.concat([base, extra], ignore_index=True)
    res_base = tong_hop(base, ["market", "group"])
    res_ext = tong_hop(extended, ["market", "group"])
    np.testing.assert_allclose(
        res_base["trung_vi_pct"].to_numpy(),
        res_ext["trung_vi_pct"].to_numpy(),
    )
    assert (res_ext["q1_pct"] <= res_ext["trung_vi_pct"]).all()
    assert (res_ext["trung_vi_pct"] <= res_ext["q3_pct"]).all()


def test_tra_loi_cau_hoi_public_api() -> None:
    """Kiem tra ham cong khai tra_loi_cau_hoi tinh dung san chenh lon nhat."""
    df = make_sample_df()
    ans = tra_loi_cau_hoi(df)
    assert ans["thi_truong_chenh_lon_nhat"] == "UPCOM"
    assert ans["thi_truong_hien_thi_phan_bo"] == "UPCoM"
    assert np.isclose(ans["chenh_lon_nhat_dpt"], 4.5)
    assert np.isclose(ans["chenh_hose_dpt"], 2.0)
    assert np.isclose(ans["chenh_hnx_dpt"], 3.0)
    assert np.isclose(ans["chenh_upcom_dpt"], 4.5)
    assert ans["so_ma"] == 7


def test_edge_empty_or_below_having_threshold_raises() -> None:
    """Ca bien 1: Bang rong hoac duoi nguong HAVING nem ProjectError."""
    df = make_sample_df()
    with pytest.raises(ProjectError):
        tong_hop(df.iloc[0:0], ["market"])
    with pytest.raises(ProjectError):
        SqliteBackend().run_pipeline(df, ["market"], min_sessions=10)


def test_edge_null_range_pct_filtered_by_sql_is_null() -> None:
    """Ca bien 2: Gia tri NULL/NaN bi loai boi SQL IS NOT NULL."""
    df = make_sample_df()
    null_row = pd.DataFrame(
        [("VCB", "2022-01-06", "HOSE", "ca_hai", np.nan)],
        columns=["ticker", "date", "market", "group", "range_pct"],
    )
    with_null = pd.concat([df, null_row], ignore_index=True)
    res_clean = tong_hop(df, ["market", "group"])
    res_null = tong_hop(with_null, ["market", "group"])
    pd.testing.assert_frame_equal(res_clean, res_null)


def test_edge_invalid_group_columns_and_sql_injection_blocked() -> None:
    """Ca bien 3: Cot khong hop le hoac ky tu la bi chan voi ProjectError."""
    df = make_sample_df()
    for bad_cols in [[], ["khong_ton_tai"], ["market; DROP TABLE prices"]]:
        with pytest.raises(ProjectError):
            tong_hop(df, bad_cols)


def test_special_methods_and_oop_contracts() -> None:
    """Kiem tra phuong thuc dac biet cua QuerySpec va MarketSummary."""
    q1 = QuerySpec("q", "SELECT 1 WHERE x = ?", (1,))
    q2 = QuerySpec("q", "SELECT 1 WHERE x = ?", (1,))
    assert q1 == q2
    assert hash(q1) == hash(q2)
    assert (q1 == "other") is False
    assert repr(q1).startswith("QuerySpec(")

    analyzer = StockRangeAnalyzer()
    summary = analyzer(make_sample_df(), ["market"])
    assert isinstance(summary, MarketSummary)
    assert len(summary) == 3
    with pytest.raises(IndexError):
        _ = summary[999]
    assert "sqlite" in repr(analyzer)


def test_clean_data_without_date_and_new_dates_supported() -> None:
    """Ham cong khai chay dung tren du lieu sach thieu date hoac nam khac."""
    no_date = make_sample_df().drop(columns=["date"])
    res_no_date = tong_hop(no_date, ["market"])
    assert len(res_no_date) == 3

    new_year = make_sample_df().copy()
    new_year["date"] = "2025-05-10"
    res_new_year = tong_hop(new_year, ["market", "group"])
    assert len(res_new_year) == 6


def test_storytelling_sensitivity_quarters_and_funnel() -> None:
    """Kiem tra phan tich do nhay, theo quy va phieu loc SQL."""
    df = make_sample_df()
    sens = phan_tich_do_nhay(df, nguong_list=[1])
    assert set(sens["market"]) == {"HOSE", "HNX", "UPCOM"}
    upcom_row = sens.loc[sens["market"] == "UPCOM"].iloc[0]
    assert np.isclose(upcom_row["chenh_dpt"], 4.5)

    quarterly = phan_tich_theo_quy(df)
    assert {"2022-Q1"}.issubset(set(quarterly["quarter"]))

    funnel = tom_tat_pheu_sql(df)
    assert funnel["so_phien_sach"] == len(df)
    assert funnel["so_phien_sach"] >= funnel["so_phien_nguong_20"]
    assert funnel["so_phien_nguong_20"] >= funnel["so_phien_nguong_60"]
