"""Tests for charts, quarterly/LOO analysis, ML pipelines, and CLI."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chay import main as cli_main
from src.bien_do_co_phieu import (
    lam_sach,
    nap_du_lieu,
    thong_ke_lam_sach,
    tong_hop,
    tra_loi_cau_hoi,
    ve_bieu_do,
)
from src.bien_do_co_phieu.bieu_do import ChartRenderer
from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.lop_co_so import (
    ProjectError,
)
from src.bien_do_co_phieu.phan_tich import RangeAnalyzer

SAMPLE_CLEAN = Path("tests/du_lieu_mau/phien_sach_mau.csv")


def load_sample() -> pd.DataFrame:
    """Read the deterministic sample clean dataset for offline tests."""
    return pd.read_csv(SAMPLE_CLEAN)


def test_public_package_exports() -> None:
    for fn in (
        nap_du_lieu,
        lam_sach,
        thong_ke_lam_sach,
        tong_hop,
        tra_loi_cau_hoi,
        ve_bieu_do,
    ):
        assert callable(fn)


def test_ve_bieu_do_tao_nam_tep_png(tmp_path: Path) -> None:
    df = load_sample()
    out_dir = tmp_path / "charts"
    paths = ve_bieu_do(df, out_dir)
    expected = [
        "h1_muc.png",
        "h2_do_nhay.png",
        "h3_phan_bo_ma.png",
        "h4_theo_quy.png",
        "h5_hoi_quy_kiem_soat.png",
    ]
    assert [p.name for p in paths] == expected
    for path in paths:
        assert path.parent == out_dir
        assert path.exists()
        raw_bytes = path.read_bytes()
        assert len(raw_bytes) > 0
        assert raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(list(out_dir.iterdir())) == 5


def test_ve_bieu_do_tai_lap_hai_lan(tmp_path: Path) -> None:
    df = load_sample()
    first = ve_bieu_do(df, tmp_path / "run1")
    second = ve_bieu_do(df, tmp_path / "run2")
    assert [p.name for p in first] == [p.name for p in second]
    for p1, p2 in zip(first, second):
        assert p1.stat().st_size > 0
        assert p2.stat().st_size > 0


def test_ve_bieu_do_ca_bien(tmp_path: Path) -> None:
    df = load_sample()
    with pytest.raises(ProjectError, match="empty table"):
        ve_bieu_do(df.iloc[0:0], tmp_path / "empty")
    assert not (tmp_path / "empty").exists()

    with pytest.raises(ProjectError, match="range_pct"):
        ve_bieu_do(df.drop(columns=["range_pct"]), tmp_path / "missing_col")

    all_na = df.assign(range_pct=pd.NA)
    with pytest.raises(ProjectError, match="range_pct"):
        ve_bieu_do(all_na, tmp_path / "all_na")

    import warnings

    from src.bien_do_co_phieu.phan_tich import ExplanatoryModeler

    analyzer = RangeAnalyzer.from_config_path()
    renderer = ChartRenderer(analyzer)
    modeler = ExplanatoryModeler(analyzer)

    fig_h1 = renderer.range_figure(analyzer.group_levels(df))
    ax_h1 = fig_h1.axes[0]
    badge_ys = [
        t.get_position()[1]
        for t in ax_h1.texts
        if t.get_text().startswith("Δ =")
    ]
    assert badge_ys and ax_h1.get_ylim()[1] > max(badge_ys)

    reg_no_vol = modeler.controlled_gap_regression(df.drop(columns="volume"))
    fig_h5 = renderer.regression_figure(reg_no_vol)
    h5_texts = " ".join(t.get_text() for t in fig_h5.axes[0].texts)
    assert "log_so_phien, log_close" in h5_texts
    assert "log_volume" not in h5_texts

    no_overlap = df.copy()
    no_overlap.loc[no_overlap["group"] == "ca_hai", "date"] = "2021-08-01"
    no_overlap.loc[no_overlap["group"] == "chi_mot", "date"] = "2021-11-01"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        renderer.quarterly_figure(analyzer.quarterly_summary(no_overlap))
    assert not [w for w in caught if "legend" in str(w.message).lower()]


def test_chart_renderer_oop_va_dpi(tmp_path: Path) -> None:
    analyzer = RangeAnalyzer.from_config_path()
    renderer = ChartRenderer(analyzer, dpi=180)
    assert len(renderer) == 5
    assert renderer.dpi == 180
    assert "dpi=180" in repr(renderer)
    assert renderer == renderer
    with pytest.raises(ProjectError, match="dpi"):
        ChartRenderer(analyzer, dpi=100)
    with pytest.raises(ProjectError, match="RangeAnalyzer"):
        ChartRenderer("invalid")  # type: ignore[arg-type]


def build_mini_repo(root: Path, date_format: str = "%Y-%m-%d") -> Path:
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
            out = sub[cols].rename(columns={"date": "time"})
            out["time"] = pd.to_datetime(out["time"]).dt.strftime(date_format)
            zf.writestr(
                f"{cfg['gia']['tien_to']}{ticker}.csv",
                out.to_csv(index=False),
            )

    fin_ind = cfg["phan_tich"]["nganh_tai_chinh"][0]
    tickers = sorted(sample["ticker"].unique())
    mend_rows = []
    api_rows = []
    for ticker in tickers:
        row = sample[sample["ticker"] == ticker].iloc[0]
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
                "Code": ticker,
                "Name": f"CT {ticker}",
                "IndustryName": ind,
                "Exchange": mkt,
            }
        )
        api_rows.append(
            {
                "ticker": ticker,
                "name": f"Co {ticker}",
                "sector": sec,
                "market": mkt,
            }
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
    from src.bien_do_co_phieu.lop_co_so import file_hash

    files = [p for p in (root / "data").rglob("*") if p.is_file()]
    cfg["drive"] = {
        "manifest": {
            p.relative_to(root).as_posix(): {
                "bytes": p.stat().st_size,
                "sha256": file_hash(p),
            }
            for p in files
        },
        "timeout": 5,
        "files": {p.name: p.name for p in files},
        "thu_muc": "drive",
    }
    (root / "cau_hinh.yaml").write_text(yaml.safe_dump(cfg), encoding="utf8")
    return zip_path


def test_chay_cli_tat_ca_voi_dinh_dang_ngay_khac(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    expected = load_sample()[["ticker", "date"]].sort_values(
        ["ticker", "date"]
    )
    date_format = "%d/%m/%Y"
    build_mini_repo(tmp_path, date_format)
    monkeypatch.chdir(tmp_path)
    config = load_config()
    config["phan_tich"]["dinh_dang_ngay"] = date_format
    alternate = Path("alternate.yaml")
    alternate.write_text(
        yaml.safe_dump(config, allow_unicode=True), encoding="utf-8"
    )

    assert (
        cli_main(["--giai-doan", "tat-ca", "--cau-hinh", str(alternate)]) == 0
    )

    actual = pd.read_csv(config["dau_ra"]["sach"])
    actual = actual[["ticker", "date"]].sort_values(["ticker", "date"])
    pd.testing.assert_frame_equal(
        actual.reset_index(drop=True), expected.reset_index(drop=True)
    )


def test_chay_cli_lam_sach_dung_cau_hinh_duoc_chon(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Apply requested industry mapping across CLI stages."""
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)

    alternate = Path("alternate.yaml")
    config = load_config()
    config["phan_tich"]["nganh_tai_chinh"] = ["Other industry"]
    alternate.write_text(
        yaml.safe_dump(config, allow_unicode=True), encoding="utf-8"
    )

    for stage in ("nap", "lam-sach"):
        code = cli_main(
            ["--giai-doan", stage, "--cau-hinh", str(alternate)]
        )
        assert code == 0

    clean = pd.read_csv(config["dau_ra"]["sach"])
    assert set(clean["group"]) == {"chi_mot"}


