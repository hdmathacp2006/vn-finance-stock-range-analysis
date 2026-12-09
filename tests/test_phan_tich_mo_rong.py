"""Tests for SQL, PCA, K-Means/HAC, Nhat alignment, and config."""
from pathlib import Path

import pandas as pd
import pytest
import yaml

from src.bien_do_co_phieu import (
    lam_sach,
    nap_du_lieu,
    tong_hop,
    tra_loi_cau_hoi,
    ve_bieu_do,
)
from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.lop_co_so import ProjectError
from src.bien_do_co_phieu.phan_tich import (
    FINANCE_GROUPS,
    MARKET_GROUP,
    RangeAnalyzer,
    SqlRangeAnalyzer,
    UnsupervisedRangeAnalyzer,
    run_sql_analysis,
    run_statistical_inference,
    run_supervised_ml,
    run_unsupervised_analysis,
)

SAMPLE_CLEAN = Path("tests/du_lieu_mau/phien_sach_mau.csv")


def load_sample() -> pd.DataFrame:
    """Read the deterministic sample clean dataset for offline tests."""
    return pd.read_csv(SAMPLE_CLEAN)


def test_nhat_compatible_per_ticker_va_package_exports():
    assert callable(nap_du_lieu)
    assert callable(lam_sach)
    assert callable(tong_hop)
    assert callable(tra_loi_cau_hoi)
    assert callable(ve_bieu_do)

    df = load_sample()
    assert MARKET_GROUP == ["market", "group"]
    assert FINANCE_GROUPS == ["ca_hai", "chi_mot"]
    analyzer = RangeAnalyzer.from_config_path()
    nhat_style = RangeAnalyzer({"phan_tich": load_config()["phan_tich"]})
    assert nhat_style.settings["thi_truong"] == analyzer.markets
    pd.testing.assert_frame_equal(
        nhat_style.summarize(df, by=MARKET_GROUP),
        tong_hop(df, MARKET_GROUP),
    )
    analyzer.validate_ranges(df, MARKET_GROUP)
    tk = analyzer.per_ticker(df, ["market", "group"])
    assert list(tk.columns) == [
        "market",
        "group",
        "ticker",
        "median_pct",
        "so_phien",
    ]
    agg = analyzer.summarize_tickers(tk, ["market", "group"])
    assert {"so_ma", "so_phien", "median_pct", "q1_pct", "q3_pct"}.issubset(
        agg.columns
    )
    inf_df = run_statistical_inference(df, analyzer)
    ml_res = run_supervised_ml(df, analyzer)
    assert not inf_df.empty
    assert {"hoi_quy", "phan_loai"} == set(ml_res)


def test_sql_range_analyzer_ho_so_va_top_ma():
    df = load_sample()
    analyzer = RangeAnalyzer.from_config_path()
    sql_res = run_sql_analysis(df, analyzer)
    profile = sql_res["ho_so_san_nhom"]
    top_df = sql_res["top_ma_bien_do"]

    assert int(profile["so_phien_sql"].sum()) == 24
    assert int(profile["so_ma_sql"].sum()) == 12
    for _, sub in profile.groupby("market"):
        assert sub["ty_trong_phien_san_pct"].sum() == pytest.approx(100.0)

    upcom_top = top_df[
        (top_df["market"] == "UPCOM") & (top_df["hang_san"] == 1)
    ].iloc[0]
    assert upcom_top["ticker"] == "AAS"
    assert upcom_top["bien_do_tb_dpt"] == pytest.approx(7.0)

    sql_analyzer = SqlRangeAnalyzer(analyzer)
    assert "top_n=" in repr(sql_analyzer)
    with pytest.raises(ProjectError, match="empty table"):
        sql_analyzer.query_market_group_profile(df.iloc[0:0])
    with pytest.raises(ProjectError, match="top_n"):
        sql_analyzer.query_top_volatile_tickers(df, top_n=0)


