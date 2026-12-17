"""Doc va kiem tra cau hinh co duong dan tuong doi."""
import math
from datetime import date
from pathlib import Path

import yaml

from .lop_co_so import ProjectError

REQUIRED_SECTIONS = ("gia", "mendeley", "api", "phan_tich", "dau_ra")
INTERIM_KEYS = {"tiep_nhan", "thong_tin_nap", "thong_tin_sach",
                "thong_tin_phan_tich", "thong_tin_bieu_do"}
OUTPUT_KEYS = INTERIM_KEYS | {"sach", "bang", "hinh", "tom_tat", "log"}


def validate_sections(config: object) -> None:
    """Kiem tra cac muc YAML, anh xa cot va seed.

    Tham so:
        config: Dict cau hinh.
    Tra ve:
        None.
    Ngoai le:
        ValueError: Khi du lieu, cau hinh hoac thao tac khong hop le.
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


def validate_date_and_markets(analysis: dict) -> None:
    """Kiem tra khoang ngay, dinh dang ngay, san va nhan hien thi.

    Tham so:
        analysis: Muc phan_tich cua cau hinh.
    Tra ve:
        None.
    Ngoai le:
        ValueError: Khi du lieu, cau hinh hoac thao tac khong hop le.
    """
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
    labels = analysis.get("nhan_thi_truong")
    if (
        not isinstance(labels, dict)
        or any(
            not isinstance(k, str)
            or not isinstance(v, str)
            or not k.strip()
            or not v.strip()
            for k, v in labels.items()
        )
        or any(
            not isinstance(labels.get(m), str) or not labels[m].strip()
            for m in markets
        )
    ):
        raise ValueError(
            "nhan_thi_truong must map every market to a non-empty label"
        )


def validate_sector_and_thresholds(analysis: dict) -> None:
    """Kiem tra nguong so phien va danh sach nhan tai chinh.

    Tham so:
        analysis: Muc phan_tich cua cau hinh.
    Tra ve:
        None.
    Ngoai le:
        ValueError: Khi du lieu, cau hinh hoac thao tac khong hop le.
    """
    thresholds = analysis.get("nguong_phien")
    if (
        not isinstance(thresholds, list)
        or not thresholds
        or any(type(x) is not int or x < 1 for x in thresholds)
        or len(set(thresholds)) != len(thresholds)
    ):
        raise ValueError(
            "nguong_phien must contain distinct positive integers"
        )
    fin_industries = analysis.get("nganh_tai_chinh")
    if (
        not isinstance(fin_industries, list)
        or not fin_industries
        or any(not isinstance(x, str) or not x.strip() for x in fin_industries)
    ):
        raise ValueError("nganh_tai_chinh must be a non-empty string list")
    fin_sector = analysis.get("sector_tai_chinh")
    if not isinstance(fin_sector, str) or not fin_sector.strip():
        raise ValueError("sector_tai_chinh must be a non-empty string")


def validate_api_page_size(api_cfg: dict) -> None:
    """Kiem tra kich thuoc trang REST API tu 1 den 100.

    Tham so:
        api_cfg: Muc cau hinh API.
    Tra ve:
        None.
    Ngoai le:
        ValueError: Khi du lieu, cau hinh hoac thao tac khong hop le.
    """
    page_size = api_cfg["kich_thuoc_trang"]
    if isinstance(page_size, bool) or not isinstance(page_size, int):
        raise ValueError("kich_thuoc_trang must be an integer")
    if not 1 <= page_size <= 100:
        raise ValueError("kich_thuoc_trang must be between 1 and 100")


def validate_optional_analysis_params(analysis: dict) -> None:
    """Kiem tra tham so L2 regularization tuy chon Ridge trong `phan_tich`.

    Tham so:
        analysis: Dict cau hinh `phan_tich` da duoc parse.
    Tra ve:
        Khong co (None).
    Ngoai le:
        ValueError: Khi `ridge_alpha` khong phai so huu han duong (> 0).
    """
    if type(analysis.get("bat_hoc_may", False)) is not bool:
        raise ValueError("bat_hoc_may must be a boolean")
    if "ridge_alpha" not in analysis:
        return
    val = analysis["ridge_alpha"]
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError("ridge_alpha must be a number")
    if not math.isfinite(val) or float(val) <= 0.0:
        raise ValueError("ridge_alpha must be a finite number > 0")


def validate_analysis_and_api(config: dict) -> None:
    """Kiem tra khoang ngay, tuy chon phan tich va tham so API.

    Tham so:
        config: Dict cau hinh.
    Tra ve:
        None.
    Ngoai le:
        ValueError: Khi du lieu, cau hinh hoac thao tac khong hop le.
    """
    analysis = config["phan_tich"]
    validate_date_and_markets(analysis)
    validate_sector_and_thresholds(analysis)
    validate_optional_analysis_params(analysis)
    validate_api_page_size(config["api"])


def build_path_rules(config: dict) -> list[tuple[str, str, tuple[str, ...]]]:
    """Lap danh sach rang buoc thu muc va duong dan dau vao, dau ra.

    Tham so:
        config: Dict cau hinh.
    Tra ve:
        list[tuple[str, str, tuple[str, ...]]].
    Ngoai le:
        ValueError: Khi du lieu, cau hinh hoac thao tac khong hop le.
    """
    if set(config["dau_ra"]) != OUTPUT_KEYS:
        raise ValueError("dau_ra must define all required output keys")
    rules: list[tuple[str, str, tuple[str, ...]]] = [
        (s, config[s]["duong_dan"], ("data", "raw"))
        for s in ("gia", "mendeley", "api")
    ]
    rules.append(
        ("api.doi_chieu", config["api"]["doi_chieu"], ("data", "external"))
    )
    for key, raw_path in config["dau_ra"].items():
        prefix = (
            ("data", "interim") if key in INTERIM_KEYS
            else ("data", "processed") if key == "sach"
            else ("ket_qua",)
        )
        rules.append((f"dau_ra.{key}", raw_path, prefix))
    return rules


def validate_paths(config: dict) -> None:
    """Kiem tra duong dan tuong doi va rang buoc thu muc.

    Tham so:
        config: Dict cau hinh.
    Tra ve:
        None.
    Ngoai le:
        ValueError: Khi du lieu, cau hinh hoac thao tac khong hop le.
    """
    for name, raw_path, prefix in build_path_rules(config):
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
    """Doc YAML va xac minh cac muc cau hinh, duong dan, thu muc doi chieu.

    Tham so:
        config_path: Duong dan tep YAML.
    Tra ve:
        Dict ket qua.
    Ngoai le:
        ProjectError: Khi du lieu, cau hinh hoac thao tac khong hop le.
    """
    try:
        with Path(config_path).open(encoding="utf-8") as handle:
            config = yaml.safe_load(handle)
        validate_sections(config)
        files = config.get("tep_nguon")
        if not isinstance(files, dict) or not files:
            raise ValueError("tep_nguon must contain the local snapshot")
        for name, entry in files.items():
            path = Path(name)
            if path.anchor or ".." in path.parts or path.as_posix() != name:
                raise ValueError(f"Invalid manifest path: {name}")
            if path.parts[:2] not in (("data", "raw"), ("data", "external")):
                raise ValueError(f"Source path must be in raw or external: {name}")
            if not isinstance(entry, dict) or type(entry.get("bytes")) is not int:
                raise ValueError(f"Invalid byte count for {name}")
            digest = entry.get("sha256")
            if entry["bytes"] < 1 or not isinstance(digest, str) or len(digest) != 64:
                raise ValueError(f"Invalid size or SHA-256 for {name}")
        doi_chieu = config.get("doi_chieu")
        review = (
            doi_chieu.get("nhan_uu_tien")
            if isinstance(doi_chieu, dict)
            else None
        )
        if not isinstance(review, list) or not review or any(
            not isinstance(label, str) or not label.strip() for label in review
        ):
            raise ValueError("doi_chieu.nhan_uu_tien must contain non-empty labels")
        validate_paths(config)
        if "thu_muc" in doi_chieu and Path(doi_chieu["thu_muc"]) != Path(config["dau_ra"]["bang"]):
            raise ValueError("doi_chieu.thu_muc must agree with dau_ra.bang")
        doi_chieu["thu_muc"] = config["dau_ra"]["bang"]
        doi_chieu["thi_truong"] = config["phan_tich"]["thi_truong"]
        return config
    except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as exc:
        raise ProjectError(
            f"{config_path}: invalid configuration ({exc})"
        ) from exc
