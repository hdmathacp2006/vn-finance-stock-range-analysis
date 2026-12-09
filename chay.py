"""CLI entrypoint and pipeline orchestrator for stock range analysis."""
import argparse
from datetime import datetime
import importlib
import logging
from pathlib import Path
import sys
import time

import pandas as pd

from src.bien_do_co_phieu.bieu_do import ChartRenderer
from src.bien_do_co_phieu.bo_tro_chay import (
    build_audit_tables,
    build_stage_logger,
    compute_clean_stats,
    export_analysis_tables,
    read_interim_table,
    write_clean_outputs,
)
from src.bien_do_co_phieu.bo_tro_tom_tat import build_summary_payload
from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.lop_co_so import (
    ProjectError,
    read_json_mapping,
    write_json_mapping,
)
from src.bien_do_co_phieu.nap import DataLoader
from src.bien_do_co_phieu.phan_tich import (
    ExplanatoryModeler,
    RangeAnalyzer,
    SqlRangeAnalyzer,
    StatisticalInferenceAnalyzer,
    UnsupervisedRangeAnalyzer,
)

STAGES = ("nap", "lam-sach", "phan-tich", "bieu-do", "tat-ca")


class PipelineRunner:
    """Coordinate ingestion, cleaning, analysis, charts, and logging."""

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
        self.inference = StatisticalInferenceAnalyzer(self.analyzer)
        self.modeler = ExplanatoryModeler(self.analyzer)
        self.unsupervised = UnsupervisedRangeAnalyzer(self.analyzer)
        self.sql_analyzer = SqlRangeAnalyzer(self.analyzer)
        self.renderer = ChartRenderer(self.analyzer, config=self.config)
        self.logger, self._handler = self.build_logger()

    def build_logger(self) -> tuple[logging.Logger, logging.FileHandler]:
        """Configure a UTF-8 file logger for pipeline stage audits.

        Tham so:
            None.
        Tra ve:
            Tuple of configured Logger and FileHandler.
        Ngoai le:
            OSError: If log directory or file cannot be created.
        """
        log_path = Path(self.config["dau_ra"]["log"])
        return build_stage_logger(log_path, f"bien_do.{id(self)}")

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

    def read_json(self, path: Path) -> dict:
        """Read a JSON mapping if present, otherwise return empty dict.

        Tham so:
            path: Relative path to the JSON file.
        Tra ve:
            Parsed dictionary, or empty dictionary if absent.
        Ngoai le:
            ProjectError: If the JSON file is unreadable or not a dict.
        """
        return read_json_mapping(path)

    def write_json(self, path: Path, payload: dict) -> None:
        """Write a dictionary to UTF-8 JSON with indentation.

        Tham so:
            path: Destination JSON file path.
            payload: Dictionary object to serialize.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If writing the JSON file fails.
        """
        write_json_mapping(path, payload)

    def compute_clean_stats(
        self, raw_df: pd.DataFrame, clean_df: pd.DataFrame
    ) -> dict[str, int]:
        """Compute or delegate the four cleaning defect counters.

        Tham so:
            raw_df: Raw combined DataFrame prior to cleaning.
            clean_df: Cleaned DataFrame returned by `lam_sach`.
        Tra ve:
            Dictionary with the four integer defect counters.
        Ngoai le:
            None.
        """
        return compute_clean_stats(
            raw_df, clean_df, self.config, lam_sach_mod
        )

    def build_audit_tables(
        self, raw_df: pd.DataFrame, clean_df: pd.DataFrame
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Build unmatched-catalog and cleaning-step audit DataFrames.

        Tham so:
            raw_df: Raw combined DataFrame prior to cleaning.
            clean_df: Cleaned DataFrame returned by `lam_sach`.
        Tra ve:
            Tuple `(b5_unmatched, b6_rejected_or_steps)` of DataFrames.
        Ngoai le:
            None.
        """
        return build_audit_tables(raw_df, clean_df)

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
        raw_df = self.loader.read_all()
        self.write_interim(raw_df)
        raw_rows = int(raw_df.attrs.get("so_dong_tho", len(raw_df)))
        meta = {
            "so_dong_tho": raw_rows,
            "so_dong_nap": int(len(raw_df)),
            "attrs": {
                k: int(v) if isinstance(v, int) else v
                for k, v in raw_df.attrs.items()
            },
        }
        self.write_json(Path(self.config["dau_ra"]["thong_tin_nap"]), meta)
        note = "Loc khung ngay cau hinh va ghep 3 nguon doc lap"
        self.log_stage("nap", start_ts, raw_rows, len(raw_df), note)
        return raw_df

    @staticmethod
    def clean_table(
        raw_df: pd.DataFrame, lam_sach_mod: object
    ) -> pd.DataFrame:
        """Run `lam_sach` and wrap unexpected errors in `ProjectError`.

        Tham so:
            raw_df: Combined raw DataFrame read from the interim file.
            lam_sach_mod: Imported `lam_sach` module.
        Tra ve:
            Cleaned DataFrame.
        Ngoai le:
            ProjectError: If cleaning fails.
        """
        try:
            return lam_sach_mod.lam_sach(raw_df)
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
        lam_sach_mod = importlib.import_module("src.bien_do_co_phieu.lam_sach")
        clean_df = self.clean_table(raw_df, lam_sach_mod)
        write_clean_outputs(
            self.config, raw_df, clean_df, nap_meta, lam_sach_mod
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
            return pd.read_csv(clean_path)
        except (OSError, pd.errors.ParserError) as exc:
            raise ProjectError(
                f"{clean_path}: failed to read clean CSV ({exc})"
            ) from exc

    def export_tables(self, clean_df: pd.DataFrame) -> None:
        """Export all analysis CSV tables for the clean data.

        Tham so:
            clean_df: Cleaned session-level stock DataFrame.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If any analysis or export fails.
        """
        export_analysis_tables(
            clean_df,
            Path(self.config["dau_ra"]["bang"]),
            self.analyzer,
            self.inference,
            self.modeler,
            self.unsupervised,
            self.sql_analyzer,
        )

    def run_analyze(self) -> dict[str, object]:
        """Execute descriptive, inference, ML, PCA/cluster, and SQL.

        Tham so:
            None.
        Tra ve:
            Dictionary of key summary metrics from `answer_question`.
        Ngoai le:
            ProjectError: If clean data is missing or analysis fails.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_df = self.load_clean_table()
        self.export_tables(clean_df)
        ket_qua = self.analyzer.answer_question(clean_df)
        note = "Tong hop, kiem dinh, ML, PCA/K-Means va truy van SQL"
        n_rows = len(clean_df)
        self.log_stage("phan-tich", start_ts, n_rows, n_rows, note)
        return ket_qua

    def run_charts(self) -> list[Path]:
        """Render all seven PNG charts into `dau_ra.hinh`.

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
        paths = self.renderer.render_all(clean_df, hinh_dir)
        self.log_stage(
            "bieu-do",
            start_ts,
            len(clean_df),
            len(paths),
            "Xuat 7 bieu do PNG do phan giai >= 150 dpi",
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
            ket_qua: Optional newly computed answer_question dict.
        Tra ve:
            Path to the written `tom_tat.json` file.
        Ngoai le:
            ProjectError: If reading existing metadata or writing fails.
        """
        summary_path = Path(self.config["dau_ra"]["tom_tat"])
        payload = build_summary_payload(
            self.config, elapsed_sec, ket_qua=ket_qua
        )
        self.write_json(summary_path, payload)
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
