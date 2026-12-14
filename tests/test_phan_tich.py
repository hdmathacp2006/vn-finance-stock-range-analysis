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
from src.bien_do_co_phieu.lop_co_so import ProjectError
from src.bien_do_co_phieu.phan_tich import (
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
