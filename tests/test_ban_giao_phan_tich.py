"""Kiem tra giao dien giua tinh toan, xuat bang va ve hinh."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.bien_do_co_phieu.bieu_do import ChartRenderer
from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.du_lieu_ve import prepare_chart_data
from src.bien_do_co_phieu.lop_co_so import ProjectError
from src.bien_do_co_phieu.phan_tich import (
    RangeAnalyzer,
    ReportChecks,
    analyze_sessions,
    tra_loi_cau_hoi,
)
from src.bien_do_co_phieu.xuat_ket_qua import export_analysis_tables


@pytest.fixture
def clean() -> pd.DataFrame:
    return pd.DataFrame({
        "ticker": ["A", "A", "B", "C"],
        "date": ["2021-08-01", "2021-11-01", "2021-08-01", "2021-08-01"],
        "market": ["HOSE"] * 4,
        "group": ["ca_hai", "ca_hai", "chi_mot", "chi_mot"],
        "subgroup": ["ca_hai", "ca_hai", "chi_mendeley", "chi_hugging_face"],
        "range_pct": [1.0, 5.0, 7.0, 11.0],
        "industry": ["Bank", "Bank", "Bank", "Bất động sản"],
        "sector": ["Finance", "Finance", "Other", "Finance"],
    })


@pytest.fixture
def checks() -> ReportChecks:
    config = load_config()
    config["phan_tich"]["nguong_phien"] = [2, 3]
    return ReportChecks(RangeAnalyzer.from_config(config))


def test_tra_loi_cau_hoi_khong_nhan_va_thieu_tung_cot(clean: pd.DataFrame) -> None:
    out = tra_loi_cau_hoi(clean.drop(columns=["industry", "sector"]))
    assert out["chenh_nguon_dpt_hose"] == -2
    assert "so_ma_bat_dong" not in out
    for col in ("industry", "sector"):
        with pytest.raises(ProjectError, match=col):
            tra_loi_cau_hoi(clean.drop(columns=col))


@pytest.mark.parametrize("col,value", [
    ("industry", "Other"), ("sector", "Other"), ("market", "HNX"),
    ("subgroup", "chi_mendeley"),
])
def test_tra_loi_cau_hoi_mau_thuan_qua_hai_quy(
    clean: pd.DataFrame, col: str, value: str
) -> None:
    clean.loc[1, col] = value
    with pytest.raises(ProjectError):
        tra_loi_cau_hoi(clean)


def test_tra_loi_cau_hoi_khong_giu_mau_cu(
    clean: pd.DataFrame, checks: ReportChecks
) -> None:
    first = checks.tables(clean)
    second = checks.tables(clean.tail(1))
    assert checks.answer(first)["chenh_nguon_dpt_hose"] == -2
    assert checks.answer(second)["chenh_nguon_dpt_hose"] == "khong_du_du_lieu"
    assert checks.answer(second)["hf_pct_sau_ra_hose"] == "khong_du_du_lieu"
    assert second.baseline.loc[0, "so_ma_mendeley"] == 0
    assert second.sensitivity.loc[0, "so_ma_hf_sau"] == 0
    assert pd.isna(second.sensitivity.loc[0, "chenh_nguon_dpt_sau"])
    assert checks.answer(clean)["so_ma_bat_dong"] == 2


def test_tra_loi_cau_hoi_dung_chung_bang_goc(
    clean: pd.DataFrame, checks: ReportChecks, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    calls = []
    original = checks.analyzer.per_ticker

    def record(frame: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        calls.append(tuple(by))
        return original(frame, by)

    monkeypatch.setattr(checks.analyzer, "per_ticker", record)
    result = analyze_sessions(clean, checks)
    assert not list(tmp_path.iterdir())
    assert calls.count(("market", "subgroup")) == 1
    assert sum("quarter" not in cols for cols in calls) == 1
    baseline, review, sensitivity = result.catalogs
    assert baseline.loc[0, "so_ma_chung"] == 1
    assert baseline.loc[0, "so_ma_hop"] == 3
    assert baseline.loc[0, "mendeley_pct"] == 5
    assert baseline.loc[0, "hf_pct"] == 7
    assert review.loc[review["uu_tien_ra"], "ticker"].tolist() == ["C"]
    assert sensitivity.loc[0, "hf_pct_sau"] == 3
    assert result.tables["b15"]["chenh_goc_dpt"].eq(-2).all()
    assert result.tables["b14"]["chenh_nguon_dpt"].tolist() == [-2, 0]
    scenarios = result.tables["b13"]
    expected = ["", "", "B, C", "A, B, C"]
    assert scenarios.columns[-1] == "ma_bi_loai"
    assert scenarios["ma_bi_loai"].tolist() == expected
    assert scenarios.loc[2, "so_ma_chung"] == scenarios.loc[2, "so_ma_hop"] == 1
    assert scenarios["nguong_phien"].tolist() == [0, 0, 2, 3]
    assert scenarios["chenh_nguon_dpt"].iloc[:3].tolist() == [-2, 0, 0]
    assert scenarios.loc[3, "so_ma_hf"] == scenarios.loc[3, "so_ma_mendeley"] == 0
    assert pd.isna(scenarios.loc[3, "chenh_nguon_dpt"])
    assert result.metrics["chenh_nguon_dpt_hose"] == -2
    assert result.metrics["so_ma_uu_tien_ra"] == 1
    tables = export_analysis_tables(result, tmp_path)
    exported = pd.read_csv(tmp_path / "b13_do_nhay_hai_danh_muc.csv", keep_default_na=False)
    assert exported["ma_bi_loai"].tolist() == expected
    assert exported.loc[3, "chenh_nguon_dpt"] == ""
    assert tables["so_sanh_danh_muc.csv"] is baseline
    pd.testing.assert_frame_equal(pd.read_csv(tmp_path / "so_sanh_danh_muc.csv"), baseline)
    pd.testing.assert_frame_equal(scenarios.iloc[:1][baseline.columns], baseline)
    before = list(calls)
    renderer = ChartRenderer.from_analyzer(checks.analyzer)
    data = prepare_chart_data(clean, checks, result=result)
    assert data.baseline is baseline and data.sensitivity is sensitivity
    assert data.quarterly is result.tables["b14"] and data.subgroups is result.tables["b10"]
    assert data.hf_tickers is result.hf_tickers
    assert len(renderer.render(data, tmp_path / "fig")) == 5
    assert calls == before
