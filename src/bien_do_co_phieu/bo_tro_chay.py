"""Helper routines for CLI pipeline logging, audits, and exports."""
import logging
from pathlib import Path
import platform

import pandas as pd

from .dau_van_tay import file_hash, rules_hash
from .lop_co_so import ProjectError, read_json_mapping, write_json_mapping
from .phan_tich import RangeAnalyzer
from .phan_tich_hoc_may import ExplanatoryModeler

DEFAULT_CLEAN_STATS = {
    "gia_tri_thieu": 0,
    "ban_ghi_trung": 0,
    "kieu_sai": 0,
    "danh_muc_chuan_hoa": 0,
}
SOURCE_LABELS = (
    ("gia", "Gia OHLC hang ngay (Kaggle)", "zip_csv"),
    ("mendeley", "Danh muc co phieu lich su (Mendeley)", "csv"),
    ("api", "Danh muc phan nganh REST API (Hugging Face)", "json_paginated"),
)


def build_stage_logger(
    log_path: Path, logger_name: str
) -> tuple[logging.Logger, logging.FileHandler]:
    """Configure a UTF-8 file logger for pipeline stage audits.

    Tham so:
        log_path: Destination log file path.
        logger_name: Unique logger name string.
    Tra ve:
        Tuple of configured Logger and FileHandler.
    Ngoai le:
        OSError: If log directory or file cannot be created.
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(logger_name)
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


def read_interim_table(config: dict) -> tuple[pd.DataFrame, dict]:
    """Read interim gzip CSV table and ingestion metadata JSON.

    Tham so:
        config: Validated project configuration dictionary.
    Tra ve:
        Tuple `(raw_df_with_attrs, nap_metadata_dict)`.
    Ngoai le:
        ProjectError: If the interim file is missing or unreadable.
    """
    in_csv = Path(config["dau_ra"]["tiep_nhan"])
    if not in_csv.exists():
        raise ProjectError(f"{in_csv}: missing interim table; run 'nap' first")
    try:
        raw_df = pd.read_csv(in_csv, dtype="string", keep_default_na=False)
    except (OSError, pd.errors.ParserError) as exc:
        raise ProjectError(
            f"{in_csv}: failed to read interim CSV ({exc})"
        ) from exc
    nap_meta = read_json_mapping(Path(config["dau_ra"]["thong_tin_nap"]))
    if (nap_meta.get("sha256_quy_tac") != rules_hash(config)
            or nap_meta.get("sha256_tiep_nhan") != file_hash(in_csv)):
        raise ProjectError("Interim data or rules changed; run 'nap' again.")
    raw_df.attrs.update(nap_meta.get("attrs", {}))
    return raw_df, nap_meta


def build_audit_tables(
    clean_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build unmatched-ticker and rejected-session audit tables.

    Tham so:
        clean_df: Cleaned DataFrame returned by `lam_sach`.
    Tra ve:
        Tuple `(b5_unmatched, b6_rejected)` of DataFrames.
    Ngoai le:
        None.
    """
    b5 = pd.DataFrame(
        clean_df.attrs.get("ma_khong_khop", []),
        columns=["ticker", "thieu_mendeley", "thieu_api"],
    )
    b6 = pd.DataFrame(
        clean_df.attrs.get("phien_bi_loai", []),
        columns=["ticker", "date", "ly_do"],
    )
    return b5, b6


def write_clean_outputs(
    config: dict,
    clean_df: pd.DataFrame,
    nap_meta: dict,
) -> None:
    """Persist cleaned dataset, b5/b6 audits, and cleaning metadata.

    Tham so:
        config: Validated project configuration dictionary.
        clean_df: Cleaned DataFrame with validated cleaning counters.
        nap_meta: Ingestion metadata including the input row count.
    Tra ve:
        None.
    Ngoai le:
        ProjectError: If writing CSV or JSON outputs fails.
    """
    out_clean = Path(config["dau_ra"]["sach"])
    out_clean.parent.mkdir(parents=True, exist_ok=True)
    table = pd.DataFrame(clean_df)
    try:
        table.to_csv(out_clean, index=False)
        bang_dir = Path(config["dau_ra"]["bang"])
        bang_dir.mkdir(parents=True, exist_ok=True)
        b5, b6 = build_audit_tables(clean_df)
        b5.to_csv(bang_dir / "b5_khoa_khong_khop.csv", index=False)
        b6.to_csv(bang_dir / "b6_phien_bi_loai.csv", index=False)
    except OSError as exc:
        raise ProjectError(
            f"{out_clean}: failed to write clean outputs ({exc})"
        ) from exc
    stats = clean_df.attrs["cleaning_stats"]
    ingested_rows = nap_meta["so_dong_nap"]
    info = {
        "sha256_quy_tac": nap_meta["sha256_quy_tac"],
        "sha256_tiep_nhan": nap_meta["sha256_tiep_nhan"],
        "sha256_sach": file_hash(out_clean),
        "industries": clean_df.attrs["industries"],
        "sha256_b5": file_hash(bang_dir / "b5_khoa_khong_khop.csv"),
        "sha256_b6": file_hash(bang_dir / "b6_phien_bi_loai.csv"),
        "so_dong_tho": int(nap_meta.get("so_dong_tho", ingested_rows)),
        "so_dong_nap": ingested_rows,
        "so_dong_sach": int(len(clean_df)),
        "so_ma_co_phieu": int(table["ticker"].nunique()),
        "thong_ke_lam_sach": {k: int(v) for k, v in stats.items()},
        "cleaning_steps": clean_df.attrs.get("cleaning_steps", {}),
    }
    write_json_mapping(Path(config["dau_ra"]["thong_tin_sach"]), info)


