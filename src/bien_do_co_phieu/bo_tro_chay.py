"""Helper routines for CLI pipeline logging, audits, and exports."""
import logging
from pathlib import Path
from types import ModuleType

import pandas as pd

from .lop_co_so import (
    ProjectError,
    read_json_mapping,
    write_json_mapping,
)
from .phan_tich import (
    ExplanatoryModeler,
    RangeAnalyzer,
    SqlRangeAnalyzer,
    StatisticalInferenceAnalyzer,
    UnsupervisedRangeAnalyzer,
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


def count_price_defects(
    price_raw: pd.DataFrame, date_fmt: str
) -> tuple[int, int]:
    """Count missing cells and invalid-type cells in raw price rows.

    Tham so:
        price_raw: Raw rows originating from the price ZIP source.
        date_fmt: Configured date format string.
    Tra ve:
        Tuple `(missing_cells, type_errors)`.
    Ngoai le:
        None.
    """
    if price_raw.empty:
        return 0, 0
    dates = pd.to_datetime(price_raw["date"], format=date_fmt, errors="coerce")
    blank_date = price_raw["date"].str.strip().eq("")
    missing_cells = int(blank_date.sum())
    type_err = int((dates.isna() & ~blank_date).sum())
    for col in ("open", "high", "low", "close", "volume"):
        blank = price_raw[col].str.strip().eq("")
        missing_cells += int(blank.sum())
        bad = pd.to_numeric(price_raw[col], errors="coerce").isna()
        type_err += int((bad & ~blank).sum())
    return missing_cells, type_err


def fallback_clean_stats(raw_df: pd.DataFrame, config: dict) -> dict[str, int]:
    """Count the four defect counters when `lam_sach` has no counter.

    Tham so:
        raw_df: Raw combined DataFrame prior to cleaning.
        config: Validated project configuration dictionary.
    Tra ve:
        Dictionary with the four integer defect counters.
    Ngoai le:
        None.
    """
    attrs = raw_df.attrs
    m_cells, t_err = count_price_defects(
        raw_df[raw_df["nguon"] == "gia"],
        config["phan_tich"]["dinh_dang_ngay"],
    )
    dups = int(attrs.get("gia_tho_trung", 0)) + int(raw_df.duplicated().sum())
    tickers = raw_df["ticker"].astype(str)
    norm = int((tickers != tickers.str.strip().str.upper()).sum())
    return {
        "gia_tri_thieu": int(attrs.get("thieu_ngoai_ky", 0)) + m_cells,
        "ban_ghi_trung": dups,
        "kieu_sai": int(attrs.get("sai_kieu_ngoai_ky", 0)) + t_err,
        "danh_muc_chuan_hoa": norm,
    }


def compute_clean_stats(
    raw_df: pd.DataFrame,
    clean_df: pd.DataFrame,
    config: dict,
    lam_sach_mod: ModuleType,
) -> dict[str, int]:
    """Compute or delegate the four cleaning defect counters.

    Tham so:
        raw_df: Raw combined DataFrame prior to cleaning.
        clean_df: Cleaned DataFrame returned by `lam_sach`.
        config: Validated project configuration dictionary.
        lam_sach_mod: Imported `lam_sach` module.
    Tra ve:
        Dictionary with the four integer defect counters.
    Ngoai le:
        None.
    """
    if hasattr(lam_sach_mod, "thong_ke_lam_sach"):
        stats = lam_sach_mod.thong_ke_lam_sach(raw_df, clean_df)
        return {k: int(v) for k, v in stats.items()}
    return fallback_clean_stats(raw_df, config)


def ticker_sets(raw_df: pd.DataFrame) -> dict[str, set[str]]:
    """Collect normalized tickers present in each raw source.

    Tham so:
        raw_df: Raw combined DataFrame prior to cleaning.
    Tra ve:
        Mapping of source name to its set of upper-case tickers.
    Ngoai le:
        None.
    """
    return {
        src: set(
            raw_df.loc[raw_df["nguon"] == src, "ticker"]
            .astype(str)
            .str.strip()
            .str.upper()
        )
        for src in ("gia", "mendeley", "api")
    }


def build_unmatched_table(
    raw_df: pd.DataFrame, clean_df: pd.DataFrame
) -> pd.DataFrame:
    """Summarize tickers unmatched or excluded during cleaning.

    Tham so:
        raw_df: Raw combined DataFrame prior to cleaning.
        clean_df: Cleaned DataFrame returned by `lam_sach`.
    Tra ve:
        DataFrame listing unmatched or excluded tickers and flags.
    Ngoai le:
        None.
    """
    sets = ticker_sets(raw_df)
    clean_tickers = set(clean_df["ticker"].astype(str))
    all_tickers = sorted((sets["gia"] | sets["mendeley"] | sets["api"]) - {""})
    all_ok = sets["gia"] & sets["mendeley"] & sets["api"]
    rows = [
        {
            "ticker": t,
            "co_gia": t in sets["gia"],
            "co_mendeley": t in sets["mendeley"],
            "co_api": t in sets["api"],
            "giu_trong_mau_sach": t in clean_tickers,
        }
        for t in all_tickers
        if t not in all_ok or t not in clean_tickers
    ]
    cols = ["ticker", "co_gia", "co_mendeley", "co_api", "giu_trong_mau_sach"]
    return pd.DataFrame(rows, columns=cols)


def build_audit_tables(
    raw_df: pd.DataFrame, clean_df: pd.DataFrame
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
    b5 = (
        pd.DataFrame(clean_df.attrs["ma_khong_khop"])
        if "ma_khong_khop" in clean_df.attrs
        else build_unmatched_table(raw_df, clean_df)
    )
    if "phien_bi_loai" in clean_df.attrs:
        b6 = pd.DataFrame(clean_df.attrs["phien_bi_loai"])
    else:
        steps = clean_df.attrs.get("cleaning_steps", {})
        b6 = pd.DataFrame(
            [{"buoc": k, "so_dong": int(v)} for k, v in steps.items()],
            columns=["buoc", "so_dong"],
        )
    return b5, b6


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
    raw_df.attrs.update(nap_meta.get("attrs", {}))
    return raw_df, nap_meta


def save_clean_csv(clean_df: pd.DataFrame, out_clean: Path) -> None:
    """Write the cleaned dataset to CSV.

    Tham so:
        clean_df: Cleaned DataFrame returned by `lam_sach`.
        out_clean: Destination CSV path.
    Tra ve:
        None.
    Ngoai le:
        ProjectError: If the file cannot be written.
    """
    out_clean.parent.mkdir(parents=True, exist_ok=True)
    try:
        clean_df.to_csv(out_clean, index=False)
    except OSError as exc:
        raise ProjectError(
            f"{out_clean}: failed to write clean CSV ({exc})"
        ) from exc


def write_clean_outputs(
    config: dict,
    raw_df: pd.DataFrame,
    clean_df: pd.DataFrame,
    nap_meta: dict,
    lam_sach_mod: ModuleType,
) -> None:
    """Persist cleaned dataset, b5/b6 audits, and cleaning metadata.

    Tham so:
        config: Validated project configuration dictionary.
        raw_df: Combined raw DataFrame prior to cleaning.
        clean_df: Cleaned DataFrame returned by `lam_sach`.
        nap_meta: Metadata mapping loaded from `thong_tin_nap`.
        lam_sach_mod: Imported `lam_sach` module.
    Tra ve:
        None.
    Ngoai le:
        ProjectError: If writing CSV or JSON outputs fails.
    """
    save_clean_csv(clean_df, Path(config["dau_ra"]["sach"]))
    bang_dir = Path(config["dau_ra"]["bang"])
    bang_dir.mkdir(parents=True, exist_ok=True)
    b5, b6 = build_audit_tables(raw_df, clean_df)
    b5.to_csv(bang_dir / "b5_khoa_khong_khop.csv", index=False)
    b6.to_csv(bang_dir / "b6_phien_bi_loai.csv", index=False)
    info = {
        "so_dong_tho": int(nap_meta.get("so_dong_tho", len(raw_df))),
        "so_dong_nap": int(len(raw_df)),
        "so_dong_sach": int(len(clean_df)),
        "so_ma_co_phieu": int(clean_df["ticker"].nunique()),
        "thong_ke_lam_sach": compute_clean_stats(
            raw_df, clean_df, config, lam_sach_mod
        ),
        "cleaning_steps": clean_df.attrs.get("cleaning_steps", {}),
    }
    write_json_mapping(Path(config["dau_ra"]["thong_tin_sach"]), info)


def descriptive_tables(
    clean_df: pd.DataFrame, analyzer: RangeAnalyzer
) -> dict[str, pd.DataFrame]:
    """Compute the descriptive and sensitivity tables b1-b4, b7-b9.

    Tham so:
        clean_df: Cleaned session-level stock DataFrame.
        analyzer: RangeAnalyzer instance.
    Tra ve:
        Mapping of CSV filename to DataFrame.
    Ngoai le:
        ProjectError: If any analysis fails.
    """
    extra = ["market", "group", "subgroup"]
    return {
        "b1_tong_hop_theo_san_nhom.csv": analyzer.summarize(
            clean_df, ["market", "group"]
        ),
        "b2_chenh_lech_theo_san.csv": analyzer.market_gaps(clean_df),
        "b3_tong_hop_nhom_con.csv": analyzer.summarize(
            clean_df, ["market", "subgroup"]
        ),
        "b4_do_nhay_trong_so_nguong.csv": (
            analyzer.sensitivity_comparison(clean_df)
        ),
        "b7_trung_vi_theo_ma.csv": analyzer.ticker_medians(
            clean_df, extra_cols=extra
        ),
        "b8_theo_quy.csv": analyzer.quarterly_summary(clean_df),
        "b9_bo_tung_ma.csv": analyzer.leave_one_out(clean_df),
    }


def regression_tables(
    clean_df: pd.DataFrame,
    inference: StatisticalInferenceAnalyzer,
    modeler: ExplanatoryModeler,
) -> dict[str, pd.DataFrame]:
    """Compute the inference and supervised ML tables b10-b12.

    Tham so:
        clean_df: Cleaned session-level stock DataFrame.
        inference: StatisticalInferenceAnalyzer instance.
        modeler: ExplanatoryModeler instance.
    Tra ve:
        Mapping of CSV filename to DataFrame.
    Ngoai le:
        ProjectError: If any analysis fails.
    """
    return {
        "b10_kiem_dinh_bootstrap.csv": inference.market_inference(clean_df),
        "b11_hoi_quy_kiem_soat.csv": (
            modeler.controlled_gap_regression(clean_df)
        ),
        "b12_phan_loai_hanh_vi.csv": (
            modeler.classify_group_behavior(clean_df)
        ),
    }


def sql_pca_tables(
    clean_df: pd.DataFrame,
    unsupervised: UnsupervisedRangeAnalyzer,
    sql_analyzer: SqlRangeAnalyzer,
) -> dict[str, pd.DataFrame]:
    """Compute the SQL, PCA, and clustering tables b13-b18.

    Tham so:
        clean_df: Cleaned session-level stock DataFrame.
        unsupervised: UnsupervisedRangeAnalyzer instance.
        sql_analyzer: SqlRangeAnalyzer instance.
    Tra ve:
        Mapping of CSV filename to DataFrame.
    Ngoai le:
        ProjectError: If any analysis fails.
    """
    cluster_profile, _ = unsupervised.cluster_behavior(clean_df)
    pca_scores, _ = unsupervised.pca_projection(clean_df)
    return {
        "b13_truy_van_sql_san_nhom.csv": (
            sql_analyzer.query_market_group_profile(clean_df)
        ),
        "b14_phan_cum_hanh_vi.csv": cluster_profile,
        "b15_top_ma_bien_do_sql.csv": (
            sql_analyzer.query_top_volatile_tickers(clean_df)
        ),
        "b16_pca_co_phieu.csv": pca_scores,
        "b17_pca_scree.csv": unsupervised.pca_scree_table(clean_df),
        "b18_chan_doan_phan_cum.csv": (
            unsupervised.clustering_diagnostics(clean_df)
        ),
    }


def model_tables(
    clean_df: pd.DataFrame,
    inference: StatisticalInferenceAnalyzer,
    modeler: ExplanatoryModeler,
    unsupervised: UnsupervisedRangeAnalyzer,
    sql_analyzer: SqlRangeAnalyzer,
) -> dict[str, pd.DataFrame]:
    """Compute the inference, ML, SQL, and PCA tables b10-b18.

    Tham so:
        clean_df: Cleaned session-level stock DataFrame.
        inference: StatisticalInferenceAnalyzer instance.
        modeler: ExplanatoryModeler instance.
        unsupervised: UnsupervisedRangeAnalyzer instance.
        sql_analyzer: SqlRangeAnalyzer instance.
    Tra ve:
        Mapping of CSV filename to DataFrame.
    Ngoai le:
        ProjectError: If any analysis fails.
    """
    tables = regression_tables(clean_df, inference, modeler)
    tables.update(sql_pca_tables(clean_df, unsupervised, sql_analyzer))
    return tables


def export_analysis_tables(
    clean_df: pd.DataFrame,
    bang_dir: Path,
    analyzer: RangeAnalyzer,
    inference: StatisticalInferenceAnalyzer,
    modeler: ExplanatoryModeler,
    unsupervised: UnsupervisedRangeAnalyzer,
    sql_analyzer: SqlRangeAnalyzer,
) -> dict[str, pd.DataFrame]:
    """Export all 16 analysis CSV tables into `bang_dir`.

    Tham so:
        clean_df: Cleaned session-level stock DataFrame.
        bang_dir: Output directory for CSV tables.
        analyzer: RangeAnalyzer instance.
        inference: StatisticalInferenceAnalyzer instance.
        modeler: ExplanatoryModeler instance.
        unsupervised: UnsupervisedRangeAnalyzer instance.
        sql_analyzer: SqlRangeAnalyzer instance.
    Tra ve:
        Mapping of output CSV filenames to exported DataFrames.
    Ngoai le:
        ProjectError: If any analysis or CSV export fails.
    """
    bang_dir.mkdir(parents=True, exist_ok=True)
    tables = descriptive_tables(clean_df, analyzer)
    tables.update(
        model_tables(clean_df, inference, modeler, unsupervised, sql_analyzer)
    )
    for fname, frame in tables.items():
        frame.to_csv(bang_dir / fname, index=False)
    return tables
