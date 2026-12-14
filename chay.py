"""CLI entrypoint and pipeline orchestrator for stock range analysis."""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.bien_do_co_phieu.bieu_do import ChartRenderer
from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.lam_sach import CatalogRules, LamSachDuLieu
from src.bien_do_co_phieu.lop_co_so import (
    CleaningLog,
    ProjectError,
    file_hash,
    input_hashes,
    read_json_mapping,
    rules_hash,
    write_json_mapping,
)
from src.bien_do_co_phieu.nap import DataLoader, DriveSnapshot
from src.bien_do_co_phieu.phan_tich import (
    ExplanatoryModeler,
    RangeAnalyzer,
    ReportChecks,
)
from src.bien_do_co_phieu.xuat_ket_qua import (
    build_stage_logger,
    build_summary_payload,
    export_analysis_tables,
    read_interim_table,
    write_clean_outputs,
)

STAGES = ("nap", "lam-sach", "phan-tich", "bieu-do", "tat-ca")


class PipelineRunner:
    """Coordinate ingestion, cleaning, analysis, charts, and logging.

    Tham so:
        config_path: Relative YAML path.
    Tra ve:
        PipelineRunner instance.
    Ngoai le:
        ProjectError: Invalid configuration.
        OSError: Cannot open log.
    """

    def __init__(self, config_path: str | Path = "cau_hinh.yaml") -> None:
        """Initialize pipeline components from a YAML config file.

        Tham so:
            config_path: Relative path to the YAML configuration file.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If the configuration file is invalid.
        """
        self.config_path = Path(config_path)
        self.config = load_config(self.config_path)
        self.loader = DataLoader(self.config)
        self.analyzer = RangeAnalyzer(self.config)
        self.modeler = ExplanatoryModeler(self.analyzer)
        self.renderer = ChartRenderer(self.analyzer)
        log_path = Path(self.config["dau_ra"]["log"])
        self.logger, self._handler = build_stage_logger(
            log_path, f"bien_do.{id(self)}"
        )

    def close(self) -> None:
        """Close and detach the file log handler cleanly.

        Tham so:
            None.
        Tra ve:
            None.
        Ngoai le:
            None.
        """
        self.logger.removeHandler(self._handler)
        self._handler.close()

    def log_stage(
        self,
        stage: str,
        start_ts: str,
        rows_in: int,
        rows_out: int,
        reason: str,
    ) -> None:
        """Write standardized stage audit metrics to the log file.

        Tham so:
            stage: Stage identifier string.
            start_ts: Timestamp when the stage began.
            rows_in: Number of rows entering the stage.
            rows_out: Number of rows or artifacts produced.
            reason: Short description of stage filtering or action.
        Tra ve:
            None.
        Ngoai le:
            None.
        """
        dropped = max(0, rows_in - rows_out)
        self.logger.info(
            "giai_doan=%s | bat_dau=%s | vao=%d | ra=%d | loai=%d | ly_do=%s",
            stage,
            start_ts,
            rows_in,
            rows_out,
            dropped,
            reason,
        )

    def write_interim(self, raw_df: pd.DataFrame) -> None:
        """Write the combined raw table as gzip CSV.

        Tham so:
            raw_df: Combined raw DataFrame across all three sources.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If the interim file cannot be written.
        """
        out_csv = Path(self.config["dau_ra"]["tiep_nhan"])
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        try:
            raw_df.to_csv(out_csv, index=False, compression="gzip")
        except OSError as exc:
            raise ProjectError(
                f"{out_csv}: failed to write interim CSV ({exc})"
            ) from exc

    def run_ingest(self) -> pd.DataFrame:
        """Execute raw data ingestion and write interim files.

        Tham so:
            None.
        Tra ve:
            Combined raw DataFrame across all three sources.
        Ngoai le:
            ProjectError: If raw data or output writing fails.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        mode = self.config.get("nguon_du_lieu", {}).get("che_do", "local")
        if "drive" in self.config:
            source = self.config["drive"].get("thu_muc")
            snapshot = DriveSnapshot(
                self.config, Path(source) if source else None
            )
            raw_df, hashes = snapshot.read(self.loader)
            self.logger.info(
                "che_do=%s | local=%d | drive=%d | SHA-256 OK",
                mode,
                len(hashes) - snapshot.drive_count,
                snapshot.drive_count,
            )
        else:
            raw_df = self.loader.read_all()
            hashes = input_hashes(self.config)
        self.write_interim(raw_df)
        raw_rows = int(raw_df.attrs.get("so_dong_tho", len(raw_df)))
        interim_path = Path(self.config["dau_ra"]["tiep_nhan"])
        meta = {
            "sha256_nguon": hashes,
            "sha256_quy_tac": rules_hash(self.config),
            "sha256_tiep_nhan": file_hash(interim_path),
            "so_dong_tho": raw_rows,
            "so_dong_nap": int(len(raw_df)),
            "attrs": {
                k: int(v) if isinstance(v, int) else v
                for k, v in raw_df.attrs.items()
            },
        }
        write_json_mapping(Path(self.config["dau_ra"]["thong_tin_nap"]), meta)
        note = "Loc khung ngay cau hinh va ghep 3 nguon doc lap"
        self.log_stage("nap", start_ts, raw_rows, len(raw_df), note)
        return raw_df

    def clean_table(self, raw_df: pd.DataFrame) -> pd.DataFrame:
        """Run `lam_sach` and wrap unexpected errors in `ProjectError`.

        Tham so:
            raw_df: Combined raw DataFrame read from the interim file.
        Tra ve:
            Cleaned DataFrame.
        Ngoai le:
            ProjectError: If cleaning fails.
        """
        analysis = self.config["phan_tich"]
        rules = CatalogRules(analysis)
        cleaner = LamSachDuLieu(CleaningLog(), rules)
        try:
            clean_df = cleaner.process(raw_df)
        except ProjectError:
            raise
        except (
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
            pd.errors.MergeError,
        ) as exc:
            raise ProjectError(f"cleaning failed ({exc})") from exc
        self.logger.info("lam-sach | %r", cleaner.log)
        return clean_df

    def run_clean(self) -> pd.DataFrame:
        """Execute cleaning stage and write clean data and audits.

        Tham so:
            None.
        Tra ve:
            Cleaned DataFrame written to `dau_ra.sach`.
        Ngoai le:
            ProjectError: If interim data is missing or fails.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        raw_df, nap_meta = read_interim_table(self.config)
        clean_df = self.clean_table(raw_df)
        write_clean_outputs(
            self.config, clean_df, nap_meta | {"so_dong_nap": len(raw_df)}
        )
        note = "Chuan hoa, ghep ticker, loc cung san, loai OHLC/volume loi"
        self.log_stage("lam-sach", start_ts, len(raw_df), len(clean_df), note)
        return clean_df

    def load_clean_table(self) -> pd.DataFrame:
        """Load the cleaned CSV table from `dau_ra.sach`.

        Tham so:
            None.
        Tra ve:
            Cleaned DataFrame loaded from CSV.
        Ngoai le:
            ProjectError: If the clean CSV is missing or unreadable.
        """
        clean_path = Path(self.config["dau_ra"]["sach"])
        if not clean_path.exists():
            raise ProjectError(
                f"{clean_path}: missing clean data; run 'lam-sach' first"
            )
        try:
            meta_path = Path(self.config["dau_ra"]["thong_tin_sach"])
            meta = read_json_mapping(meta_path)
            if meta.get("sha256_sach") != file_hash(clean_path) or meta.get(
                "sha256_quy_tac"
            ) != rules_hash(self.config):
                raise ProjectError(
                    "Clean data or rules changed; run 'lam-sach' again."
                )
            return pd.read_csv(clean_path)
        except (OSError, pd.errors.ParserError) as exc:
            raise ProjectError(
                f"{clean_path}: failed to read clean CSV ({exc})"
            ) from exc

    def run_analyze(self) -> dict[str, object]:
        """Execute descriptive, sensitivity, and ML analysis stages.

        Tham so:
            None.
        Tra ve:
            Dictionary of key summary metrics for `tom_tat.json`.
        Ngoai le:
            ProjectError: If clean data is missing or analysis fails.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_df = self.load_clean_table()
        tables = export_analysis_tables(
            clean_df,
            Path(self.config["dau_ra"]["bang"]),
            self.analyzer,
            self.modeler,
        )
        ket_qua = self.analyzer.answer(clean_df)
        if "doi_chieu" in self.config:
            meta_path = Path(self.config["dau_ra"]["thong_tin_sach"])
            meta = read_json_mapping(meta_path)
            industries = meta.get("industries")
            if not isinstance(industries, dict):
                raise ProjectError(
                    f"{meta_path}: missing 'industries' metadata; "
                    "run 'lam-sach' again"
                )
            checks = ReportChecks(self.config["doi_chieu"])
            ket_qua.update(checks.write(clean_df, industries))
        top_market = self.analyzer.largest_gap_market(clean_df)
        ket_qua.update(
            self.modeler.summary_metrics(
                clean_df,
                top_market,
                reg=tables["b10_hoi_quy_kiem_soat.csv"],
                cls_df=tables["b11_phan_loai_hanh_vi.csv"],
            )
        )
        note = "Tong hop hai cap, do nhay, theo quy, LOO va hoi quy/ML"
        n_rows = len(clean_df)
        self.log_stage("phan-tich", start_ts, n_rows, n_rows, note)
        return ket_qua

    def run_charts(self) -> list[Path]:
        """Render all five PNG charts into `dau_ra.hinh`.

        Tham so:
            None.
        Tra ve:
            List of Paths to the generated PNG chart files.
        Ngoai le:
            ProjectError: If clean data is missing or rendering fails.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_df = self.load_clean_table()
        hinh_dir = Path(self.config["dau_ra"]["hinh"])
        paths = self.renderer.render(clean_df, hinh_dir)
        row_count = len(clean_df)
        self.log_stage(
            "bieu-do",
            start_ts,
            row_count,
            row_count,
            f"Xuat {len(paths)} bieu do PNG do phan giai >= 150 dpi",
        )
        return paths

    def write_summary(
        self,
        elapsed_sec: float,
        ket_qua: dict[str, object] | None = None,
    ) -> Path:
        """Write or update `ket_qua/tom_tat.json` matching section 5.4.

        Tham so:
            elapsed_sec: Total runtime in seconds for this invocation.
            ket_qua: Optional newly computed `answer` dictionary.
        Tra ve:
            Path to the written `tom_tat.json` file.
        Ngoai le:
            ProjectError: If reading existing metadata or writing fails.
        """
        summary_path = Path(self.config["dau_ra"]["tom_tat"])
        payload = build_summary_payload(
            self.config, elapsed_sec, ket_qua=ket_qua
        )
        write_json_mapping(summary_path, payload)
        return summary_path

    def run(self, stage: str) -> None:
        """Execute one stage or full pipeline and write summary JSON.

        Tham so:
            stage: One of `nap`, `lam-sach`, `phan-tich`, `bieu-do`,
                or `tat-ca`.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If stage name is unknown or any step fails.
        """
        if stage not in STAGES:
            raise ProjectError(f"Unknown stage: {stage!r}")
        t0 = time.perf_counter()
        ket_qua: dict[str, object] | None = None
        steps = (
            ("nap", "lam-sach", "phan-tich", "bieu-do")
            if stage == "tat-ca"
            else (stage,)
        )
        for step in steps:
            if step == "nap":
                self.run_ingest()
            elif step == "lam-sach":
                self.run_clean()
            elif step == "phan-tich":
                ket_qua = self.run_analyze()
            elif step == "bieu-do":
                self.run_charts()
            print(f"[xong] {step}")
        self.write_summary(time.perf_counter() - t0, ket_qua=ket_qua)


def build_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser for `chay.py`.

    Tham so:
        None.
    Tra ve:
        Configured `argparse.ArgumentParser` instance.
    Ngoai le:
        None.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Chay quy trinh phan tich bien do gia co phieu tai chinh."
        )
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
    """Parse CLI arguments, run requested stage, and handle errors.

    Tham so:
        argv: Optional argument list; defaults to `sys.argv[1:]`.
    Tra ve:
        Process exit code (`0` on success, `1` on failure).
    Ngoai le:
        None.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    runner: PipelineRunner | None = None
    try:
        runner = PipelineRunner(args.cau_hinh)
        runner.run(args.giai_doan)
        return 0
    except ProjectError as exc:
        if runner is not None:
            runner.logger.error("ProjectError: %s", exc)
        print(f"[loi] {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        if runner is not None:
            runner.logger.error("UnexpectedError: %s", exc)
        print(f"[loi] Khong the hoan thanh: {exc}", file=sys.stderr)
        return 1
    finally:
        if runner is not None:
            runner.close()


if __name__ == "__main__":
    raise SystemExit(main())
