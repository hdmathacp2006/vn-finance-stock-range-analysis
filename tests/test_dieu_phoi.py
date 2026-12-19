"""Kiem thu PipelineRunner, diem ghep o CLI va ket qua khi bang da tinh bi thieu hoac sai."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from chay import main as cli_main
from src.bien_do_co_phieu.bieu_do import ChartRenderer
from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.lop_co_so import ProjectError
from src.bien_do_co_phieu.phan_tich import RangeAnalyzer, ReportChecks
from test_bieu_do import build_mini_repo


def run_cli_full(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    """Chay tat-ca tren du lieu mini va tra ve noi dung cac PNG de so sanh."""
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert cli_main(["--giai-doan", "tat-ca"]) == 0
    return {p.name: p.read_bytes() for p in Path("ket_qua/hinh").glob("*.png")}


def rewrite_receipt_entry(table: Path, mutate) -> None:
    """Sua mot bang da liet ke va cap nhat SHA-256 trong metadata cho khop."""
    from src.bien_do_co_phieu.lop_co_so import file_hash, read_json_mapping, write_json_mapping

    receipt_path = Path(load_config()["dau_ra"]["thong_tin_phan_tich"])
    receipt = read_json_mapping(receipt_path)
    mutate(table)
    if table.exists():
        receipt["tep"][table.as_posix()] = file_hash(table)
    else:
        receipt["tep"].pop(table.as_posix())
    write_json_mapping(receipt_path, receipt)


def test_chay_tat_ca_buoc_ve_khong_tinh_lai_bang_da_co(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Theo doi luong: buoc ve trong tat-ca khong goi lai phep tinh trung vi theo ma."""
    from chay import build_runner

    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)
    runner = build_runner()
    calls: list[str] = []
    original = runner.analyzer.per_ticker

    def record(frame: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        calls.append("per_ticker")
        return original(frame, by)

    monkeypatch.setattr(runner.analyzer, "per_ticker", record)
    run_charts = runner.run_charts
    seen: list[tuple[int, int]] = []

    def spy_charts(result=None):
        before = len(calls)
        paths = run_charts(result)
        seen.append((before, len(calls)))
        return paths

    monkeypatch.setattr(runner, "run_charts", spy_charts)
    try:
        runner.run("tat-ca")
    finally:
        runner.close()
    assert calls and len(seen) == 1
    assert seen[0][0] == seen[0][1] > 0


def test_runner_nhan_thanh_phan_qua_init_va_chay_tuong_thich() -> None:
    import chay
    from src.bien_do_co_phieu.dieu_phoi import PipelineRunner

    assert chay.PipelineRunner is PipelineRunner
    assert chay.STAGES == ("nap", "lam-sach", "phan-tich", "bieu-do", "tat-ca")
    with pytest.raises(TypeError):
        PipelineRunner(load_config())  # type: ignore[call-arg]
    config = load_config()
    analyzer = RangeAnalyzer.from_config(config)
    with pytest.raises(ProjectError, match="verifier"):
        PipelineRunner(
            config, verifier="x", loader=None,  # type: ignore[arg-type]
            checks=ReportChecks(analyzer),
            renderer=ChartRenderer.from_analyzer(analyzer),
        )


def test_cli_bieu_do_rieng_dung_lai_bang_da_xac_minh(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = run_cli_full(tmp_path, monkeypatch)
    for png in Path("ket_qua/hinh").glob("*.png"):
        png.unlink()
    assert cli_main(["--giai-doan", "bieu-do"]) == 0
    again = {p.name: p.read_bytes() for p in Path("ket_qua/hinh").glob("*.png")}
    assert again == first
    assert Path("ket_qua/bang/b14_hai_danh_muc_theo_quy.csv").exists()


@pytest.mark.parametrize("sua", ["xoa_tep", "bo_khoi_metadata", "sai_luoc_do", "sai_hash"])
def test_cli_bieu_do_rieng_bang_thieu_hoac_sai_thi_tinh_lai(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sua: str
) -> None:
    """Bang da liet ke bi thieu/sai hoac metadata khong chua bang can ve: tinh lai tu bang sach."""
    first = run_cli_full(tmp_path, monkeypatch)
    table = Path("ket_qua/bang/b14_hai_danh_muc_theo_quy.csv")
    if sua == "xoa_tep":
        table.unlink()
    elif sua == "bo_khoi_metadata":
        rewrite_receipt_entry(table, lambda path: path.unlink())
    elif sua == "sai_luoc_do":
        rewrite_receipt_entry(
            table, lambda path: path.write_text("market,gia_tri\nHOSE,1\n", encoding="utf-8")
        )
    else:
        table.write_text(table.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    for png in Path("ket_qua/hinh").glob("*.png"):
        png.unlink()
    assert cli_main(["--giai-doan", "bieu-do"]) == 0
    again = {p.name: p.read_bytes() for p in Path("ket_qua/hinh").glob("*.png")}
    assert again == first
    assert not Path("ket_qua/bang/b10_phan_ra_nhom_con_hf.csv").exists()
    assert not Path(load_config()["dau_ra"]["thong_tin_phan_tich"]).exists()


def test_cli_ma_thoat_khac_khong_khi_ve_hinh_loi(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    build_mini_repo(tmp_path)
    monkeypatch.chdir(tmp_path)

    def fail(self, fig, output, filename):
        raise ProjectError("cannot save chart")

    monkeypatch.setattr(ChartRenderer, "save", fail)
    assert cli_main(["--giai-doan", "tat-ca"]) == 1
    assert "[loi] cannot save chart" in capsys.readouterr().err


def test_read_analysis_result_tra_none_khi_metadata_thieu_bang(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from chay import build_runner
    from src.bien_do_co_phieu.lop_co_so import read_json_mapping
    from src.bien_do_co_phieu.xuat_ket_qua import read_analysis_result

    run_cli_full(tmp_path, monkeypatch)
    runner = build_runner()
    try:
        receipt = read_json_mapping(Path(runner.config["dau_ra"]["thong_tin_phan_tich"]))
        clean = pd.read_csv(runner.config["dau_ra"]["sach"], keep_default_na=False)
        assert read_analysis_result(receipt, clean, runner.checks) is not None
        trimmed = {**receipt, "tep": {
            name: digest for name, digest in receipt["tep"].items()
            if not name.endswith("b10_phan_ra_nhom_con_hf.csv")
        }}
        assert read_analysis_result(trimmed, clean, runner.checks) is None
    finally:
        runner.close()
