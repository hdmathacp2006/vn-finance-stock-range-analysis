"""Kiem thu (tests) cho bieu do, so sanh danh muc, phan ra nhom con HF va CLI."""
import inspect
import json
import math
import sys
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pytest
import yaml
from PIL import Image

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
from src.bien_do_co_phieu.lop_co_so import ProjectError, write_json_mapping
from src.bien_do_co_phieu.phan_tich import RangeAnalyzer, ReportChecks
from src.bien_do_co_phieu.xuat_ket_qua import ANALYSIS_NAMES, AUDIT_NAMES

SAMPLE_CLEAN = Path("tests/du_lieu_mau/phien_sach_mau.csv")


def load_sample() -> pd.DataFrame:
    """Doc bo du lieu mau sach co dinh de chay kiem thu offline."""
    return pd.read_csv(SAMPLE_CLEAN)


def test_bien_do_co_phieu_public_exports() -> None:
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
    assert tuple(inspect.signature(ve_bieu_do).parameters) == ("df", "thu_muc_ra")
    df = load_sample().assign(
        industry="Bất động sản", sector="Finance"
    )
    df.loc[df["subgroup"] == "ca_hai", "industry"] = "Trung gian tín dụng"
    out_dir = tmp_path / "charts"
    paths = ve_bieu_do(df, out_dir)
    expected = [
        "h1_so_sanh_danh_muc.png",
        "h2_giao_va_bat_dong.png",
        "h3_do_nhay_danh_muc.png",
        "h4_chenh_lech_theo_quy.png",
        "h5_phan_ra_nhom_con_hf.png",
    ]
    assert [p.name for p in paths] == expected
    for path in paths:
        assert path.parent == out_dir
        assert path.exists()
        raw_bytes = path.read_bytes()
        assert len(raw_bytes) > 0
        assert raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(list(out_dir.iterdir())) == 5


def test_chart_renderer_render_dung_bang_truyen_vao(tmp_path: Path) -> None:
    df = load_sample().assign(industry="Bất động sản", sector="Finance")
    df.loc[df["subgroup"] == "ca_hai", "industry"] = "Trung gian tín dụng"
    config = load_config()
    custom_q = pd.DataFrame([
        {"quarter": "2022Q1", "market": "HOSE", "chenh_nguon_dpt": -0.3},
        {"quarter": "2022Q2", "market": "HOSE", "chenh_nguon_dpt": -0.5},
    ])
    custom_sub = pd.DataFrame([
        {
            "market": "HOSE", "nhom_hf": "dong_thuan", "so_ma": 2,
            "median_pct": 2.0, "q1_pct": 1.0, "q3_pct": 3.0,
        },
        {
            "market": "HOSE", "nhom_hf": "bds_chi_hf", "so_ma": 2,
            "median_pct": 4.0, "q1_pct": 3.5, "q3_pct": 4.5,
        },
    ])
    analyzer = RangeAnalyzer(config)
    paths = ChartRenderer.from_analyzer(analyzer).render_sessions(
        df, tmp_path / "with_tables", ReportChecks(analyzer),
        quarterly=custom_q, hf_subgroups=custom_sub,
    )
    assert len(paths) == 5
    assert paths[-2].name == "h4_chenh_lech_theo_quy.png"
    assert paths[-1].name == "h5_phan_ra_nhom_con_hf.png"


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

    no_hf = df[df["subgroup"] == "chi_mendeley"].assign(
        industry="Trung gian tín dụng", sector="Retail",
    )
    paths_4 = ve_bieu_do(no_hf, tmp_path / "no_hf")
    assert len(paths_4) == 4


