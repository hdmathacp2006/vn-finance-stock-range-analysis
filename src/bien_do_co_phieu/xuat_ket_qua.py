"""Ghi nhat ky (logging) cac giai doan va xuat tep ket qua cua pipeline."""

import logging
import platform
from pathlib import Path

import pandas as pd

from .lop_co_so import (
    ProjectError,
    analysis_hash,
    file_hash,
    read_json_mapping,
    rules_hash,
    write_json_mapping,
)
from .phan_tich import HfSubgroupAnalyzer, RangeAnalyzer, ReportChecks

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

AUDIT_NAMES = ("b5_khoa_khong_khop.csv", "b6_phien_bi_loai.csv")
ANALYSIS_NAMES = (
    "b1_tong_hop_theo_san_nhom.csv", "b2_chenh_lech_theo_san.csv",
    "b3_tong_hop_nhom_con.csv", "b4_do_nhay_trong_so_nguong.csv",
    "b7_trung_vi_theo_ma.csv", "b8_theo_quy.csv", "b9_bo_tung_ma.csv",
    "b10_phan_ra_nhom_con_hf.csv", "b13_do_nhay_hai_danh_muc.csv",
    "b14_hai_danh_muc_theo_quy.csv", "b15_bo_tung_ma_hai_danh_muc.csv",
    "so_sanh_danh_muc.csv", "ma_can_ra_soat.csv", "do_nhay_danh_muc.csv",
)
LEGACY_ANALYSIS_NAMES = (
    "b10_hoi_quy_kiem_soat_ra_soat.csv",
    "b11_phan_loai_uu_tien_ra.csv",
    "b12_xep_hang_ra_soat_ml.csv",
)
CHART_NAMES = ("h1_so_sanh_danh_muc.png", "h2_giao_va_bat_dong.png",
               "h3_do_nhay_danh_muc.png", "h4_chenh_lech_theo_quy.png",
               "h5_phan_ra_nhom_con_hf.png", "h1_muc.png", "h2_do_nhay.png")
LEGACY_CHART_NAMES = ("h4_hoi_quy_ra_soat.png",)


def invalidate_outputs(config: dict, stage: str) -> None:
    """Vo hieu hoa dau ra thuoc cac giai doan phu thuoc, khong cham du lieu tho.

    Tham so:
        config: Cau hinh pipeline.
        stage: Giai doan sap ghi ket qua moi.

    Tra ve:
        None.

    Ngoai le:
        OSError: Khi khong the xoa tep dau ra cu.
    """
    out = config["dau_ra"]
    paths = [Path(out["tom_tat"])]
    if stage == "nap":
        paths.append(Path(out["thong_tin_nap"]))
    if stage in {"nap", "lam-sach"}:
        paths += [Path(out["thong_tin_sach"]), Path(out["sach"])]
        paths += [Path(out["bang"]) / name for name in AUDIT_NAMES]
    if stage in {"nap", "lam-sach", "phan-tich"}:
        paths.append(Path(out["thong_tin_phan_tich"]))
        paths += [Path(out["bang"]) / name for name in (*ANALYSIS_NAMES, *LEGACY_ANALYSIS_NAMES)]
    paths.append(Path(out["thong_tin_bieu_do"]))
    paths += [Path(out["hinh"]) / name for name in (*CHART_NAMES, *LEGACY_CHART_NAMES)]
    for path in paths:
        path.unlink(missing_ok=True)


def write_stage_receipt(
    config: dict, stage: str, paths: list[Path], metrics: dict | None = None
) -> None:
    """Ghi metadata chung minh cac tep ket qua cung thuoc mau va cau hinh hien tai.

    Tham so:
        config: Cau hinh pipeline.
        stage: Ten metadata phan tich hoac bieu do.
        paths: Danh sach tep dau ra da ghi thanh cong.
        metrics: Cac chi so tra loi cau hoi, neu co.

    Tra ve:
        None.

    Ngoai le:
        ProjectError: Khi ghi metadata that bai.
        OSError: Khi khong the doc tep de tinh SHA-256.
    """
    clean_meta = read_json_mapping(Path(config["dau_ra"]["thong_tin_sach"]))
    write_json_mapping(Path(config["dau_ra"][stage]), {
        "sha256_sach": clean_meta["sha256_sach"],
        "sha256_phan_tich": analysis_hash(config),
        "tep": {path.as_posix(): file_hash(path) for path in paths},
        "ket_qua": metrics or {},
    })


