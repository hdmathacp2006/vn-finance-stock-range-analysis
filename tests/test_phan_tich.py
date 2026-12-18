"""Doi chieu ket qua phan tich voi mot bang nho da tinh tay."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.bien_do_co_phieu.bieu_do import ve_bieu_do
from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.lop_co_so import (
    ProjectError,
    order_markets,
    read_json_mapping,
    write_json_mapping,
)
from src.bien_do_co_phieu.phan_tich import (
    HfSubgroupAnalyzer,
    RangeAnalyzer,
    ReportChecks,
    tong_hop,
    tra_loi_cau_hoi,
)


@pytest.fixture
def sessions() -> pd.DataFrame:
    """Tao mau co so phien lech nhau giua cac ma va mot san thieu nhom."""
    return pd.DataFrame(
        [
            ("A", "HOSE", "ca_hai", 1),
            ("A", "HOSE", "ca_hai", 3),
            ("A", "HOSE", "ca_hai", 5),
            ("B", "HOSE", "ca_hai", 9),
            ("C", "HOSE", "chi_mot", 8),
            ("C", "HOSE", "chi_mot", 10),
            ("D", "HNX", "ca_hai", 2),
        ],
        columns=["ticker", "market", "group", "range_pct"],
    )


def test_tong_hop_equal_weight_and_quartiles(sessions: pd.DataFrame) -> None:
    original = sessions.copy(deep=True)
    result = tong_hop(sessions, ["market", "group"])
    row = result.set_index(["market", "group"]).loc[("HOSE", "ca_hai")]
    assert row["so_ma"] == 2
    assert row["so_phien"] == 4
    assert row["median_pct"] == 6
    assert row["q1_pct"] == 4.5
    assert row["q3_pct"] == 7.5
    pd.testing.assert_frame_equal(sessions, original)


def test_tong_hop_group_by_one_column(sessions: pd.DataFrame) -> None:
    row = tong_hop(sessions, ["group"]).set_index("group").loc["ca_hai"]
    assert row["so_ma"] == 3
    assert row["median_pct"] == 3


def test_tong_hop_empty_table(sessions: pd.DataFrame) -> None:
    with pytest.raises(ProjectError, match="empty table"):
        tong_hop(sessions.iloc[:0], ["market"])


def test_tong_hop_missing_column(sessions: pd.DataFrame) -> None:
    with pytest.raises(ProjectError, match="ticker"):
        tong_hop(sessions.drop(columns="ticker"), ["market"])


def test_tong_hop_all_missing_column(sessions: pd.DataFrame) -> None:
    with pytest.raises(ProjectError, match="range_pct"):
        tong_hop(sessions.assign(range_pct=pd.NA), ["market"])


@pytest.mark.parametrize("value", [float("inf"), -1, "3", True, 1j])
def test_tong_hop_invalid_range(sessions: pd.DataFrame, value: object) -> None:
    with pytest.raises(ProjectError, match="range_pct"):
        tong_hop(sessions.assign(range_pct=value), ["market"])


@pytest.mark.parametrize("columns", [[], ["market", "market"], ["ticker"]])
def test_tong_hop_invalid_grouping(
    sessions: pd.DataFrame, columns: list[str],
) -> None:
    with pytest.raises(ProjectError, match="grouping"):
        tong_hop(sessions, columns)


def test_tra_loi_cau_hoi_signed_and_absolute() -> None:
    frame = pd.DataFrame({
        "ticker": ["A", "A", "B", "C"], "market": ["HOSE"] * 4,
        "subgroup": ["ca_hai", "ca_hai", "chi_mendeley", "chi_hugging_face"],
        "range_pct": [1.0, 3.0, 4.0, 8.0],
    })
    result = tra_loi_cau_hoi(frame)
    assert result["chenh_nguon_dpt_hose"] == -2.0
    assert result["so_ma_chung_hose"] == 1
    json.dumps(result, allow_nan=False)


def test_tra_loi_cau_hoi_without_comparable_market(sessions: pd.DataFrame) -> None:
    frame = sessions.assign(subgroup="chi_mendeley")
    result = tra_loi_cau_hoi(frame)
    assert result["chenh_nguon_dpt_hose"] == "khong_du_du_lieu"
    with pytest.raises(ProjectError, match="subgroup"):
        tra_loi_cau_hoi(frame.drop(columns="subgroup"))


def test_sensitivity_cutoff_and_pooled_sessions(
    sessions: pd.DataFrame,
) -> None:
    config = load_config()
    config["phan_tich"]["nguong_phien"] = [2, 4]
    table = RangeAnalyzer(config).sensitivity(sessions)
    hose = table.query("market == 'HOSE'").set_index(
        ["kich_ban", "nguong_phien"]
    )["chenh_dpt"]
    assert hose["theo_ma", 0] == -3
    assert hose["gop_phien", 0] == -5
    assert hose["nguong_phien", 2] == -6
    assert pd.isna(hose["nguong_phien", 4])
    assert table.query("market == 'HNX'")["chenh_dpt"].isna().all()


def test_load_config_duplicate_cutoffs(tmp_path) -> None:
    config = load_config()
    config["phan_tich"]["nguong_phien"] = [20, 20]
    path = tmp_path / "invalid.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    with pytest.raises(ProjectError, match="nguong_phien"):
        load_config(path)


def test_ve_bieu_do_writes_two_pngs(sessions: pd.DataFrame, tmp_path) -> None:
    paths = ve_bieu_do(sessions, tmp_path)
    assert {path.name for path in paths} == {"h1_muc.png", "h2_do_nhay.png"}
    assert set(tmp_path.iterdir()) == set(paths)
    for path in paths:
        assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_ve_bieu_do_empty_input_writes_nothing(
    sessions: pd.DataFrame, tmp_path,
) -> None:
    with pytest.raises(ProjectError, match="empty table"):
        ve_bieu_do(sessions.iloc[:0], tmp_path / "charts")
    assert not list(tmp_path.iterdir())


def test_tong_hop_leaves_cleaning_audit_untouched(
    sessions: pd.DataFrame,
) -> None:
    audit = [{"ticker": "X", "ly_do": "ignored during analysis"}]
    sessions.attrs["phien_bi_loai"] = audit
    result = tong_hop(sessions, ["market"])
    assert result.attrs == {}
    assert sessions.attrs["phien_bi_loai"] == audit


def test_so_sanh_danh_muc_tinh_tay() -> None:
    """Ma chung co ba phien nhung chi gop mot trung vi vao moi danh muc."""
    data = pd.DataFrame({
        "market": ["HOSE"] * 5,
        "ticker": ["A", "A", "A", "B", "C"],
        "subgroup": ["ca_hai"] * 3 + ["chi_mendeley", "chi_hugging_face"],
        "range_pct": [1, 3, 5, 7, 11],
    })
    before = data.copy(deep=True)
    checks = ReportChecks(RangeAnalyzer.from_config_path())
    row = checks.compare_catalogs(data).iloc[0]
    assert (row.so_ma_hop, row.so_ma_chung, row.so_ma_mendeley, row.so_ma_hf) == (3, 1, 2, 2)
    assert (row.mendeley_pct, row.hf_pct, row.chenh_nguon_dpt) == (5, 7, -2)
    pd.testing.assert_frame_equal(data, before)


def test_so_sanh_danh_muc_thieu_nguon_va_nhan_mau_thuan() -> None:
    """Thieu nguon khong phai chenh bang 0. Mot ma khong the co hai nhan nhom."""
    data = pd.DataFrame({
        "market": ["HNX"], "ticker": ["A"], "subgroup": ["chi_mendeley"], "range_pct": [3.0]
    })
    checks = ReportChecks(RangeAnalyzer.from_config_path())
    row = checks.compare_catalogs(data).iloc[0]
    assert row.so_ma_hf == 0 and pd.isna(row.chenh_nguon_dpt)
    with pytest.raises(ProjectError, match='empty table'):
        checks.compare_catalogs(data.iloc[:0])
    with pytest.raises(ProjectError):
        checks.compare_catalogs(pd.concat([data, data.assign(subgroup="ca_hai")]))
    with pytest.raises(ProjectError):
        checks.compare_catalogs(data.drop(columns="subgroup"))
    with pytest.raises(ProjectError):
        checks.compare_catalogs(data.assign(subgroup="unknown"))


def load_sample() -> pd.DataFrame:
    """Doc bang sach mau de kiem thu thong ke va do nhay."""
    return pd.read_csv(Path("tests/du_lieu_mau/phien_sach_mau.csv"))


def test_quarterly_summary_va_leave_one_out() -> None:
    df = load_sample()
    analyzer = RangeAnalyzer.from_config_path()
    assert analyzer == RangeAnalyzer(load_config())
    assert "markets=" in repr(analyzer)

    qtr = analyzer.quarterly_summary(df)
    u_q3 = qtr[
        (qtr["market"] == "UPCOM") & (qtr["quarter"] == "2021Q3")
    ].iloc[0]
    assert u_q3["chenh_dpt"] == pytest.approx(-4.0)
    u_q4 = qtr[
        (qtr["market"] == "UPCOM") & (qtr["quarter"] == "2021Q4")
    ].iloc[0]
    assert u_q4["chenh_dpt"] == pytest.approx(-5.0)

    loo = analyzer.leave_one_out(df)
    assert (loo["market"] == "UPCOM").all()
    assert loo["giu_nguyen_dau"].all()
    aas_row = loo[loo["ticker"] == "AAS"].iloc[0]
    assert aas_row["chenh_moi_dpt"] == pytest.approx(-2.5)
    assert aas_row["thay_doi_dpt"] == pytest.approx(1.0)


def test_quarterly_summary_ngay_sai_dinh_dang() -> None:
    df = load_sample()
    df.loc[0, "date"] = "not-a-date"
    analyzer = RangeAnalyzer.from_config_path()
    with pytest.raises(ProjectError, match="date"):
        analyzer.quarterly_summary(df)


def test_leave_one_out_nhom_mot_ma() -> None:
    df = load_sample()
    one_each = df[df["ticker"].isin(["ABB", "AAS"])].copy()
    analyzer = RangeAnalyzer.from_config_path()
    loo = analyzer.leave_one_out(one_each, market="UPCOM")
    assert len(loo) == 2
    assert loo["chenh_moi_dpt"].isna().all()
    assert not loo["giu_nguyen_dau"].any()
    with pytest.raises(ProjectError, match="market"):
        analyzer.leave_one_out(df.drop(columns="market"), market="UPCOM")


def test_cau_hinh_va_lop_co_so_mo_rong(tmp_path: Path) -> None:
    cfg = load_config()
    cfg["phan_tich"]["nhan_thi_truong"].pop("UPCOM")
    bad_cfg = tmp_path / "bad_labels.yaml"
    bad_cfg.write_text(
        yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8"
    )
    with pytest.raises(ProjectError, match="nhan_thi_truong"):
        load_config(bad_cfg)

    cfg_dup = load_config()
    cfg_dup["phan_tich"]["nguong_phien"] = [20, 20]
    dup_path = tmp_path / "dup_cutoffs.yaml"
    dup_path.write_text(
        yaml.safe_dump(cfg_dup, allow_unicode=True), encoding="utf-8"
    )
    with pytest.raises(ProjectError, match="nguong_phien"):
        load_config(dup_path)

    assert order_markets(["UPCOM", "HOSE", "EXTRA"], ["HOSE", "HNX"]) == [
        "HOSE",
        "EXTRA",
        "UPCOM",
    ]
    json_path = tmp_path / "sub" / "meta.json"
    assert read_json_mapping(json_path) == {}
    write_json_mapping(json_path, {"ok": 1})
    assert read_json_mapping(json_path) == {"ok": 1}


def test_tra_loi_cau_hoi_tam_tach_nhom_uu_tien() -> None:
    rows = pd.DataFrame({
        "ticker": ["A", "B", "C"],
        "market": ["HOSE"] * 3,
        "subgroup": ["ca_hai", "chi_hugging_face", "chi_mendeley"],
        "range_pct": [3.0, 9.0, 5.0],
        "industry": ["Tài chính", "Bất động sản", "Tài chính"],
        "sector": ["Finance", "Finance", "Other"],
    })
    original = rows.copy()
    result = tra_loi_cau_hoi(rows)
    assert result["so_ma_uu_tien_ra"] == 1
    assert result["so_ma_bat_dong"] == 2
    assert result["hf_pct_hose"] == 6.0
    assert result["hf_pct_sau_ra_hose"] == 3.0
    assert result["mendeley_pct_hose"] == 4.0
    pd.testing.assert_frame_equal(rows, original)


def labeled_sample() -> pd.DataFrame:
    """Gan nhan nganh (industry) va linh vuc (sector) vao du lieu mau de test."""
    df = load_sample()
    is_hf_only = df["subgroup"] == "chi_hugging_face"
    return df.assign(
        industry=is_hf_only.map(
            {True: "Bất động sản", False: "Trung gian tín dụng"}
        ),
        sector=(df["subgroup"] != "chi_mendeley").map(
            {True: "Finance", False: "Retail"}
        ),
    )


def test_conflicting_classification_and_missing_labels():
    analyzer = RangeAnalyzer(load_config())
    df = labeled_sample()
    conflicting = pd.concat([df, df.iloc[[0]].assign(group="chi_mot")], ignore_index=True)
    with pytest.raises(ProjectError, match="conflicting classifications"):
        analyzer.group_levels(conflicting)
    with pytest.raises(ProjectError, match="missing label"):
        ReportChecks(RangeAnalyzer.from_config_path()).tables(df.assign(industry=pd.NA))


def test_tra_loi_cau_hoi_do_nhay_tinh_tay():
    df = pd.DataFrame({"ticker": ["A", "A", "B", "C"], "market": ["HOSE"] * 4,
                       "subgroup": ["ca_hai", "ca_hai", "chi_mendeley", "chi_hugging_face"],
                       "range_pct": [1., 5., 7., 11.],
                       "date": ["2021-07-01", "2021-07-02", "2021-07-01", "2021-07-01"]})
    checks = ReportChecks(RangeAnalyzer.from_config_path())
    table = checks.weighting_sensitivity(df, [2, 3]).set_index(["kich_ban", "nguong_phien"])
    assert table.loc[("theo_ma", 0), "chenh_nguon_dpt"] == -2
    assert table.loc[("gop_phien", 0), "chenh_nguon_dpt"] == 0
    assert table.loc[("nguong_phien", 2), "chenh_nguon_dpt"] == 0
    assert pd.isna(table.loc[("nguong_phien", 3), "chenh_nguon_dpt"])
    quarter = checks.quarterly_catalogs(df)
    assert quarter.iloc[0]["quarter"] == "2021Q3"
    assert quarter.iloc[0]["chenh_nguon_dpt"] == -2
    loo = checks.leave_one_out_catalogs(df).set_index("ticker")
    assert loo.loc["A", "chenh_moi_dpt"] == -4
    assert loo.loc["B", "chenh_moi_dpt"] == -4
    assert loo.loc["C", "chenh_moi_dpt"] == 2


def test_tra_loi_cau_hoi_doi_ma_va_thu_tu() -> None:
    df = labeled_sample()
    renamed = df.assign(ticker="ZZ" + df.ticker).iloc[::-1]
    assert tra_loi_cau_hoi(df) == tra_loi_cau_hoi(renamed)


def test_tra_loi_cau_hoi_mot_san_dong_thuan() -> None:
    df = labeled_sample()
    data = df[df.subgroup == "ca_hai"].assign(market="HNX")
    answer = tra_loi_cau_hoi(data)
    assert answer["chenh_nguon_dpt_hnx"] == 0
    assert answer["so_ma_bat_dong"] == answer["so_ma_uu_tien_ra"] == 0
    assert answer["hf_pct_hnx"] == answer["hf_pct_sau_ra_hnx"]


def test_tra_loi_cau_hoi_khong_co_ma_uu_tien() -> None:
    data = labeled_sample().assign(industry="Khác")
    result = tra_loi_cau_hoi(data)
    assert result["so_ma_uu_tien_ra"] == 0
    for market in data.market.unique():
        key = market.lower()
        assert result[f"hf_pct_{key}"] == result[f"hf_pct_sau_ra_{key}"]


def test_ve_bieu_do_thieu_mot_nhan_nganh(tmp_path: Path) -> None:
    data = labeled_sample().drop(columns="industry")
    with pytest.raises(ProjectError, match="industry"):
        ve_bieu_do(data, tmp_path)
    assert not list(tmp_path.iterdir())


def test_tra_loi_cau_hoi_chi_mot_danh_muc() -> None:
    data = labeled_sample()
    data = data[data.subgroup == "chi_hugging_face"].assign(market="HOSE")
    answer = tra_loi_cau_hoi(data)
    assert answer["so_ma_mendeley_hose"] == 0
    assert answer["chenh_nguon_dpt_hose"] == "khong_du_du_lieu"


def test_hf_subgroup_analyzer_phan_nhom_va_tinh_tay() -> None:
    df = pd.DataFrame([
        ("DT1", "2022-01-03", 10000.0, "HOSE", "ca_hai", "ca_hai", "Ngân hàng", "Finance", 2.0),
        ("DT2", "2022-01-03", 12000.0, "HOSE", "ca_hai", "ca_hai", "Ngân hàng", "Finance", 4.0),
        ("BDS1", "2022-01-03", 15000.0, "HOSE",
            "chi_mot", "chi_hugging_face", "Bất động sản", "Finance", 4.0),
        ("BDS2", "2022-01-03", 15000.0, "HOSE",
            "chi_mot", "chi_hugging_face", "Phát triển bất động sản", "Finance", 6.0),
        ("KH1", "2022-01-03", 8000.0, "HOSE",
            "chi_mot", "chi_hugging_face", "Xây dựng", "Finance", 8.0),
        ("MEN1", "2022-01-03", 9000.0, "HOSE",
            "chi_mot", "chi_mendeley", "Ngân hàng", "Finance", 10.0),
    ], columns=["ticker", "date", "close", "market",
            "group", "subgroup", "industry", "sector", "range_pct"])
    analyzer = HfSubgroupAnalyzer(RangeAnalyzer.from_config_path())
    assert "markets=" in repr(analyzer) and len(analyzer.priority_labels) >= 1

    tbl = analyzer.summarize_subgroups(df).set_index("nhom_hf")
    assert list(tbl.index) == ["dong_thuan", "bds_chi_hf", "khac_chi_hf"]
    assert tbl["so_ma"].to_dict() == {"dong_thuan": 2, "bds_chi_hf": 2, "khac_chi_hf": 1}
    assert np.allclose(tbl["ty_trong_hf_pct"], [40.0, 40.0, 20.0])
    assert np.allclose(tbl["median_pct"], [3.0, 5.0, 8.0])
    assert np.isclose(tbl.loc["dong_thuan", "chenh_voi_dong_thuan_dpt"], 0.0)
    assert np.isclose(tbl.loc["bds_chi_hf", "chenh_voi_dong_thuan_dpt"], 2.0)
    assert np.isclose(tbl.loc["khac_chi_hf", "chenh_voi_dong_thuan_dpt"], 5.0)

    metrics = analyzer.summary_metrics(df, table=tbl.reset_index())
    assert metrics == {
        "hf_dong_thuan_pct_hose": 3.0,
        "hf_bds_chi_hf_pct_hose": 5.0,
        "hf_chenh_bds_chi_hf_dpt_hose": 2.0,
        "hf_khac_chi_hf_pct_hose": 8.0,
        "hf_chenh_khac_chi_hf_dpt_hose": 5.0,
    }


def test_hf_subgroup_analyzer_tai_lap_va_ca_bien() -> None:
    df = labeled_sample()
    analyzer = HfSubgroupAnalyzer(RangeAnalyzer.from_config_path())
    res1 = analyzer.summarize_subgroups(df)
    res2 = analyzer.summarize_subgroups(df)
    pd.testing.assert_frame_equal(res1, res2)

    no_close = df.drop(columns=["close"])
    assert analyzer.summarize_subgroups(no_close)["trung_vi_gia_dong_cua"].isna().all()

    only_mendeley = df[df["subgroup"] == "chi_mendeley"]
    with pytest.raises(ProjectError, match="no Hugging Face"):
        analyzer.summarize_subgroups(only_mendeley)

    conflict = df.copy()
    conflict.loc[conflict.index[0], "industry"] = "Nganh khac"
    with pytest.raises(ProjectError, match="conflicting source labels"):
        analyzer.summarize_subgroups(conflict)

    with pytest.raises(ProjectError, match="invalid analyzer"):
        HfSubgroupAnalyzer("invalid")  # type: ignore[arg-type]


def test_quarterly_summary_metrics_dem_quy_am() -> None:
    q_df = pd.DataFrame([
        {"quarter": "2021Q3", "market": "HOSE", "chenh_nguon_dpt": -0.2},
        {"quarter": "2021Q4", "market": "HOSE", "chenh_nguon_dpt": -0.5},
        {"quarter": "2021Q3", "market": "HNX", "chenh_nguon_dpt": 0.4},
        {"quarter": "2021Q4", "market": "HNX", "chenh_nguon_dpt": np.nan},
    ])
    assert HfSubgroupAnalyzer.quarterly_summary_metrics(q_df) == {
        "so_quy_so_sanh_hose": 2,
        "so_quy_am_hose": 2,
        "so_quy_so_sanh_hnx": 1,
        "so_quy_am_hnx": 0,
    }