def test_chart_renderer_oop_va_dpi(tmp_path: Path) -> None:
    analyzer = RangeAnalyzer.from_config_path()
    renderer = ChartRenderer(analyzer.market_labels, analyzer.markets, analyzer.seed, dpi=180)
    assert len(ChartRenderer.from_config_path(dpi=150)) == 5
    assert len(renderer) == 5
    assert renderer.dpi == 180
    assert "dpi=180" in repr(renderer)
    assert renderer.market_labels(["HOSE", "XXX"])[1] == "XXX"
    with pytest.raises(ProjectError, match="dpi"):
        ChartRenderer.from_analyzer(analyzer, dpi=100)
    with pytest.raises(ProjectError, match="dpi"):
        ChartRenderer({"HOSE": "HOSE"}, ["HOSE"], 1, dpi=True)  # type: ignore[arg-type]
    with pytest.raises(ProjectError, match="RangeAnalyzer"):
        ChartRenderer.from_analyzer("invalid")  # type: ignore[arg-type]
    with pytest.raises(ProjectError, match="market_labels"):
        ChartRenderer("invalid", ["HOSE"], 1)  # type: ignore[arg-type]
    with pytest.raises(ProjectError, match="markets"):
        ChartRenderer({}, [], 1)
    with pytest.raises(ProjectError, match="seed"):
        ChartRenderer({}, ["HOSE"], "1")  # type: ignore[arg-type]


def test_chart_renderer_luu_png_dung_dpi(tmp_path: Path) -> None:
    from matplotlib.figure import Figure

    sizes = {}
    for dpi in (150, 200):
        fig = Figure(figsize=(2, 1))
        fig.subplots()
        path = ChartRenderer({"HOSE": "HOSE"}, ["HOSE"], 1, dpi=dpi).save(
            fig, tmp_path / str(dpi), "x.png"
        )
        sizes[dpi] = Image.open(path).size
    assert sizes == {150: (300, 150), 200: (400, 200)}


def test_chart_renderer_thieu_bang_baseline_bao_loi(tmp_path: Path) -> None:
    from src.bien_do_co_phieu.du_lieu_ve import ChartData

    renderer = ChartRenderer.from_config_path()
    with pytest.raises(ProjectError, match="baseline"):
        renderer.render(ChartData(), tmp_path / "x")
    assert not (tmp_path / "x").exists()


def build_mini_repo(root: Path, date_format: str = "%Y-%m-%d") -> Path:
    """Tao thu muc du lieu mini co lap de kiem thu CLI offline."""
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
            else "Bất động sản"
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
    cfg["tep_nguon"] = {
        p.relative_to(root).as_posix(): {"bytes": p.stat().st_size, "sha256": file_hash(p)}
        for p in files
    }
    (root / "cau_hinh.yaml").write_text(yaml.safe_dump(cfg), encoding="utf8")
    return zip_path


