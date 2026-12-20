"""Diem vao CLI: ghep cac doi tuong that roi giao cho `PipelineRunner` dieu phoi."""

import argparse
import sys
from pathlib import Path

from src.bien_do_co_phieu.bieu_do import ChartRenderer
from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.dieu_phoi import STAGES, PipelineRunner
from src.bien_do_co_phieu.doi_chieu import ReportChecks
from src.bien_do_co_phieu.lop_co_so import ProjectError
from src.bien_do_co_phieu.nap import DataLoader
from src.bien_do_co_phieu.phan_tich import RangeAnalyzer
from src.bien_do_co_phieu.xac_minh_nguon import SourceSnapshotVerifier

__all__ = ["STAGES", "PipelineRunner", "build_parser", "build_runner", "main"]


def build_runner(config_path: str | Path = "cau_hinh.yaml") -> PipelineRunner:
    """Ghep cac doi tuong that tu mot cau hinh duy nhat va tao `PipelineRunner`.

    Tham so:
        config_path: Duong dan tuong doi den tep cau hinh YAML.

    Tra ve:
        PipelineRunner da nhan bo xac minh, bo nap, bo doi chieu va bo ve.

    Ngoai le:
        ProjectError: Khi cau hinh khong hop le.
        OSError: Khi khong the mo tep log.
    """
    config = load_config(Path(config_path))
    analyzer = RangeAnalyzer.from_config(config)
    return PipelineRunner(
        config,
        verifier=SourceSnapshotVerifier(config),
        loader=DataLoader(config),
        checks=ReportChecks(analyzer),
        renderer=ChartRenderer.from_analyzer(analyzer, config["dpi_bieu_do"]),
    )


def build_parser() -> argparse.ArgumentParser:
    """Tao bo phan tich tham so dong lenh (CLI) cho `chay.py`.

    Tham so:
        Khong co (None).

    Tra ve:
        Doi tuong `argparse.ArgumentParser` da cau hinh.

    Ngoai le:
        Khong co (None).
    """
    parser = argparse.ArgumentParser(
        description="Chay quy trinh phan tich bien do gia co phieu tai chinh.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--giai-doan",
        required=True,
        choices=STAGES,
        help="Giai doan can chay trong quy trinh.",
    )
    parser.add_argument(
        "--cau-hinh",
        default="cau_hinh.yaml",
        help="Duong dan tuong doi den tep cau hinh YAML.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Doc tham so CLI, chay giai doan duoc yeu cau va xu ly ngoai le.

    Tham so:
        argv: Danh sach tham so tuy chon; mac dinh lay tu `sys.argv[1:]`.

    Tra ve:
        Ma thoat tien trinh (`0` neu thanh cong, `1` neu that bai).

    Ngoai le:
        SystemExit: Tham so sai hoac argparse in tro giup.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    runner: PipelineRunner | None = None
    try:
        runner = build_runner(args.cau_hinh)
        runner.run(args.giai_doan)
        return 0
    except ProjectError as exc:
        if runner is not None:
            runner.logger.error("ProjectError: %s", exc)
        print(f"[loi] {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        if runner is not None:
            runner.logger.exception("UnexpectedError: %s", exc)
        print(f"[loi] Khong the hoan thanh: {exc}", file=sys.stderr)
        return 1
    finally:
        if runner is not None:
            runner.close()


if __name__ == "__main__":
    raise SystemExit(main())
