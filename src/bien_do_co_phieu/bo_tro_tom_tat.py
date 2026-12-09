"""Helpers assembling the `tom_tat.json` summary payload."""
from pathlib import Path
import platform

from .lop_co_so import read_json_mapping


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


def build_source_list(config: dict) -> list[dict[str, str]]:
    """List the three data sources with their configured paths.

    Tham so:
        config: Validated configuration dictionary.
    Tra ve:
        List of dictionaries with `ten`, `loai`, and `duong_dan`.
    Ngoai le:
        None.
    """
    return [
        {
            "ten": label,
            "loai": kind,
            "duong_dan": str(config[key]["duong_dan"]),
        }
        for key, label, kind in SOURCE_LABELS
    ]


def row_counts(
    existing: dict, nap_meta: dict, clean_meta: dict
) -> dict[str, object]:
    """Collect row counts and cleaning counters for the summary.

    Tham so:
        existing: Previously written summary mapping.
        nap_meta: Ingestion metadata mapping.
        clean_meta: Cleaning metadata mapping.
    Tra ve:
        Dictionary with raw rows, clean rows, and cleaning counters.
    Ngoai le:
        None.
    """
    raw_rows = nap_meta.get("so_dong_tho", existing.get("so_dong_tho", 0))
    stats = existing.get("thong_ke_lam_sach", DEFAULT_CLEAN_STATS)
    return {
        "so_dong_tho": int(clean_meta.get("so_dong_tho", raw_rows)),
        "so_dong_sach": int(
            clean_meta.get("so_dong_sach", existing.get("so_dong_sach", 0))
        ),
        "thong_ke_lam_sach": clean_meta.get("thong_ke_lam_sach", stats),
    }


def output_listings(config: dict, existing: dict) -> dict[str, list[str]]:
    """List generated PNG and CSV files, falling back to old values.

    Tham so:
        config: Validated configuration dictionary.
        existing: Previously written summary mapping.
    Tra ve:
        Dictionary with the `hinh` and `bang` file lists.
    Ngoai le:
        None.
    """
    hinh_dir = Path(config["dau_ra"]["hinh"])
    bang_dir = Path(config["dau_ra"]["bang"])
    return {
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
    }


def build_summary_payload(
    config: dict,
    elapsed_sec: float,
    ket_qua: dict[str, object] | None = None,
) -> dict[str, object]:
    """Assemble the UTF-8 `tom_tat.json` payload matching section 5.4.

    Tham so:
        config: Validated configuration dictionary.
        elapsed_sec: Total runtime in seconds for this invocation.
        ket_qua: Optional newly computed `answer_question` dictionary.
    Tra ve:
        Complete JSON-serializable summary payload dictionary.
    Ngoai le:
        ProjectError: If reading existing metadata JSON files fails.
    """
    existing = read_json_mapping(Path(config["dau_ra"]["tom_tat"]))
    nap_meta = read_json_mapping(Path(config["dau_ra"]["thong_tin_nap"]))
    clean_meta = read_json_mapping(Path(config["dau_ra"]["thong_tin_sach"]))
    payload: dict[str, object] = {
        "nhom": str(config.get("nhom", "")),
        "thanh_vien": list(config.get("thanh_vien", [])),
        "cau_hoi": str(config.get("cau_hoi", "")),
        "nguon_du_lieu": build_source_list(config),
    }
    payload.update(row_counts(existing, nap_meta, clean_meta))
    payload["ket_qua"] = (
        ket_qua if ket_qua is not None else existing.get("ket_qua", {})
    )
    payload.update(output_listings(config, existing))
    payload["seed"] = int(config["seed"])
    payload["phien_ban_python"] = platform.python_version()
    payload["thoi_gian_chay_giay"] = round(float(elapsed_sec), 3)
    return payload
