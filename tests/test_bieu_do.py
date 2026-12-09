"""Tests for charts, quarterly/LOO analysis, config checks, and CLI."""
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest
import yaml

from chay import main as cli_main
from src.bien_do_co_phieu.bieu_do import ChartRenderer, ve_bieu_do
from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.lop_co_so import (
    ProjectError,
    validate_non_all_null,
    validate_numeric_series,
)
from src.bien_do_co_phieu.phan_tich import (
    ExplanatoryModeler,
    RangeAnalyzer,
    StatisticalInferenceAnalyzer,
    tong_hop,
    tra_loi_cau_hoi,
)

SAMPLE_CLEAN = Path("tests/du_lieu_mau/phien_sach_mau.csv")


def load_sample() -> pd.DataFrame:
    """Read the deterministic sample clean dataset for offline tests."""
    return pd.read_csv(SAMPLE_CLEAN)


def test_ve_bieu_do_tao_bay_tep_png(tmp_path):
    df = load_sample()
    out_dir = tmp_path / "charts"
    paths = ve_bieu_do(df, out_dir)
    assert len(paths) == 7
    for path in paths:
        assert path.parent == out_dir
        assert path.suffix == ".png"
        assert path.exists()
        raw_bytes = path.read_bytes()
        assert len(raw_bytes) > 0
        assert raw_bytes.startswith(b"\x89PNG")
    assert len(list(out_dir.iterdir())) == 7


def test_ve_bieu_do_tai_lap_hai_lan(tmp_path):
    df = load_sample()
    first = ve_bieu_do(df, tmp_path / "run1")
    second = ve_bieu_do(df, tmp_path / "run2")
    assert [p.name for p in first] == [p.name for p in second]
    for p1, p2 in zip(first, second):
        assert p1.stat().st_size > 0
        assert p2.stat().st_size > 0


def test_ve_bieu_do_bang_rong(tmp_path):
    df = load_sample().iloc[0:0]
    with pytest.raises(ProjectError, match="empty table"):
        ve_bieu_do(df, tmp_path)


def test_ve_bieu_do_thieu_cot(tmp_path):
    df = load_sample().drop(columns=["range_pct"])
    with pytest.raises(ProjectError, match="range_pct"):
        ve_bieu_do(df, tmp_path)


def test_ve_bieu_do_cot_toan_thieu(tmp_path):
    df = load_sample()
    df["range_pct"] = pd.NA
    with pytest.raises(ProjectError, match="entirely missing"):
        ve_bieu_do(df, tmp_path)


def test_chart_renderer_oop_va_dpi():
    analyzer = RangeAnalyzer.from_config_path()
    renderer = ChartRenderer(analyzer, dpi=180)
    assert len(renderer) == 7
    assert renderer.dpi == 180
    assert "h7_bien_doi_log_gia_bien_do.png" in renderer.chart_names
    assert "dpi=180" in repr(renderer)
    assert ChartRenderer.format_gap_label(-3.095) == "-3.095 dpt"
    with pytest.raises(ProjectError, match="dpi"):
        ChartRenderer(analyzer, dpi=100)


def test_tong_hop_bat_bien_tinh_tay():
    df = load_sample()
    snapshot = df.copy()
    summary = tong_hop(df, ["market", "group"])
    pd.testing.assert_frame_equal(df, snapshot)
    hose_both = summary[
        (summary["market"] == "HOSE") & (summary["group"] == "ca_hai")
    ].iloc[0]
    assert hose_both["so_ma"] == 2
    assert hose_both["so_phien"] == 4
    assert hose_both["median_pct"] == pytest.approx(2.5)
    assert hose_both["q1_pct"] == pytest.approx(2.25)
    assert hose_both["q3_pct"] == pytest.approx(2.75)
    assert hose_both["iqr_pct"] == pytest.approx(0.5)


def test_tra_loi_cau_hoi_bat_bien_tinh_tay():
    df = load_sample()
    ans = tra_loi_cau_hoi(df)
    assert ans["so_phien_sach"] == 24
    assert ans["so_ma_co_phieu"] == 12
    assert ans["trung_vi_ca_hai_dpt"] == pytest.approx(3.0)
    assert ans["trung_vi_chi_mot_dpt"] == pytest.approx(4.0)
    assert ans["chenh_tong_dpt"] == pytest.approx(-1.0)
    assert ans["san_chenh_lon_nhat"] == "UPCoM"
    assert ans["chenh_lon_nhat_dpt"] == pytest.approx(-3.5)
    assert ans["chenh_hose_dpt"] == pytest.approx(-0.5)
    assert ans["chenh_hnx_dpt"] == pytest.approx(0.0)
    assert ans["chenh_upcom_dpt"] == pytest.approx(-3.5)