def test_cli_main_tat_ca_voi_dinh_dang_ngay_khac(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    expected = load_sample()[["ticker", "date"]].sort_values(["ticker", "date"])
    date_format = "%d/%m/%Y"
    build_mini_repo(tmp_path, date_format)
    monkeypatch.chdir(tmp_path)
    config = load_config()
    config["phan_tich"]["dinh_dang_ngay"] = date_format
    config["dpi_bieu_do"] = 200
    alternate = Path("alternate.yaml")
    alternate.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf-8")

    assert cli_main(["--giai-doan", "tat-ca", "--cau-hinh", str(alternate)]) == 0
    assert ChartRenderer.from_config_path(alternate).dpi == 200
    chart_dir = Path(config["dau_ra"]["hinh"])
    with Image.open(chart_dir / "h1_so_sanh_danh_muc.png") as chart:
        assert round(chart.info["dpi"][0]) == 200

    config["dpi_bieu_do"] = 149
    alternate.write_text(yaml.safe_dump(config, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ProjectError, match="dpi_bieu_do"):
        load_config(alternate)

    actual = pd.read_csv(config["dau_ra"]["sach"])
    actual = actual[["ticker", "date"]].sort_values(["ticker", "date"])
    pd.testing.assert_frame_equal(actual.reset_index(drop=True), expected.reset_index(drop=True))


def test_cli_main_lam_sach_dung_cau_hinh_duoc_chon(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ap dung nhat quan anh xa nganh duoc chon qua cac giai doan CLI."""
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


def test_cli_main_tat_ca_va_loi(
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
    stages = ("nap", "lam-sach", "phan-tich", "bieu-do")
    assert captured.out.splitlines() == [f"[xong] {stage}" for stage in stages]
    assert not captured.err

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
    assert len(summary["ket_qua"]) >= 3
    assert all(
        type(value) in (int, str) or (type(value) is float and math.isfinite(value))
        for value in summary["ket_qua"].values()
    )
    assert set(summary["thong_ke_lam_sach"]) == {
        "gia_tri_thieu", "ban_ghi_trung", "kieu_sai", "danh_muc_chuan_hoa",
    }
    assert all(type(value) is int and value >= 0 for value in summary["thong_ke_lam_sach"].values())
    for source in summary["nguon_du_lieu"]:
        assert set(source) == {"ten", "loai", "duong_dan"}
        assert Path(source["duong_dan"]).exists()
    for name in [*summary["hinh"], *summary["bang"]]:
        path = Path(name)
        assert not path.is_absolute() and path.is_file()
    assert summary["so_dong_sach"] == 24
    assert len(summary["hinh"]) == 5
    assert len(summary["bang"]) == len(AUDIT_NAMES) + len(ANALYSIS_NAMES)
    assert "ket_qua/bang/so_sanh_danh_muc.csv" in summary["bang"]
    assert "ket_qua/bang/b13_do_nhay_hai_danh_muc.csv" in summary["bang"]
    assert "ket_qua/bang/b10_phan_ra_nhom_con_hf.csv" in summary["bang"]
    assert "ket_qua/bang/b10_hoi_quy_kiem_soat_ra_soat.csv" not in summary["bang"]
    assert "ket_qua/bang/b11_phan_loai_uu_tien_ra.csv" not in summary["bang"]
    assert "ket_qua/bang/b12_xep_hang_ra_soat_ml.csv" not in summary["bang"]
    assert "chenh_nguon_dpt_hose" in summary["ket_qua"]
    assert "so_ma_uu_tien_ra" in summary["ket_qua"]
    assert "hf_bds_chi_hf_pct_hnx" in summary["ket_qua"]
    assert "so_quy_am_hose" in summary["ket_qua"]
    assert (tmp_path / "ket_qua" / "nhat_ky.log").exists()
    assert zip_path.read_bytes() == raw_bytes
    log_lines = (tmp_path / "ket_qua/nhat_ky.log").read_text(encoding="utf8").splitlines()
    stage_lines = [line for line in log_lines if " | giai_doan=" in line]
    assert len(stage_lines) == len(stages)
    for stage, line in zip(stages, stage_lines, strict=True):
        fields = dict(part.split("=", 1) for part in line.split(" | ")[2:] if "=" in part)
        assert fields["giai_doan"] == stage
        assert fields["bat_dau"] and fields["ly_do"]
        assert int(fields["loai"]) == int(fields["vao"]) - int(fields["ra"])
    assert "vao=24 | ra=24 | loai=0 | ra_bang=14" in log_lines[-2]
    assert "vao=24 | ra=24 | loai=0 | ra_hinh=5" in log_lines[-1]
    summary_path = Path("ket_qua/tom_tat.json")
    saved_summary = summary_path.read_bytes()
    with pytest.raises(ProjectError, match="tom_tat.json"):
        write_json_mapping(summary_path, {"ket_qua": {"invalid": float("nan")}})
    assert summary_path.read_bytes() == saved_summary

    with pytest.raises(SystemExit) as exc_info:
        cli_main(["--giai-doan", "sai-ten"])
    assert exc_info.value.code != 0
    for argv in (["--giai", "nap"], ["--giai-doan", "nap", "--cau", "cau_hinh.yaml"]):
        with pytest.raises(SystemExit) as error:
            cli_main(argv)
        assert error.value.code == 2
    assert "Traceback" not in capsys.readouterr().err

    err_code = cli_main(
        ["--giai-doan", "nap", "--cau-hinh", "khong_ton_tai.yaml"]
    )
    assert err_code != 0


def test_cli_main_tu_choi_csv_sach_bi_sua(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Khong cho phep dung tep CSV sach da bi sua cho phan tich va bieu do."""
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    for stage in ("nap", "lam-sach"):
        assert cli_main(["--giai-doan", stage]) == 0
    clean = Path(load_config()["dau_ra"]["sach"])
    clean.write_bytes(clean.read_bytes() + b"\n")
    for stage in ("phan-tich", "bieu-do"):
        assert cli_main(["--giai-doan", stage]) == 1


def test_cli_main_tu_choi_tiep_nhan_bi_sua(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli_main(["--giai-doan", "nap"]) == 0
    meta = Path(load_config()["dau_ra"]["thong_tin_nap"])
    meta.write_text("{}", encoding="utf8")
    assert cli_main(["--giai-doan", "lam-sach"]) == 1


def test_cli_main_bao_loi_thieu_tep_nguon(tmp_path, monkeypatch, capsys):
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    Path("data/external/vietnam.csv").unlink()
    assert cli_main(["--giai-doan", "nap"]) != 0
    assert "data/external/vietnam.csv" in capsys.readouterr().err


def test_cli_main_phat_hien_con_tro_lfs(tmp_path, monkeypatch, capsys):
    archive = build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    archive.write_text("version https://git-lfs.github.com/spec/v1", encoding="utf-8")
    assert cli_main(["--giai-doan", "nap"]) != 0
    assert "git lfs pull" in capsys.readouterr().err


def test_cli_main_phat_hien_sai_sha256_cung_kich_thuoc(tmp_path, monkeypatch, capsys):
    archive = build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    content = archive.read_bytes()
    archive.write_bytes(bytes([content[0] ^ 1]) + content[1:])
    assert cli_main(["--giai-doan", "nap"]) != 0
    assert "SHA-256 mismatch" in capsys.readouterr().err


def test_cli_main_doi_nguong_vo_hieu_hoa_ket_qua_cu(tmp_path, monkeypatch):
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    cfg = load_config()
    assert cli_main(["--giai-doan", "tat-ca"]) == 0
    cfg["phan_tich"]["nguong_phien"] = [2, 100]
    Path("cau_hinh.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    assert cli_main(["--giai-doan", "phan-tich"]) == 0
    summary = json.loads(Path(cfg["dau_ra"]["tom_tat"]).read_text(encoding="utf-8"))
    assert len(summary["bang"]) == len(AUDIT_NAMES) + len(ANALYSIS_NAMES) and not summary["hinh"]
    assert "hf_bds_chi_hf_pct_hnx" in summary["ket_qua"]
    assert Path("ket_qua/bang/b10_phan_ra_nhom_con_hf.csv").exists()
    assert not Path("ket_qua/hinh/h4_chenh_lech_theo_quy.png").exists()
    assert not Path("ket_qua/hinh/h5_phan_ra_nhom_con_hf.png").exists()
    assert cli_main(["--giai-doan", "nap"]) == 0
    summary = json.loads(Path(cfg["dau_ra"]["tom_tat"]).read_text(encoding="utf-8"))
    assert summary["so_dong_sach"] == 0 and not summary["ket_qua"]
    assert not summary["hinh"] and not summary["bang"]


def test_cli_main_doi_manifest_vo_hieu_hoa_tiep_nhan(tmp_path, monkeypatch):
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli_main(["--giai-doan", "nap"]) == 0
    cfg = load_config()
    name = next(iter(cfg["tep_nguon"]))
    cfg["tep_nguon"][name]["sha256"] = "0" * 64
    Path("cau_hinh.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")
    assert cli_main(["--giai-doan", "lam-sach"]) == 1


def test_cli_main_tat_ca_ghi_nhat_ky_moi(tmp_path, monkeypatch) -> None:
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    path = Path(load_config()["dau_ra"]["log"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("OLD_LOG_TOKEN", encoding="utf8")
    assert cli_main(["--giai-doan", "tat-ca"]) == 0
    log = path.read_text(encoding="utf8")
    assert "OLD_LOG_TOKEN" not in log
    assert log.count("giai_doan=") == 4
