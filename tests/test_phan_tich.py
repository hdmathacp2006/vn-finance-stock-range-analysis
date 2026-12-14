"""Doi chieu ket qua phan tich voi mot bang nho da tinh tay."""
import json
import sys
from pathlib import Path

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
    ExplanatoryModeler,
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


def test_tra_loi_cau_hoi_signed_and_absolute(sessions: pd.DataFrame) -> None:
    result = tra_loi_cau_hoi(sessions)
    assert result == {
        "chenh_dpt_hose": -3.0,
        "san_chenh_lon_nhat": "HOSE",
        "do_lon_chenh_dpt": 3.0,
    }
    json.dumps(result, allow_nan=False)


def test_tra_loi_cau_hoi_without_comparable_market(
    sessions: pd.DataFrame,
) -> None:
    with pytest.raises(ProjectError, match="both groups"):
        tra_loi_cau_hoi(sessions.query("group == 'ca_hai'"))


def test_tra_loi_cau_hoi_tied_markets(sessions: pd.DataFrame) -> None:
    upcom = sessions.query("market == 'HOSE'").assign(market="UPCOM")
    result = tra_loi_cau_hoi(pd.concat([upcom, sessions], ignore_index=True))
    assert result["san_chenh_lon_nhat"] == "HOSE, UPCoM"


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
    row = ReportChecks.compare_catalogs(data).iloc[0]
    assert (row.so_ma_hop, row.so_ma_chung, row.so_ma_mendeley, row.so_ma_hf) == (3, 1, 2, 2)
    assert (row.mendeley_pct, row.hf_pct, row.chenh_nguon_dpt) == (5, 7, -2)
    pd.testing.assert_frame_equal(data, before)


def test_so_sanh_danh_muc_thieu_nguon_va_nhan_mau_thuan() -> None:
    """Thieu nguon khong phai chenh bang 0. Mot ma khong the co hai nhan nhom."""
    data = pd.DataFrame({
        "market": ["HNX"], "ticker": ["A"], "subgroup": ["chi_mendeley"], "range_pct": [3.0]
    })
    row = ReportChecks.compare_catalogs(data).iloc[0]
    assert row.so_ma_hf == 0 and pd.isna(row.chenh_nguon_dpt)
    assert ReportChecks.compare_catalogs(data.iloc[:0]).empty
    with pytest.raises(ProjectError):
        ReportChecks.compare_catalogs(pd.concat([data, data.assign(subgroup="ca_hai")]))
    with pytest.raises(ProjectError):
        ReportChecks.compare_catalogs(data.drop(columns="subgroup"))
    with pytest.raises(ProjectError):
        ReportChecks.compare_catalogs(data.assign(subgroup="unknown"))


def load_sample() -> pd.DataFrame:
    """Read the clean fixture for descriptive and model checks."""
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

    cfg_alpha = load_config()
    cfg_alpha["phan_tich"]["ridge_alpha"] = 0
    alpha_path = tmp_path / "bad_alpha.yaml"
    alpha_path.write_text(
        yaml.safe_dump(cfg_alpha, allow_unicode=True), encoding="utf-8"
    )
    with pytest.raises(ProjectError, match="ridge_alpha"):
        load_config(alpha_path)

    assert order_markets(["UPCOM", "HOSE", "EXTRA"], ["HOSE", "HNX"]) == [
        "HOSE",
        "EXTRA",
        "UPCOM",
    ]
    json_path = tmp_path / "sub" / "meta.json"
    assert read_json_mapping(json_path) == {}
    write_json_mapping(json_path, {"ok": 1})
    assert read_json_mapping(json_path) == {"ok": 1}


def test_explanatory_modeler_hoi_quy_va_phan_loai() -> None:
    df = load_sample()
    analyzer = RangeAnalyzer.from_config_path()
    modeler = ExplanatoryModeler(analyzer)
    assert modeler.ridge_alpha > 0.0
    assert "ridge_alpha=" in repr(modeler)

    reg1 = modeler.controlled_gap_regression(df)
    reg2 = modeler.controlled_gap_regression(df)
    pd.testing.assert_frame_equal(reg1, reg2)
    assert set(reg1["market"]) == {"HOSE", "HNX", "UPCOM"}
    for col in (
        "chenh_ols_khong_kiem_soat_dpt",
        "chenh_ols_co_kiem_soat_dpt",
        "chenh_ridge_co_kiem_soat_dpt",
        "tuong_quan_gia_bien_do",
    ):
        assert reg1[col].notna().all()

    cls1 = modeler.classify_group_behavior(df)
    cls2 = modeler.classify_group_behavior(df)
    pd.testing.assert_frame_equal(cls1, cls2)
    assert list(cls1["mo_hinh"]) == ["LogisticRegression"]
    assert 0.0 <= float(cls1.iloc[0]["roc_auc_tb"]) <= 1.0

    summary = modeler.summary_metrics(df, "UPCOM")
    assert set(summary) == {
        "ols_khong_kiem_soat_san_lon_nhat_dpt",
        "ols_co_kiem_soat_san_lon_nhat_dpt",
        "ridge_co_kiem_soat_san_lon_nhat_dpt",
        "ml_logistic_roc_auc",
    }

    minimal = df.drop(columns=["volume", "close", "open"])
    reg_min = modeler.controlled_gap_regression(minimal)
    assert reg_min["bien_kiem_soat"].iloc[0] == "log_so_phien"
    assert reg_min["tuong_quan_gia_bien_do"].isna().all()

    too_few = df[df["ticker"].isin(["ABB", "BVB", "AAS"])]
    with pytest.raises(ProjectError, match="at least 2 tickers"):
        modeler.classify_group_behavior(too_few)

    import warnings

    small4 = df[df["market"] == "UPCOM"].copy()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        reg4 = modeler.controlled_gap_regression(small4)
        feats_const = modeler.build_ticker_features(df.assign(range_pct=2.0))
        corr_const = modeler.compute_price_correlation(feats_const)
    assert reg4["r2_cv_ridge"].notna().all()
    assert pd.isna(corr_const)
    assert not caught

    bad_cfg = load_config()
    bad_cfg["phan_tich"]["ridge_alpha"] = -1.0
    with pytest.raises(ProjectError, match="ridge_alpha"):
        ExplanatoryModeler(RangeAnalyzer(bad_cfg))
