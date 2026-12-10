"""Doc cau hinh va kiem tra cac duong dan tuong doi."""
from datetime import date
from pathlib import Path

import yaml

from .lop_co_so import ProjectError

REQUIRED_SECTIONS = ("gia", "mendeley", "api", "phan_tich", "dau_ra")
INTERIM_KEYS = {"tiep_nhan", "thong_tin_nap", "thong_tin_sach"}
OUTPUT_KEYS = INTERIM_KEYS | {"sach", "bang", "hinh", "tom_tat", "log"}


def validate_sections(config: object) -> None:
    """Kiem tra cac muc chinh, bang anh xa cot va gia tri seed.

    Tham so:
        config: doi tuong doc tu cap ngoai cung cua tep YAML.
    Tra ve:
        Khong co.
    Ngoai le:
        ValueError: khi muc bat buoc, bang anh xa hoac seed khong hop le.
    """
    if not isinstance(config, dict):
        raise ValueError("root config must be a mapping")
    for section in REQUIRED_SECTIONS:
        if not isinstance(config.get(section), dict):
            raise ValueError(f"{section} must be a mapping")
    for source in ("gia", "mendeley", "api"):
        col_map = config[source].get("cot")
        if not isinstance(col_map, dict) or not col_map:
            raise ValueError(f"{source}.cot must be a non-empty mapping")
    seed = config.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    validate_analysis_and_api(config)


def validate_analysis_and_api(config: dict) -> None:
    """Kiem tra khoang ngay, tuy chon phan tich va kich thuoc trang API.

    Tham so:
        config: tu dien cau hinh da kiem tra cac muc.
    Tra ve:
        Khong co.
    Ngoai le:
        ValueError: khi khoang ngay, muc phan tich hoac kich thuoc trang khong hop le.
    """
    analysis = config["phan_tich"]
    start = date.fromisoformat(analysis["tu_ngay"])
    end = date.fromisoformat(analysis["den_truoc"])
    if start >= end:
        raise ValueError("tu_ngay must precede den_truoc")
    fmt = analysis.get("dinh_dang_ngay")
    if not isinstance(fmt, str) or not fmt.strip():
        raise ValueError("dinh_dang_ngay must be a non-empty string")
    markets = analysis.get("thi_truong")
    if not isinstance(markets, list) or not markets:
        raise ValueError("thi_truong must be a non-empty list")
    validate_comparison_options(analysis)
    page_size = config["api"]["kich_thuoc_trang"]
    if isinstance(page_size, bool) or not isinstance(page_size, int):
        raise ValueError("kich_thuoc_trang must be an integer")
    if not 1 <= page_size <= 100:
        raise ValueError("kich_thuoc_trang must be between 1 and 100")


def validate_comparison_options(analysis: dict) -> None:
    """Kiem tra nguong so phien khong trung va bang ten hien thi cua san.

    Tham so:
        analysis: muc phan tich trong cau hinh YAML.
    Tra ve:
        Khong co.
    Ngoai le:
        ValueError: duoc load_config chuyen thanh ProjectError.
    """
    cutoffs = analysis.get("nguong_phien")
    if (
        not isinstance(cutoffs, list)
        or any(type(value) is not int or value < 1 for value in cutoffs)
        or len(set(cutoffs)) != len(cutoffs)
    ):
        raise ValueError("nguong_phien must contain distinct positive integers")
    labels = analysis.get("nhan_thi_truong")
    if not isinstance(labels, dict) or any(
        not isinstance(key, str) or not isinstance(label, str)
        or not key.strip() or not label.strip()
        for key, label in labels.items()
    ):
        raise ValueError("nhan_thi_truong must map market codes to names")


def validate_paths(config: dict) -> None:
    """Kiem tra duong dan tuong doi cua cac tep dau vao va dau ra.

    Tham so:
        config: tu dien cau hinh da kiem tra cac muc.
    Tra ve:
        Khong co.
    Ngoai le:
        ValueError: khi thieu duong dan, dung duong dan tuyet doi hoac vuot thu muc cho phep.
    """
    if set(config["dau_ra"]) != OUTPUT_KEYS:
        raise ValueError("dau_ra must define all required output keys")
    path_rules: list[tuple[str, str, tuple[str, ...]]] = [
        (s, config[s]["duong_dan"], ("data", "raw"))
        for s in ("gia", "mendeley", "api")
    ]
    path_rules.append(
        ("api.doi_chieu", config["api"]["doi_chieu"], ("data", "external"))
    )
    for key, raw_path in config["dau_ra"].items():
        prefix = (
            ("data", "interim") if key in INTERIM_KEYS
            else ("data", "processed") if key == "sach"
            else ("ket_qua",)
        )
        path_rules.append((f"dau_ra.{key}", raw_path, prefix))
    for name, raw_path, prefix in path_rules:
        if not isinstance(raw_path, str) or not raw_path.strip():
            raise ValueError(f"{name} must be a non-empty string")
        path = Path(raw_path)
        if path.anchor or ".." in path.parts:
            raise ValueError(f"{name} must stay in repo: {path}")
        if path.parts[:len(prefix)] != prefix or len(path.parts) <= len(
            prefix
        ):
            raise ValueError(
                f"{name} must reside under {'/'.join(prefix)}"
            )


def load_config(config_path: str | Path = "cau_hinh.yaml") -> dict:
    """Doc cau hinh YAML, kiem tra cac muc va duong dan tuong doi.

    Tham so:
        config_path: duong dan den tep cau hinh YAML.
    Tra ve:
        Tu dien cau hinh da kiem tra.
    Ngoai le:
        ProjectError: khi tep hoac duong dan khong dung quy uoc cau hinh.
    """
    try:
        with Path(config_path).open(encoding="utf-8") as handle:
            config = yaml.safe_load(handle)
        validate_sections(config)
        validate_paths(config)
        return config
    except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as exc:
        raise ProjectError(
            f"{config_path}: invalid configuration ({exc})"
        ) from exc