def test_chay_cli_tat_ca_va_loi(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture,
) -> None:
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
    assert len(summary["hinh"]) == 5
    assert len(summary["bang"]) == 17
    assert "ket_qua/bang/so_sanh_danh_muc.csv" in summary["bang"]
    assert "san_chenh_lon_nhat" in summary["ket_qua"]
    assert "ml_logistic_roc_auc" in summary["ket_qua"]
    assert (tmp_path / "ket_qua" / "nhat_ky.log").exists()
    assert zip_path.read_bytes() == raw_bytes
    log_lines = (
        (tmp_path / "ket_qua/nhat_ky.log").read_text(encoding="utf8")
    ).splitlines()
    chart_line = log_lines[-1]
    assert "giai_doan=bieu-do" in chart_line and "loai=0 " in chart_line

    with pytest.raises(SystemExit) as exc_info:
        cli_main(["--giai-doan", "sai-ten"])
    assert exc_info.value.code != 0

    err_code = cli_main(
        ["--giai-doan", "nap", "--cau-hinh", "khong_ton_tai.yaml"]
    )
    assert err_code != 0


def test_phan_tich_tu_choi_csv_sach_bi_sua(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reject modified clean CSV in analysis and chart stages."""
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    for stage in ("nap", "lam-sach"):
        assert cli_main(["--giai-doan", stage]) == 0
    clean = Path(load_config()["dau_ra"]["sach"])
    clean.write_bytes(clean.read_bytes() + b"\n")
    for stage in ("phan-tich", "bieu-do"):
        assert cli_main(["--giai-doan", stage]) == 1


def test_reject_changed_interim(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli_main(["--giai-doan", "nap"]) == 0
    meta = Path(load_config()["dau_ra"]["thong_tin_nap"])
    meta.write_text("{}", encoding="utf8")
    assert cli_main(["--giai-doan", "lam-sach"]) == 1


def test_drive_end_to_end_without_local_raw(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Read fixture inputs from Drive folder without mutating them."""
    from src.bien_do_co_phieu.lop_co_so import file_hash

    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    config = load_config()
    config["nguon_du_lieu"]["che_do"] = "drive"
    Path("cau_hinh.yaml").write_text(yaml.safe_dump(config), encoding="utf8")
    Path("data").rename("drive")
    args = ["--giai-doan", "tat-ca"]
    assert cli_main(args) == 0
    assert not Path("data/raw").exists()
    assert not Path("data/external").exists()
    result = json.loads(
        Path("ket_qua/tom_tat.json").read_text(encoding="utf8")
    )
    assert result["so_dong_sach"] == 24 and len(result["hinh"]) == 5
    before = file_hash(Path(config["dau_ra"]["sach"]))
    reference = Path("drive/external/vietnam.csv")
    reference.write_bytes(b"corrupt")
    assert cli_main(args) == 1
    assert file_hash(Path(config["dau_ra"]["sach"])) == before
    with pytest.raises(SystemExit):
        cli_main(["--giai-doan", "tat-ca", "--drive"])


def test_drive_download_requires_matching_form(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Do not accept login pages or an unrelated download as input."""
    from email.message import Message
    from io import BytesIO

    from src.bien_do_co_phieu import nap

    def unavailable(*args, **kwargs):
        body = BytesIO(b"<html>unavailable</html>")
        body.headers = Message()
        body.headers["Content-Type"] = "text/html"
        return body

    monkeypatch.setattr(nap, "urlopen", unavailable)
    snapshot = nap.DriveSnapshot(load_config(), None)
    with pytest.raises(ProjectError, match="unavailable"):
        snapshot.open_download("fixture")


def test_auto_downloads_only_missing_input(tmp_path, monkeypatch):
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    ref = Path("data/external/vietnam.csv")
    stored = Path("drive/external/vietnam.csv")
    stored.parent.mkdir(parents=True)
    ref.rename(stored)
    assert cli_main(["--giai-doan", "nap"]) == 0
    assert not ref.exists()
    log_text = Path("ket_qua/nhat_ky.log").read_text(encoding="utf8")
    assert "local=3 | drive=1" in log_text


def test_auto_stops_before_download_if_corrupt(tmp_path, monkeypatch):
    from src.bien_do_co_phieu.nap import DriveSnapshot

    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    Path("data/external/vietnam.csv").unlink()
    path = Path("data/raw/Company_list.csv")
    path.write_bytes(b"x" * path.stat().st_size)
    monkeypatch.setattr(
        DriveSnapshot,
        "copy_input",
        lambda *a: pytest.fail("Drive was used"),
    )
    assert cli_main(["--giai-doan", "nap"]) == 1
    log_text = Path("ket_qua/nhat_ky.log").read_text(encoding="utf8")
    assert "SHA-256" in log_text


@pytest.mark.parametrize(
    "mode,expected", [("local", 1), ("auto", 0), ("drive", 0)]
)
def test_source_selection(tmp_path, monkeypatch, mode, expected):
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    config = load_config()
    config["nguon_du_lieu"]["che_do"] = mode
    Path("cau_hinh.yaml").write_text(yaml.safe_dump(config), encoding="utf8")
    Path("data").rename("drive")
    if mode == "drive":
        Path("data/raw").mkdir(parents=True)
        Path("data/raw/Company_list.csv").write_bytes(b"ignored")
    assert cli_main(["--giai-doan", "nap"]) == expected


def test_config_rejects_unknown_mode(tmp_path):
    config = load_config()
    config["nguon_du_lieu"]["che_do"] = "autoo"
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf8")
    with pytest.raises(ProjectError, match="che_do"):
        load_config(path)
