"""Tests for charts, quarterly/LOO analysis, ML pipelines, and CLI."""
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pytest
import yaml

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
    order_markets,
    read_json_mapping,
    write_json_mapping,
)
from src.bien_do_co_phieu.phan_tich import RangeAnalyzer
from src.bien_do_co_phieu.phan_tich_hoc_may import ExplanatoryModeler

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
    from src.bien_do_co_phieu.dau_van_tay import file_hash

    files = [p for p in (root / "data").rglob("*") if p.is_file()]
    (root / "sources.md").write_text(
        "\n".join(
            f"`{p.relative_to(root).as_posix()}` | {p.stat().st_size} | `{file_hash(p)}`"
            for p in files
        ),
        encoding="utf8",
    )
    cfg["drive"] = {
        "manifest": "sources.md",
        "timeout": 5,
        "files": {p.name: p.name for p in files},
        "thu_muc": "drive",
    }
    (root / "cau_hinh.yaml").write_text(yaml.safe_dump(cfg), encoding="utf8")
    return zip_path


def test_chay_cli_tat_ca_voi_dinh_dang_ngay_khac(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    expected = load_sample()[["ticker", "date"]].sort_values(["ticker", "date"])
    date_format = "%d/%m/%Y"
    build_mini_repo(tmp_path, date_format)
    monkeypatch.chdir(tmp_path)
    config = load_config()
    config["phan_tich"]["dinh_dang_ngay"] = date_format
    alternate = Path("alternate.yaml")
    alternate.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf-8")

    assert cli_main(["--giai-doan", "tat-ca", "--cau-hinh", str(alternate)]) == 0

    actual = pd.read_csv(config["dau_ra"]["sach"])
    actual = actual[["ticker", "date"]].sort_values(["ticker", "date"])
    pd.testing.assert_frame_equal(actual.reset_index(drop=True), expected.reset_index(drop=True))


def test_chay_cli_lam_sach_dung_cau_hinh_duoc_chon(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Apply the requested industry mapping consistently across CLI stages."""
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)

    alternate = Path("alternate.yaml")
    config = load_config()
    config["phan_tich"]["nganh_tai_chinh"] = ["Other industry"]
    alternate.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf-8")

    for stage in ("nap", "lam-sach"):
        assert cli_main(["--giai-doan", stage, "--cau-hinh", str(alternate)]) == 0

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
    assert len(summary["bang"]) == 11
    assert "san_chenh_lon_nhat" in summary["ket_qua"]
    assert "ml_logistic_roc_auc" in summary["ket_qua"]
    assert (tmp_path / "ket_qua" / "nhat_ky.log").exists()
    assert zip_path.read_bytes() == raw_bytes
    chart_line = (tmp_path / "ket_qua/nhat_ky.log").read_text(encoding="utf8").splitlines()[-1]
    assert "giai_doan=bieu-do" in chart_line and "loai=0 " in chart_line

    with pytest.raises(SystemExit) as exc_info:
        cli_main(["--giai-doan", "sai-ten"])
    assert exc_info.value.code != 0

    err_code = cli_main(
        ["--giai-doan", "nap", "--cau-hinh", "khong_ton_tai.yaml"]
    )
    assert err_code != 0

def test_goi_sach_tach_biet_va_doi_chieu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject incorrect packages before creating any output."""
    from cong_cu.goi_sach import CleanPackage
    from src.bien_do_co_phieu.dau_van_tay import file_hash

    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    for stage in ("nap", "lam-sach"):
        assert cli_main(["--giai-doan", stage]) == 0
    cfg = load_config()
    package = CleanPackage(cfg)
    archive = Path("v2.zip")
    digest = package.publish(archive, "fixture")
    target = Path("nhan")
    config = Path("cau_hinh.yaml")
    with pytest.raises(ValueError, match="SHA-256"):
        package.receive(archive, "0" * 64, target, config)
    cfg["phan_tich"]["sector_tai_chinh"] = "Other"
    with pytest.raises(ValueError, match="cau hinh"):
        CleanPackage(cfg).receive(archive, digest, target, config)
    assert not target.exists()
    assert package.receive(archive, digest, target, config) == "fixture"
    for path in package.paths:
        assert file_hash(target / path) == file_hash(path)
    with pytest.raises(FileExistsError):
        package.receive(archive, digest, target, config)
    with ZipFile(archive, "a") as zf:
        zf.writestr("../bad", "bad")
    with pytest.raises(ValueError, match="danh sach"):
        package.receive(archive, file_hash(archive), Path("bad-output"), config)
    assert not Path("bad").exists()
    package.paths[2].unlink()
    with pytest.raises(FileNotFoundError):
        package.publish(Path("other.zip"), "fixture")


def test_reject_changed_interim(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli_main(["--giai-doan", "nap"]) == 0
    meta = Path(load_config()["dau_ra"]["thong_tin_nap"])
    meta.write_text("{}", encoding="utf8")
    assert cli_main(["--giai-doan", "lam-sach"]) == 1


def test_drive_end_to_end_without_local_raw(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Read all fixture inputs from a separate Drive folder and keep them immutable."""
    from src.bien_do_co_phieu.dau_van_tay import file_hash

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
    result = json.loads(Path("ket_qua/tom_tat.json").read_text(encoding="utf8"))
    assert result["so_dong_sach"] == 24 and len(result["hinh"]) == 5
    before = file_hash(Path(config["dau_ra"]["sach"]))
    reference = Path("drive/external/vietnam.csv")
    reference.write_bytes(b"corrupt")
    assert cli_main(args) == 1
    assert file_hash(Path(config["dau_ra"]["sach"])) == before
    with pytest.raises(SystemExit):
        cli_main(["--giai-doan", "tat-ca", "--drive"])


def test_drive_download_requires_matching_form(monkeypatch: pytest.MonkeyPatch) -> None:
    """Do not accept login pages or an unrelated download as input."""
    from email.message import Message
    from io import BytesIO
    from src.bien_do_co_phieu import nguon_drive

    def unavailable(*args, **kwargs):
        body = BytesIO(b"<html>unavailable</html>")
        body.headers = Message()
        body.headers["Content-Type"] = "text/html"
        return body

    monkeypatch.setattr(nguon_drive, "urlopen", unavailable)
    snapshot = nguon_drive.DriveSnapshot(load_config(), None)
    with pytest.raises(ProjectError, match="unavailable"):
        snapshot._download("fixture")


def test_auto_downloads_only_missing_input(tmp_path, monkeypatch):
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    ref = Path("data/external/vietnam.csv")
    stored = Path("drive/external/vietnam.csv")
    stored.parent.mkdir(parents=True)
    ref.rename(stored)
    assert cli_main(["--giai-doan", "nap"]) == 0
    assert not ref.exists()
    assert "local=3 | drive=1" in Path("ket_qua/nhat_ky.log").read_text(encoding="utf8")


def test_auto_stops_before_download_if_corrupt(tmp_path, monkeypatch):
    from src.bien_do_co_phieu.nguon_drive import DriveSnapshot

    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    Path("data/external/vietnam.csv").unlink()
    path = Path("data/raw/Company_list.csv")
    path.write_bytes(b"x" * path.stat().st_size)
    monkeypatch.setattr(DriveSnapshot, "_copy", lambda *a: pytest.fail("Drive was used"))
    assert cli_main(["--giai-doan", "nap"]) == 1
    assert "SHA-256" in Path("ket_qua/nhat_ky.log").read_text(encoding="utf8")


@pytest.mark.parametrize("mode,expected", [("local", 1), ("auto", 0), ("drive", 0)])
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
