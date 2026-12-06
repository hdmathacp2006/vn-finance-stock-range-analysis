"""CLI entrypoint and pipeline orchestrator for stock range analysis."""
import argparse
from datetime import datetime
import importlib
import json
import logging
from pathlib import Path
import platform
import sys
import time

import pandas as pd

from src.bien_do_co_phieu.bieu_do import ChartRenderer
from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.lop_co_so import ProjectError
from src.bien_do_co_phieu.nap import DataLoader
from src.bien_do_co_phieu.phan_tich import (
    ExplanatoryModeler,
    RangeAnalyzer,
    StatisticalInferenceAnalyzer,
)

lam_sach_mod = importlib.import_module("src.bien_do_co_phieu.lam_sach")

STAGES = ("nap", "lam-sach", "phan-tich", "bieu-do", "tat-ca")


class PipelineRunner:
    """Coordinate ingestion, cleaning, analysis, charts, and logging."""

    def __init__(self, config_path: str | Path = "cau_hinh.yaml") -> None:
        """Initialize pipeline components from a YAML configuration file.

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
        log_path.parent.mkdir(parents=True, exist_ok=True)
        logger = logging.getLogger(f"bien_do.{id(self)}")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        handler = logging.FileHandler(log_path, mode="a", encoding="utf-8")
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        return logger, handler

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
        if not path.exists():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ProjectError(
                f"{path}: failed to read JSON ({exc})"
            ) from exc
        if not isinstance(data, dict):
            raise ProjectError(f"{path}: JSON root must be an object")
        return data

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
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError as exc:
            raise ProjectError(
                f"{path}: failed to write JSON ({exc})"
            ) from exc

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
        if hasattr(lam_sach_mod, "thong_ke_lam_sach"):
            stats = lam_sach_mod.thong_ke_lam_sach(raw_df, clean_df)
            return {k: int(v) for k, v in stats.items()}
        attrs = raw_df.attrs
        price_raw = raw_df[raw_df["nguon"] == "gia"]
        missing_cells = int(attrs.get("thieu_ngoai_ky", 0))
        type_err = int(attrs.get("sai_kieu_ngoai_ky", 0))
        fmt = self.config["phan_tich"]["dinh_dang_ngay"]
        if not price_raw.empty:
            dates = pd.to_datetime(
                price_raw["date"], format=fmt, errors="coerce"
            )
            blank_date = price_raw["date"].str.strip().eq("")
            missing_cells += int(blank_date.sum())
            type_err += int((dates.isna() & ~blank_date).sum())
            for col in ("open", "high", "low", "close", "volume"):
                blank = price_raw[col].str.strip().eq("")
                missing_cells += int(blank.sum())
                bad = pd.to_numeric(price_raw[col], errors="coerce").isna()
                type_err += int((bad & ~blank).sum())
        dups = int(attrs.get("gia_tho_trung", 0)) + int(
            raw_df.duplicated().sum()
        )
        norm_changes = int(
            (
                raw_df["ticker"].astype(str)
                != raw_df["ticker"].astype(str).str.strip().str.upper()
            ).sum()
        )
        return {
            "gia_tri_thieu": missing_cells,
            "ban_ghi_trung": dups,
            "kieu_sai": type_err,
            "danh_muc_chuan_hoa": norm_changes,
        }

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
        if "ma_khong_khop" in clean_df.attrs:
            b5 = pd.DataFrame(clean_df.attrs["ma_khong_khop"])
        else:
            price_tickers = set(
                raw_df.loc[raw_df["nguon"] == "gia", "ticker"]
                .astype(str)
                .str.strip()
                .str.upper()
            )
            mend_tickers = set(
                raw_df.loc[raw_df["nguon"] == "mendeley", "ticker"]
                .astype(str)
                .str.strip()
                .str.upper()
            )
            api_tickers = set(
                raw_df.loc[raw_df["nguon"] == "api", "ticker"]
                .astype(str)
                .str.strip()
                .str.upper()
            )
            clean_tickers = set(clean_df["ticker"].astype(str))
            all_tickers = sorted(
                (price_tickers | mend_tickers | api_tickers) - {""}
            )
            unmatched_rows = []
            for ticker in all_tickers:
                in_p = ticker in price_tickers
                in_m = ticker in mend_tickers
                in_a = ticker in api_tickers
                if not (in_p and in_m and in_a) or ticker not in clean_tickers:
                    unmatched_rows.append(
                        {
                            "ticker": ticker,
                            "co_gia": in_p,
                            "co_mendeley": in_m,
                            "co_api": in_a,
                            "giu_trong_mau_sach": ticker in clean_tickers,
                        }
                    )
            b5 = pd.DataFrame(
                unmatched_rows,
                columns=[
                    "ticker",
                    "co_gia",
                    "co_mendeley",
                    "co_api",
                    "giu_trong_mau_sach",
                ],
            )
        if "phien_bi_loai" in clean_df.attrs:
            b6 = pd.DataFrame(clean_df.attrs["phien_bi_loai"])
        else:
            steps = clean_df.attrs.get("cleaning_steps", {})
            b6_rows = [
                {"buoc": k, "so_dong": int(v)} for k, v in steps.items()
            ]
            b6 = pd.DataFrame(b6_rows, columns=["buoc", "so_dong"])
        return b5, b6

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
        out_csv = Path(self.config["dau_ra"]["tiep_nhan"])
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        try:
            raw_df.to_csv(out_csv, index=False, compression="gzip")
        except OSError as exc:
            raise ProjectError(
                f"{out_csv}: failed to write interim CSV ({exc})"
            ) from exc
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
        self.log_stage(
            "nap",
            start_ts,
            raw_rows,
            len(raw_df),
            "Loc khung ngay cau hinh va ghep 3 nguon doc lap",
        )
        return raw_df

    def run_clean(self) -> pd.DataFrame:
        """Execute cleaning stage and write processed dataset and audits.

        Tham so:
            None.
        Tra ve:
            Cleaned DataFrame written to `dau_ra.sach`.
        Ngoai le:
            ProjectError: If interim files are missing or cleaning fails.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        in_csv = Path(self.config["dau_ra"]["tiep_nhan"])
        if not in_csv.exists():
            raise ProjectError(
                f"{in_csv}: missing interim table; run 'nap' first"
            )
        try:
            raw_df = pd.read_csv(
                in_csv, dtype="string", keep_default_na=False
            )
        except (OSError, pd.errors.ParserError) as exc:
            raise ProjectError(
                f"{in_csv}: failed to read interim CSV ({exc})"
            ) from exc
        nap_meta = self.read_json(
            Path(self.config["dau_ra"]["thong_tin_nap"])
        )
        raw_df.attrs.update(nap_meta.get("attrs", {}))
        try:
            clean_df = lam_sach_mod.lam_sach(raw_df)
        except ProjectError:
            raise
        except (
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
            pd.errors.MergeError,
        ) as exc:
            raise ProjectError(
                f"{in_csv}: cleaning failed ({exc})"
            ) from exc
        out_clean = Path(self.config["dau_ra"]["sach"])
        out_clean.parent.mkdir(parents=True, exist_ok=True)
        try:
            clean_df.to_csv(out_clean, index=False)
        except OSError as exc:
            raise ProjectError(
                f"{out_clean}: failed to write clean CSV ({exc})"
            ) from exc
        bang_dir = Path(self.config["dau_ra"]["bang"])
        bang_dir.mkdir(parents=True, exist_ok=True)
        b5, b6 = self.build_audit_tables(raw_df, clean_df)
        b5.to_csv(bang_dir / "b5_khoa_khong_khop.csv", index=False)
        b6.to_csv(bang_dir / "b6_phien_bi_loai.csv", index=False)
        stats = self.compute_clean_stats(raw_df, clean_df)
        raw_total = int(nap_meta.get("so_dong_tho", len(raw_df)))
        info = {
            "so_dong_tho": raw_total,
            "so_dong_nap": int(len(raw_df)),
            "so_dong_sach": int(len(clean_df)),
            "so_ma_co_phieu": int(clean_df["ticker"].nunique()),
            "thong_ke_lam_sach": stats,
            "cleaning_steps": clean_df.attrs.get("cleaning_steps", {}),
        }
        self.write_json(
            Path(self.config["dau_ra"]["thong_tin_sach"]), info
        )
        self.log_stage(
            "lam-sach",
            start_ts,
            len(raw_df),
            len(clean_df),
            "Chuan hoa, ghep ticker, loc cung san, loai OHLC/volume loi",
        )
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

    def run_analyze(self) -> dict[str, object]:
        """Execute descriptive analysis and export summary CSV tables.

        Tham so:
            None.
        Tra ve:
            Dictionary of key summary metrics from `answer_question`.
        Ngoai le:
            ProjectError: If clean data is missing or analysis fails.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_df = self.load_clean_table()
        bang_dir = Path(self.config["dau_ra"]["bang"])
        bang_dir.mkdir(parents=True, exist_ok=True)
        tables = {
            "b1_tong_hop_theo_san_nhom.csv": self.analyzer.summarize(
                clean_df, ["market", "group"]
            ),
            "b2_chenh_lech_theo_san.csv": self.analyzer.market_gaps(clean_df),
            "b3_tong_hop_nhom_con.csv": self.analyzer.summarize(
                clean_df, ["market", "subgroup"]
            ),
            "b4_do_nhay_trong_so_nguong.csv": (
                self.analyzer.sensitivity_comparison(clean_df)
            ),
            "b7_trung_vi_theo_ma.csv": self.analyzer.ticker_medians(
                clean_df, extra_cols=["market", "group", "subgroup"]
            ),
            "b8_theo_quy.csv": self.analyzer.quarterly_summary(clean_df),
            "b9_bo_tung_ma.csv": self.analyzer.leave_one_out(clean_df),
            "b10_kiem_dinh_bootstrap.csv": (
                self.inference.market_inference(clean_df)
            ),
            "b11_hoi_quy_kiem_soat.csv": (
                self.modeler.controlled_gap_regression(clean_df)
            ),
            "b12_phan_loai_hanh_vi.csv": (
                self.modeler.classify_group_behavior(clean_df)
            ),
        }
        for fname, frame in tables.items():
            frame.to_csv(bang_dir / fname, index=False)
        ket_qua = self.analyzer.answer_question(clean_df)
        self.log_stage(
            "phan-tich",
            start_ts,
            len(clean_df),
            len(clean_df),
            "Tong hop hai cap, kiem dinh, hoi quy/phan loai ML va bo tung ma",
        )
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
        paths = self.renderer.render_all(clean_df, hinh_dir)
        self.log_stage(
            "bieu-do",
            start_ts,
            len(clean_df),
            len(paths),
            "Xuat 5 bieu do PNG do phan giai >= 150 dpi",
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
            ket_qua: Optional newly computed `answer_question` dictionary.
        Tra ve:
            Path to the written `tom_tat.json` file.
        Ngoai le:
            ProjectError: If reading existing metadata or writing fails.
        """
        summary_path = Path(self.config["dau_ra"]["tom_tat"])
        existing = self.read_json(summary_path)
        nap_meta = self.read_json(
            Path(self.config["dau_ra"]["thong_tin_nap"])
        )
        clean_meta = self.read_json(
            Path(self.config["dau_ra"]["thong_tin_sach"])
        )
        hinh_dir = Path(self.config["dau_ra"]["hinh"])
        bang_dir = Path(self.config["dau_ra"]["bang"])
        hinh_list = (
            sorted(p.as_posix() for p in hinh_dir.glob("*.png"))
            if hinh_dir.exists()
            else existing.get("hinh", [])
        )
        bang_list = (
            sorted(p.as_posix() for p in bang_dir.glob("*.csv"))
            if bang_dir.exists()
            else existing.get("bang", [])
        )
        sources = [
            {
                "ten": "Gia OHLC hang ngay (Kaggle)",
                "loai": "zip_csv",
                "duong_dan": str(self.config["gia"]["duong_dan"]),
            },
            {
                "ten": "Danh muc co phieu lich su (Mendeley)",
                "loai": "csv",
                "duong_dan": str(self.config["mendeley"]["duong_dan"]),
            },
            {
                "ten": "Danh muc phan nganh REST API (Hugging Face)",
                "loai": "json_paginated",
                "duong_dan": str(self.config["api"]["duong_dan"]),
            },
        ]
        default_stats = {
            "gia_tri_thieu": 0,
            "ban_ghi_trung": 0,
            "kieu_sai": 0,
            "danh_muc_chuan_hoa": 0,
        }
        payload = {
            "nhom": str(self.config.get("nhom", "")),
            "thanh_vien": list(self.config.get("thanh_vien", [])),
            "cau_hoi": str(self.config.get("cau_hoi", "")),
            "nguon_du_lieu": sources,
            "so_dong_tho": int(
                clean_meta.get(
                    "so_dong_tho",
                    nap_meta.get(
                        "so_dong_tho", existing.get("so_dong_tho", 0)
                    ),
                )
            ),
            "so_dong_sach": int(
                clean_meta.get(
                    "so_dong_sach", existing.get("so_dong_sach", 0)
                )
            ),
            "thong_ke_lam_sach": clean_meta.get(
                "thong_ke_lam_sach",
                existing.get("thong_ke_lam_sach", default_stats),
            ),
            "ket_qua": (
                ket_qua
                if ket_qua is not None
                else existing.get("ket_qua", {})
            ),
            "hinh": hinh_list,
            "bang": bang_list,
            "seed": int(self.config["seed"]),
            "phien_ban_python": platform.python_version(),
            "thoi_gian_chay_giay": round(float(elapsed_sec), 3),
        }
        self.write_json(summary_path, payload)
        return summary_path

    def run(self, stage: str) -> None:
        """Execute one stage or the full pipeline and write summary JSON.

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