def valid_stage_receipt(config: dict, stage: str, clean_meta: dict) -> dict:
    """Chi tra ve metadata co cung mau, quy tac va cac tep dung SHA-256.

    Tham so:
        config: Cau hinh pipeline.
        stage: Ten metadata can kiem tra.
        clean_meta: Metadata cua bang sach da xac minh.

    Tra ve:
        Dict metadata hop le hoac dict rong neu khong con tuong thich.

    Ngoai le:
        ProjectError: Metadata JSON khong doc duoc.
    """
    if not clean_meta:
        return {}
    receipt = read_json_mapping(Path(config["dau_ra"][stage]))
    if (receipt.get("sha256_sach") != clean_meta.get("sha256_sach")
            or receipt.get("sha256_phan_tich") != analysis_hash(config)):
        return {}
    files = receipt.get("tep")
    folder = Path(config["dau_ra"]["bang" if stage == "thong_tin_phan_tich" else "hinh"])
    allowed = ANALYSIS_NAMES if stage == "thong_tin_phan_tich" else CHART_NAMES
    if not isinstance(files, dict) or not files:
        return {}
    for name, digest in files.items():
        path = Path(name)
        if path.parent != folder or path.name not in allowed or not path.is_file():
            return {}
        if file_hash(path) != digest:
            return {}
    return receipt


