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
from .doi_chieu import CatalogTables, ReportChecks
from .phan_tich import AnalysisResult, HfSubgroupAnalyzer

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
TABLE_FILES = {
    "b1": "b1_tong_hop_theo_san_nhom.csv",
    "b2": "b2_chenh_lech_theo_san.csv",
    "b3": "b3_tong_hop_nhom_con.csv",
    "b4": "b4_do_nhay_trong_so_nguong.csv",
    "b7": "b7_trung_vi_theo_ma.csv",
    "b8": "b8_theo_quy.csv",
    "b9": "b9_bo_tung_ma.csv",
    "b10": "b10_phan_ra_nhom_con_hf.csv",
    "b13": "b13_do_nhay_hai_danh_muc.csv",
    "b14": "b14_hai_danh_muc_theo_quy.csv",
    "b15": "b15_bo_tung_ma_hai_danh_muc.csv",
}


CATALOG_FILES = ("so_sanh_danh_muc.csv", "ma_can_ra_soat.csv", "do_nhay_danh_muc.csv")
ANALYSIS_NAMES = (*TABLE_FILES.values(), *CATALOG_FILES)
CHART_COLUMNS = {
    CATALOG_FILES[0]: ("market", "so_ma_mendeley", "so_ma_chung", "so_ma_hf",
                       "mendeley_pct", "hf_pct"),
    CATALOG_FILES[1]: ("market", "ticker", "subgroup", "uu_tien_ra"),
    CATALOG_FILES[2]: ("market", "hf_pct_truoc", "hf_pct_sau"),
    TABLE_FILES["b7"]: ("market", "group", "subgroup", "ticker", "median_pct", "so_phien"),
    TABLE_FILES["b10"]: ("market", "nhom_hf", "so_ma", "median_pct", "q1_pct", "q3_pct"),
    TABLE_FILES["b14"]: ("market", "quarter", "chenh_nguon_dpt"),
}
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
    receipt = {
        "sha256_sach": clean_meta["sha256_sach"],
        "sha256_phan_tich": analysis_hash(config),
        "tep": {path.as_posix(): file_hash(path) for path in paths},
        "ket_qua": metrics or {},
    }
    if stage == "thong_tin_bieu_do":
        receipt["dpi"] = config["dpi_bieu_do"]
    write_json_mapping(Path(config["dau_ra"][stage]), receipt)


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
    if stage == "thong_tin_bieu_do" and receipt.get("dpi") != config["dpi_bieu_do"]:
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
    result: AnalysisResult, bang_dir: Path
) -> dict[str, pd.DataFrame]:
    """Gan ten tep va ghi cac bang ma tang phan tich da ban giao.

    Tham so:
        result: Bang va chi so cua mot lan phan tich.
        bang_dir: Thu muc dau_ra.bang.
    Tra ve:
        Anh xa ten CSV toi chinh bang da tinh.
    Ngoai le:
        ProjectError: Khong ghi duoc bang.
    """
    tables = {TABLE_FILES[key]: frame for key, frame in result.tables.items()}
    for name, frame in zip(CATALOG_FILES, result.catalogs, strict=True):
        if frame is not None:
            tables[name] = frame
    try:
        bang_dir.mkdir(parents=True, exist_ok=True)
        for fname, frame in tables.items():
            frame.to_csv(bang_dir / fname, index=False)
    except OSError as exc:
        raise ProjectError(
            f"{bang_dir}: failed to export tables ({exc})"
        ) from exc
    return tables


def read_analysis_result(
    receipt: dict, clean: pd.DataFrame, checks: ReportChecks
) -> AnalysisResult | None:
    """Doc cac bang da kiem SHA-256 khi chi chay buoc ve.

    Tham so:
        receipt: Metadata da qua valid_stage_receipt.
        clean: Cac phien sach dung de bo sung gia dong cua.
        checks: Bo doi chieu dung chung.
    Tra ve:
        Bang goc va du lieu tung ma de ve ma khong tinh lai trung vi, hoac None
        khi metadata khong liet ke du bang can ve hoac bang sai luoc do.
    Ngoai le:
        ProjectError: Khong doc duoc tep CSV da liet ke.
    """
    files = {Path(name).name: Path(name) for name in receipt["tep"]}
    required = [*CATALOG_FILES, TABLE_FILES["b7"], TABLE_FILES["b14"]]
    if any(name not in files for name in required):
        return None
    try:
        frames = {
            name: pd.read_csv(
                files[name], float_precision="round_trip", keep_default_na=False, na_values=[""]
            )
            for name in files
        }
    except (OSError, ValueError) as exc:
        raise ProjectError(f"Cannot read analysis tables: {exc}") from exc
    baseline = frames[CATALOG_FILES[0]]
    needs_hf = "so_ma_hf" in baseline and bool(baseline["so_ma_hf"].sum())
    if needs_hf and TABLE_FILES["b10"] not in files:
        return None
    for name, columns in CHART_COLUMNS.items():
        if name in frames and not set(columns).issubset(frames[name].columns):
            return None
    tables = {key: frames[name] for key, name in TABLE_FILES.items() if name in frames}
    catalogs = CatalogTables(*(frames[name] for name in CATALOG_FILES))
    hf_tickers = None
    if "b10" in tables:
        stocks = tables["b7"].rename(columns={"median_pct": "range_pct"})
        metadata = checks.labels(clean)
        if metadata is None:
            raise ProjectError("HF chart: missing labels")
        try:
            stocks = stocks.merge(metadata, on="ticker", validate="one_to_one")
        except (KeyError, ValueError) as exc:
            raise ProjectError(f"Cannot read analysis tables: {exc}") from exc
        hf_tickers = HfSubgroupAnalyzer(checks.analyzer, checks).ticker_subgroups(clean, stocks)
    return AnalysisResult(catalogs, tables, receipt["ket_qua"], hf_tickers)


def build_summary_payload(
    config: dict,
    elapsed_sec: float,
) -> dict[str, object]:
    """Tong hop noi dung UTF-8 cho `tom_tat.json` dung chuan muc 5.4.

    Tham so:
        config: Dict cau hinh da kiem tra hop le.
        elapsed_sec: Tong thoi gian chay tinh bang giay cho lan goi nay.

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