def test_tong_hop_ca_bien():
    df = load_sample()
    with pytest.raises(ProjectError, match="empty table"):
        tong_hop(df.iloc[0:0], ["market", "group"])
    with pytest.raises(ProjectError, match="market"):
        tong_hop(df.drop(columns=["market"]), ["market", "group"])
    bad = df.copy()
    bad["market"] = ""
    with pytest.raises(ProjectError, match="entirely missing"):
        tong_hop(bad, ["market", "group"])


def test_quarterly_summary_va_leave_one_out():
    df = load_sample()
    analyzer = RangeAnalyzer.from_config_path()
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


def test_quarterly_summary_ngay_sai_dinh_dang():
    df = load_sample()
    df.loc[0, "date"] = "not-a-date"
    analyzer = RangeAnalyzer.from_config_path()
    with pytest.raises(ProjectError, match="date"):
        analyzer.quarterly_summary(df)


def test_leave_one_out_nhom_mot_ma():
    df = load_sample()
    one_each = df[df["ticker"].isin(["ABB", "AAS"])].copy()
    analyzer = RangeAnalyzer.from_config_path()
    loo = analyzer.leave_one_out(one_each, market="UPCOM")
    assert len(loo) == 2
    assert loo["chenh_moi_dpt"].isna().all()
    assert not loo["giu_nguyen_dau"].any()


def test_cau_hinh_va_lop_co_so_mo_rong(tmp_path):
    cfg = load_config()
    cfg["phan_tich"]["nhan_thi_truong"].pop("UPCOM")
    bad_cfg = tmp_path / "bad.yaml"
    bad_cfg.write_text(
        yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8"
    )
    with pytest.raises(ProjectError, match="nhan_thi_truong"):
        load_config(bad_cfg)

    df = pd.DataFrame({"a": ["1", "2"], "b": ["x", "2"]})
    validate_non_all_null(df, ["a"], "test")
    assert validate_numeric_series(df, "a", "test").tolist() == [1, 2]
    with pytest.raises(ProjectError, match="non-numeric"):
        validate_numeric_series(df, "b", "test")


def build_mini_repo(root: Path) -> Path:
    """Create an isolated mini workspace for offline CLI testing."""
    cfg = load_config()
    cfg["nhom"] = "07"
    cfg["thanh_vien"] = ["24120001", "24120002", "24120003", "24120004"]
    cfg["api"]["kich_thuoc_trang"] = 12
    (root / "data" / "raw" / "hf_pages").mkdir(parents=True)
    (root / "data" / "external").mkdir(parents=True)
    (root / "cau_hinh.yaml").write_text(
        yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8"
    )

    sample = load_sample()
    zip_path = root / cfg["gia"]["duong_dan"]
    with ZipFile(zip_path, "w") as zf:
        for ticker, sub in sample.groupby("ticker"):
            cols = ["date", "ticker", "open", "high", "low", "close", "volume"]
            out = sub[cols]
            out = out.rename(columns={"date": "time"})
            zf.writestr(
                f"{cfg['gia']['tien_to']}{ticker}.csv",
                out.to_csv(index=False),
            )

    fin_ind = cfg["phan_tich"]["nganh_tai_chinh"][0]
    tickers = sorted(sample["ticker"].unique())
    mend_rows = []
    api_rows = []
    for t in tickers:
        row = sample[sample["ticker"] == t].iloc[0]
        grp = row["group"]
        subgrp = row["subgroup"]
        mkt = row["market"]
        ind = (
            fin_ind
            if grp == "ca_hai" or subgrp == "chi_mendeley"
            else "Ban le"
        )
        sec = (
            "Finance"
            if grp == "ca_hai" or subgrp == "chi_hugging_face"
            else "Retail"
        )
        mend_rows.append(
            {
                "Code": t,
                "Name": f"CT {t}",
                "IndustryName": ind,
                "Exchange": mkt,
            }
        )
        api_rows.append(
            {"ticker": t, "name": f"Co {t}", "sector": sec, "market": mkt}
        )

    pd.DataFrame(mend_rows).to_csv(
        root / cfg["mendeley"]["duong_dan"], index=False
    )
    pd.DataFrame(api_rows).to_csv(root / cfg["api"]["doi_chieu"], index=False)
    page = {
        "num_rows_total": len(api_rows),
        "num_rows_per_page": len(api_rows),
        "rows": [
            {"row_idx": i, "row": rec} for i, rec in enumerate(api_rows)
        ],
    }
    (root / cfg["api"]["duong_dan"] / "page-0000.json").write_text(
        json.dumps(page), encoding="utf-8"
    )
    return zip_path