def build_stage_logger(
    log_path: Path, logger_name: str
) -> tuple[logging.Logger, logging.FileHandler]:
    """Cau hinh file logger UTF-8 de kiem toan cac giai doan pipeline.

    Tham so:
        log_path: Path tep log dau ra.
        logger_name: Chuoi ten logger duy nhat.

    Tra ve:
        Tuple gom Logger va FileHandler da cau hinh.

    Ngoai le:
        OSError: Khi khong the tao thu muc hoac mo tep log.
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
    """Doc bang CSV nen gzip tam thoi va metadata JSON cua buoc nap du lieu.

    Tham so:
        config: Dict cau hinh du an da duoc kiem tra hop le.

    Tra ve:
        Tuple `(raw_df_with_attrs, nap_metadata_dict)`.

    Ngoai le:
        ProjectError: Khi tep tam thoi bi thieu, sai hash hoac khong doc duoc.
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
    """Tao hai bang kiem toan ma khong khop (b5) va phien bi loai (b6).

    Tham so:
        clean_df: DataFrame da lam sach tra ve tu buoc `lam_sach`.

    Tra ve:
        Tuple `(b5_unmatched, b6_rejected)` gom hai DataFrame.

    Ngoai le:
        Khong co (None).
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
    """Luu bo du lieu sach, hai bang kiem toan b5/b6 va metadata lam sach.

    Tham so:
        config: Dict cau hinh du an da kiem tra hop le.
        clean_df: DataFrame da lam sach co cac bo dem thong ke hop le.
        nap_meta: Metadata buoc nap gom tong so dong dau vao.

    Tra ve:
        Khong co (None).

    Ngoai le:
        ProjectError: Khi ghi tep CSV hoac JSON bi loi.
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
    subgroup_analyzer: HfSubgroupAnalyzer | None = None,
) -> dict[str, pd.DataFrame]:
    """Xuat cac bang thong ke mo ta, do nhay va phan ra nhom con HF ra CSV.

    Tham so:
        clean_df: DataFrame phien giao dich da lam sach.
        bang_dir: Path thu muc luu cac tep bang CSV.
        analyzer: Doi tuong RangeAnalyzer.
        subgroup_analyzer: Doi tuong HfSubgroupAnalyzer tuy chon cho nhom con HF.

    Tra ve:
        Dict anh xa tu ten tep CSV sang DataFrame da xuat.

    Ngoai le:
        ProjectError: Khi phan tich hoac ghi tep CSV bi loi.
    """
    bang_dir.mkdir(parents=True, exist_ok=True)
    has_sub = "subgroup" in clean_df.columns
    ticker_cols = ["market", "group", "subgroup"] if has_sub else [
        "market",
        "group",
    ]
    levels = analyzer.group_levels(clean_df)
    gaps = analyzer.differences(levels)
    tables: dict[str, pd.DataFrame] = {
        "b1_tong_hop_theo_san_nhom.csv": levels,
        "b2_chenh_lech_theo_san.csv": gaps,
        "b4_do_nhay_trong_so_nguong.csv": analyzer.sensitivity(clean_df),
        "b7_trung_vi_theo_ma.csv": analyzer.per_ticker(clean_df, ticker_cols),
        "b8_theo_quy.csv": analyzer.quarterly_summary(clean_df),
    }
    if gaps["chenh_dpt"].notna().any():
        tables["b9_bo_tung_ma.csv"] = analyzer.leave_one_out(clean_df)
    else:
        tables["b9_bo_tung_ma.csv"] = pd.DataFrame(columns=[
            "market", "nhan_san", "ticker", "group", "median_ma_pct", "so_phien",
            "chenh_goc_dpt", "chenh_moi_dpt", "thay_doi_dpt", "giu_nguyen_dau",
        ])
    if has_sub:
        tables["b3_tong_hop_nhom_con.csv"] = analyzer.summarize(
            clean_df, ["market", "subgroup"]
        )
        checks = ReportChecks(analyzer.config["doi_chieu"])
        tables["b13_do_nhay_hai_danh_muc.csv"] = checks.weighting_sensitivity(
            clean_df, analyzer.thresholds
        )
        tables["b14_hai_danh_muc_theo_quy.csv"] = checks.quarterly_catalogs(clean_df)
        tables["b15_bo_tung_ma_hai_danh_muc.csv"] = checks.leave_one_out_catalogs(clean_df)
    if (
        has_sub
        and subgroup_analyzer is not None
        and {"industry", "sector"}.issubset(clean_df)
        and clean_df["subgroup"].isin(["ca_hai", "chi_hugging_face"]).any()
    ):
        tables["b10_phan_ra_nhom_con_hf.csv"] = subgroup_analyzer.summarize_subgroups(clean_df)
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
    """Tong hop noi dung UTF-8 cho `tom_tat.json` dung chuan muc 5.4.

    Tham so:
        config: Dict cau hinh da kiem tra hop le.
        elapsed_sec: Tong thoi gian chay tinh bang giay cho lan goi nay.
        ket_qua: Dict ket qua tra loi moi tinh duoc (tuy chon).

    Tra ve:
        Dict payload day du san sang serialize ra JSON.

    Ngoai le:
        ProjectError: Khi doc cac tep metadata JSON truoc do bi loi.
    """
    nap_meta = read_json_mapping(Path(config["dau_ra"]["thong_tin_nap"]))
    clean_meta = read_json_mapping(Path(config["dau_ra"]["thong_tin_sach"]))
    if nap_meta.get("sha256_quy_tac") != rules_hash(config):
        nap_meta = {}
    clean_path = Path(config["dau_ra"]["sach"])
    if (not nap_meta or not clean_path.is_file()
            or clean_meta.get("sha256_quy_tac") != rules_hash(config)
            or clean_meta.get("sha256_tiep_nhan") != nap_meta.get("sha256_tiep_nhan")
            or clean_meta.get("sha256_sach") != file_hash(clean_path)):
        clean_meta = {}
    analysis = valid_stage_receipt(config, "thong_tin_phan_tich", clean_meta)
    charts = valid_stage_receipt(config, "thong_tin_bieu_do", clean_meta)
    audit = []
    for i, name in enumerate(AUDIT_NAMES, start=5):
        path = Path(config["dau_ra"]["bang"]) / name
        if clean_meta and path.is_file() and file_hash(path) == clean_meta.get(f"sha256_b{i}"):
            audit.append(path.as_posix())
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
        "so_dong_tho": int(nap_meta.get("so_dong_tho", 0)),
        "so_dong_sach": int(clean_meta.get("so_dong_sach", 0)),
        "thong_ke_lam_sach": clean_meta.get("thong_ke_lam_sach", DEFAULT_CLEAN_STATS),
        "ket_qua": analysis.get("ket_qua", {}),
        "hinh": sorted(charts.get("tep", {})),
        "bang": sorted([*audit, *analysis.get("tep", {})]),
        "seed": int(config["seed"]),
        "phien_ban_python": platform.python_version(),
        "thoi_gian_chay_giay": round(float(elapsed_sec), 3),
    }