def export_analysis_tables(
    clean_df: pd.DataFrame,
    bang_dir: Path,
    analyzer: RangeAnalyzer,
    modeler: ExplanatoryModeler,
) -> dict[str, pd.DataFrame]:
    """Export descriptive, sensitivity, and ML tables to CSV.

    Tham so:
        clean_df: Cleaned session-level stock DataFrame.
        bang_dir: Output directory for CSV tables.
        analyzer: RangeAnalyzer instance.
        modeler: ExplanatoryModeler instance.
    Tra ve:
        Mapping of output CSV filenames to exported DataFrames.
    Ngoai le:
        ProjectError: If analysis or CSV export fails.
    """
    bang_dir.mkdir(parents=True, exist_ok=True)
    has_sub = "subgroup" in clean_df.columns
    ticker_cols = ["market", "group", "subgroup"] if has_sub else [
        "market",
        "group",
    ]
    tables: dict[str, pd.DataFrame] = {
        "b1_tong_hop_theo_san_nhom.csv": analyzer.summarize(
            clean_df, ["market", "group"]
        ),
        "b2_chenh_lech_theo_san.csv": analyzer.differences(
            analyzer.group_levels(clean_df)
        ),
        "b4_do_nhay_trong_so_nguong.csv": analyzer.sensitivity(clean_df),
        "b7_trung_vi_theo_ma.csv": analyzer.per_ticker(clean_df, ticker_cols),
        "b8_theo_quy.csv": analyzer.quarterly_summary(clean_df),
        "b9_bo_tung_ma.csv": analyzer.leave_one_out(clean_df),
        "b10_hoi_quy_kiem_soat.csv": modeler.controlled_gap_regression(
            clean_df
        ),
        "b11_phan_loai_hanh_vi.csv": modeler.classify_group_behavior(clean_df),
    }
    if has_sub:
        tables["b3_tong_hop_nhom_con.csv"] = analyzer.summarize(
            clean_df, ["market", "subgroup"]
        )
    try:
        for fname, frame in tables.items():
            frame.to_csv(bang_dir / fname, index=False)
    except OSError as exc:
        raise ProjectError(
            f"{bang_dir}: failed to export tables ({exc})"
        ) from exc
    return tables


def build_summary_payload(
    config: dict,
    elapsed_sec: float,
    ket_qua: dict[str, object] | None = None,
) -> dict[str, object]:
    """Assemble the UTF-8 `tom_tat.json` payload matching section 5.4.

    Tham so:
        config: Validated configuration dictionary.
        elapsed_sec: Total runtime in seconds for this invocation.
        ket_qua: Optional newly computed answer dictionary.
    Tra ve:
        Complete JSON-serializable summary payload dictionary.
    Ngoai le:
        ProjectError: If reading existing metadata JSON files fails.
    """
    existing = read_json_mapping(Path(config["dau_ra"]["tom_tat"]))
    nap_meta = read_json_mapping(Path(config["dau_ra"]["thong_tin_nap"]))
    clean_meta = read_json_mapping(Path(config["dau_ra"]["thong_tin_sach"]))
    raw_rows = nap_meta.get("so_dong_tho", existing.get("so_dong_tho", 0))
    clean_stats = existing.get("thong_ke_lam_sach", DEFAULT_CLEAN_STATS)
    hinh_dir = Path(config["dau_ra"]["hinh"])
    bang_dir = Path(config["dau_ra"]["bang"])
    return {
        "nhom": str(config.get("nhom", "")),
        "thanh_vien": list(config.get("thanh_vien", [])),
        "cau_hoi": str(config.get("cau_hoi", "")),
        "nguon_du_lieu": [
            {
                "ten": label,
                "loai": kind,
                "duong_dan": str(config[key]["duong_dan"]),
            }
            for key, label, kind in SOURCE_LABELS
        ],
        "so_dong_tho": int(clean_meta.get("so_dong_tho", raw_rows)),
        "so_dong_sach": int(
            clean_meta.get("so_dong_sach", existing.get("so_dong_sach", 0))
        ),
        "thong_ke_lam_sach": clean_meta.get("thong_ke_lam_sach", clean_stats),
        "ket_qua": (
            ket_qua if ket_qua is not None else existing.get("ket_qua", {})
        ),
        "hinh": (
            sorted(p.as_posix() for p in hinh_dir.glob("*.png"))
            if hinh_dir.exists()
            else existing.get("hinh", [])
        ),
        "bang": (
            sorted(p.as_posix() for p in bang_dir.glob("*.csv"))
            if bang_dir.exists()
            else existing.get("bang", [])
        ),
        "seed": int(config["seed"]),
        "phien_ban_python": platform.python_version(),
        "thoi_gian_chay_giay": round(float(elapsed_sec), 3),
    }