def test_chay_cli_tat_ca_va_loi(tmp_path, monkeypatch, capsys):
    zip_path = build_mini_repo(tmp_path)
    raw_bytes = zip_path.read_bytes()
    monkeypatch.chdir(tmp_path)

    code = cli_main(["--giai-doan", "tat-ca", "--cau-hinh", "cau_hinh.yaml"])
    assert code == 0
    captured = capsys.readouterr()
    for step in ("nap", "lam-sach", "phan-tich", "bieu-do"):
        assert f"[xong] {step}" in captured.out

    summary = json.loads(
        (tmp_path / "ket_qua" / "tom_tat.json").read_text(encoding="utf-8")
    )
    expected_keys = {
        "nhom",
        "thanh_vien",
        "cau_hoi",
        "nguon_du_lieu",
        "so_dong_tho",
        "so_dong_sach",
        "thong_ke_lam_sach",
        "ket_qua",
        "hinh",
        "bang",
        "seed",
        "phien_ban_python",
        "thoi_gian_chay_giay",
    }
    assert set(summary) == expected_keys
    assert summary["so_dong_sach"] == 24
    assert len(summary["hinh"]) == 7
    assert len(summary["bang"]) == 18
    assert (tmp_path / "ket_qua" / "nhat_ky.log").exists()
    assert zip_path.read_bytes() == raw_bytes

    with pytest.raises(SystemExit) as exc_info:
        cli_main(["--giai-doan", "sai-ten"])
    assert exc_info.value.code != 0

    err_code = cli_main(
        ["--giai-doan", "nap", "--cau-hinh", "khong_ton_tai.yaml"]
    )
    assert err_code != 0


def test_statistical_inference_cliffs_delta_va_bootstrap():
    assert StatisticalInferenceAnalyzer.cliffs_delta(
        np.array([5.0, 6.0]), np.array([1.0, 2.0])
    ) == pytest.approx(1.0)
    assert StatisticalInferenceAnalyzer.cliffs_delta(
        np.array([1.0, 2.0]), np.array([5.0, 6.0])
    ) == pytest.approx(-1.0)
    assert StatisticalInferenceAnalyzer.cliffs_delta(
        np.array([1.0, 3.0]), np.array([1.0, 3.0])
    ) == pytest.approx(0.0)
    assert StatisticalInferenceAnalyzer.interpret_cliffs_delta(-0.8) == "lon"
    assert StatisticalInferenceAnalyzer.holm_adjust(
        [0.01, 0.04, 0.03]
    ) == pytest.approx([0.03, 0.06, 0.06])

    df = load_sample()
    analyzer = RangeAnalyzer.from_config_path()
    inf_a = StatisticalInferenceAnalyzer(analyzer)
    inf_b = StatisticalInferenceAnalyzer(analyzer)
    res_a = inf_a.market_inference(df)
    res_b = inf_b.market_inference(df)
    pd.testing.assert_frame_equal(res_a, res_b)
    assert set(res_a["market"]) == {"ALL", "HOSE", "HNX", "UPCOM"}
    upcom = res_a[res_a["market"] == "UPCOM"].iloc[0]
    assert upcom["chenh_dpt"] == pytest.approx(-3.5)
    assert upcom["ci_thap_95"] <= upcom["chenh_dpt"] <= upcom["ci_cao_95"]
    assert 0.0 <= upcom["p_value"] <= upcom["p_holm"] <= 1.0


def test_explanatory_modeler_hoi_quy_va_phan_loai():
    df = load_sample()
    analyzer = RangeAnalyzer.from_config_path()
    modeler = ExplanatoryModeler(analyzer)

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
    assert set(cls1["mo_hinh"]) == {
        "LogisticRegression",
        "RandomForestClassifier",
    }
    assert ((cls1["roc_auc_tb"] >= 0.0) & (cls1["roc_auc_tb"] <= 1.0)).all()

    minimal = df.drop(columns=["volume", "close", "open"])
    reg_min = modeler.controlled_gap_regression(minimal)
    assert reg_min["bien_kiem_soat"].iloc[0] == "log_so_phien"
    assert reg_min["tuong_quan_gia_bien_do"].isna().all()