def test_unsupervised_pca_scree_va_kmeans_hac():
    df = load_sample()
    analyzer = RangeAnalyzer.from_config_path()
    unsup = UnsupervisedRangeAnalyzer(analyzer)
    assert "max_clusters=" in repr(unsup)

    res1 = run_unsupervised_analysis(df, analyzer)
    res2 = run_unsupervised_analysis(df, analyzer)
    pd.testing.assert_frame_equal(res1["pca_diem"], res2["pca_diem"])
    pd.testing.assert_frame_equal(res1["phan_cum"], res2["phan_cum"])
    pd.testing.assert_frame_equal(res1["pca_scree"], res2["pca_scree"])
    pd.testing.assert_frame_equal(
        res1["chan_doan_cum"], res2["chan_doan_cum"]
    )

    scores = res1["pca_diem"]
    loadings = res1["pca_tai_trong"]
    scree = res1["pca_scree"]
    profile = res1["phan_cum"]
    diag = res1["chan_doan_cum"]
    assert len(scores) == 12
    assert scree["phuong_sai_tich_luy"].is_monotonic_increasing
    assert scree["phuong_sai_tich_luy"].iloc[-1] == pytest.approx(1.0)
    assert "so_phien" not in set(loadings["dac_trung"])
    assert profile["so_ma"].sum() == 12
    assert profile["trung_vi_bien_do_dpt"].is_monotonic_increasing
    assert {
        "k",
        "inertia",
        "silhouette_kmeans",
        "silhouette_hac_avg",
        "kmeans_hac_ari",
    }.issubset(diag.columns)
    assert diag["inertia"].is_monotonic_decreasing

    two_tickers = df[df["ticker"].isin(["HDB", "HCM"])]
    with pytest.raises(ProjectError, match="at least 3 tickers"):
        unsup.pca_projection(two_tickers)


def test_tra_loi_cau_hoi_mo_rong_va_h7_fallback(tmp_path):
    df = load_sample()
    ans = tra_loi_cau_hoi(df)
    assert ans["sql_so_phien_doi_chieu"] == 24
    assert ans["so_cum_toi_uu"] >= 2
    assert 0.0 < float(ans["pca_phuong_sai_2d"]) <= 1.0001
    assert -1.0 <= float(ans["silhouette_phan_cum"]) <= 1.0
    assert -1.0 <= float(ans["silhouette_hac_phan_cum"]) <= 1.0
    assert -1.0 <= float(ans["kmeans_hac_ari"]) <= 1.0
    assert float(ans["ty_le_phien_bien_do_cao_san_lon_nhat_pct"]) == (
        pytest.approx(50.0)
    )

    no_close = df.drop(columns=["close", "open"])
    paths = ve_bieu_do(no_close, tmp_path / "fallback_charts")
    assert len(paths) == 7
    assert paths[6].name == "h7_bien_doi_log_gia_bien_do.png"
    assert paths[6].read_bytes().startswith(b"\x89PNG")

    cfg = load_config()
    cfg["phan_tich"]["so_cum_toi_da"] = 1
    bad_cfg = tmp_path / "bad_clusters.yaml"
    bad_cfg.write_text(
        yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8"
    )
    with pytest.raises(ProjectError, match="so_cum_toi_da"):
        load_config(bad_cfg)

    cfg2 = load_config()
    cfg2["phan_tich"]["nguong_bien_do_cao"] = -1.0
    bad_thr = tmp_path / "bad_thr.yaml"
    bad_thr.write_text(
        yaml.safe_dump(cfg2, allow_unicode=True), encoding="utf-8"
    )
    with pytest.raises(ProjectError, match="nguong_bien_do_cao"):
        load_config(bad_thr)


def test_tra_loi_cau_hoi_bang_rong():
    df = load_sample().iloc[0:0]
    with pytest.raises(ProjectError, match="empty table"):
        tra_loi_cau_hoi(df)


def test_tra_loi_cau_hoi_thieu_cot():
    df = load_sample().drop(columns=["range_pct"])
    with pytest.raises(ProjectError, match="range_pct"):
        tra_loi_cau_hoi(df)


def test_tra_loi_cau_hoi_cot_toan_thieu():
    df = load_sample().assign(range_pct=pd.NA)
    with pytest.raises(ProjectError, match="entirely missing"):
        tra_loi_cau_hoi(df)


def test_tra_loi_cau_hoi_thieu_nhom():
    df = load_sample()
    only_both = df[df["group"] == "ca_hai"].copy()
    with pytest.raises(ProjectError, match="missing ca_hai or chi_mot"):
        tra_loi_cau_hoi(only_both)
