"""Doc va kiem tra cau hinh co duong dan tuong doi."""
import re
from datetime import date
from pathlib import Path

import yaml

from .lop_co_so import ProjectError

REQUIRED_SECTIONS = ("gia", "mendeley", "api", "phan_tich", "dau_ra")
INTERIM_KEYS = {"tiep_nhan", "thong_tin_nap", "thong_tin_sach",
                "thong_tin_phan_tich", "thong_tin_bieu_do"}
OUTPUT_KEYS = INTERIM_KEYS | {"sach", "bang", "hinh", "tom_tat", "log"}
DEFAULT_CHART_DPI = 180
MIN_CHART_DPI = 150


def validate_sections(config: object) -> None:
    """Kiem tra cac muc YAML, anh xa cot, seed va do phan giai anh.

    Tham so:
        config: Dict cau hinh.

    Tra ve:
        None.

    Ngoai le:
        ProjectError: Thieu muc bat buoc, anh xa cot, seed hoac DPI khong hop le.
    """
    if not isinstance(config, dict):
        raise ProjectError("root config must be a mapping")
    for section in REQUIRED_SECTIONS:
        if not isinstance(config.get(section), dict):
            raise ProjectError(f"{section} must be a mapping")
    for source in ("gia", "mendeley", "api"):
        col_map = config[source].get("cot")
        if not isinstance(col_map, dict) or not col_map:
            raise ProjectError(f"{source}.cot must be a non-empty mapping")
    seed = config.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ProjectError("seed must be an integer")
    dpi = config.get("dpi_bieu_do", DEFAULT_CHART_DPI)
    if type(dpi) is not int or dpi < MIN_CHART_DPI:
        raise ProjectError(f"dpi_bieu_do must be an int >= {MIN_CHART_DPI}")
    validate_analysis_and_api(config)


def validate_date_and_markets(analysis: dict) -> None:
    """Kiem tra khoang ngay, dinh dang ngay, san va nhan hien thi.

    Tham so:
        analysis: Muc phan_tich cua cau hinh.

    Tra ve:
        None.

    Ngoai le:
        ProjectError: Khoang ngay sai thu tu hoac thieu nhan san.
    """
    start = date.fromisoformat(analysis["tu_ngay"])
    end = date.fromisoformat(analysis["den_truoc"])
    if start >= end:
        raise ProjectError("tu_ngay must precede den_truoc")
    fmt = analysis.get("dinh_dang_ngay")
    if not isinstance(fmt, str) or not fmt.strip():
        raise ProjectError("dinh_dang_ngay must be a non-empty string")
    markets = analysis.get("thi_truong")
    if not isinstance(markets, list) or not markets:
        raise ProjectError("thi_truong must be a non-empty list")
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
        raise ProjectError(
            "nhan_thi_truong must map every market to a non-empty label"
        )


def validate_sector_and_thresholds(analysis: dict) -> None:
    """Kiem tra nguong so phien va danh sach nhan tai chinh.

    Tham so:
        analysis: Muc phan_tich cua cau hinh.

    Tra ve:
        None.

    Ngoai le:
        ProjectError: Nguong phien sai, lap lai hoac nhan nganh rong.
    """
    thresholds = analysis.get("nguong_phien")
    if (
        not isinstance(thresholds, list)
        or not thresholds
        or any(type(x) is not int or x < 1 for x in thresholds)
        or len(set(thresholds)) != len(thresholds)
    ):
        raise ProjectError(
            "nguong_phien must contain distinct positive integers"
        )
    fin_industries = analysis.get("nganh_tai_chinh")
    if (
        not isinstance(fin_industries, list)
        or not fin_industries
        or any(not isinstance(x, str) or not x.strip() for x in fin_industries)
    ):
        raise ProjectError("nganh_tai_chinh must be a non-empty string list")
    fin_sector = analysis.get("sector_tai_chinh")
    if not isinstance(fin_sector, str) or not fin_sector.strip():
        raise ProjectError("sector_tai_chinh must be a non-empty string")


def validate_api_page_size(api_cfg: dict) -> None:
    """Kiem tra kich thuoc trang REST API tu 1 den 100.

    Tham so:
        api_cfg: Muc cau hinh API.

    Tra ve:
        None.

    Ngoai le:
        ProjectError: Kich thuoc trang nam ngoai khoang 1 den 100.
    """
    page_size = api_cfg["kich_thuoc_trang"]
    if isinstance(page_size, bool) or not isinstance(page_size, int):
        raise ProjectError("kich_thuoc_trang must be an integer")
    if not 1 <= page_size <= 100:
        raise ProjectError("kich_thuoc_trang must be between 1 and 100")


def validate_analysis_and_api(config: dict) -> None:
    """Kiem tra khoang ngay, tuy chon phan tich va tham so API.

    Tham so:
        config: Dict cau hinh.

    Tra ve:
        None.

    Ngoai le:
        ProjectError: Tham so phan tich hoac phan trang sai.
    """
    analysis = config["phan_tich"]
    validate_date_and_markets(analysis)
    validate_sector_and_thresholds(analysis)
    validate_api_page_size(config["api"])


def build_path_rules(config: dict) -> list[tuple[str, str, tuple[str, ...]]]:
    """Lap danh sach rang buoc thu muc va duong dan dau vao, dau ra.

    Tham so:
        config: Dict cau hinh.

    Tra ve:
        list[tuple[str, str, tuple[str, ...]]].

    Ngoai le:
        ProjectError: Thieu cau hinh thu muc hoac ten tep.
    """
    if set(config["dau_ra"]) != OUTPUT_KEYS:
        raise ProjectError("dau_ra must define all required output keys")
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
        ProjectError: Duong dan tuyet doi hoac vuot thu muc cho phep.
    """
    for name, raw_path, prefix in build_path_rules(config):
        if not isinstance(raw_path, str) or not raw_path.strip():
            raise ProjectError(f"{name} must be a non-empty string")
        path = Path(raw_path)
        if path.anchor or ".." in path.parts:
            raise ProjectError(f"{name} must stay in repo: {path}")
        if path.parts[:len(prefix)] != prefix or len(path.parts) <= len(
            prefix
        ):
            raise ProjectError(
                f"{name} must reside under {'/'.join(prefix)}"
            )


def validate_source_manifest(manifest: object) -> None:
    """Kiem tra luoc do va duong dan trong manifest tep nguon.

    Tham so:
        manifest: Gia tri tep_nguon doc tu YAML.

    Tra ve:
        None.

    Ngoai le:
        ProjectError: Manifest sai duong dan, dung luong hoac dinh dang SHA-256.
    """
    if not isinstance(manifest, dict) or not manifest:
        raise ProjectError("tep_nguon must contain the local snapshot")
    for name, entry in manifest.items():
        if not isinstance(name, str):
            raise ProjectError(f"Invalid manifest path: {name!r}")
        path = Path(name)
        if path.anchor or ".." in path.parts or path.as_posix() != name:
            raise ProjectError(f"Invalid manifest path: {name}")
        if path.parts[:2] not in (("data", "raw"), ("data", "external")) or len(path.parts) < 3:
            raise ProjectError(f"Source path must be in raw or external: {name}")
        if not isinstance(entry, dict) or type(entry.get("bytes")) is not int:
            raise ProjectError(f"Invalid byte count for {name}")
        digest = entry.get("sha256")
        if entry["bytes"] < 1 or not isinstance(digest, str) or not re.fullmatch(
            r"[0-9a-f]{64}", digest
        ):
            raise ProjectError(f"Invalid size or SHA-256 for {name}")


def validate_report_settings(config: dict) -> None:
    """Kiem tra nhan uu tien va dong bo tuy chon doi chieu.

    Tham so:
        config: Cau hinh co duong dan dau ra da kiem tra.

    Tra ve:
        None.

    Ngoai le:
        ProjectError: Thieu nhan uu tien hoac thu muc doi chieu mau thuan.
    """
    report = config.get("doi_chieu")
    if not isinstance(report, dict):
        raise ProjectError("doi_chieu must be a mapping")
    labels = report.get("nhan_uu_tien")
    if not isinstance(labels, list) or not labels or any(
        not isinstance(label, str) or not label.strip() for label in labels
    ):
        raise ProjectError("doi_chieu.nhan_uu_tien must contain non-empty labels")

    output_dir = config["dau_ra"]["bang"]
    if "thu_muc" in report and Path(report["thu_muc"]) != Path(output_dir):
        raise ProjectError("doi_chieu.thu_muc must agree with dau_ra.bang")
    report["thu_muc"] = output_dir
    report["thi_truong"] = config["phan_tich"]["thi_truong"]


def load_config(config_path: str | Path = "cau_hinh.yaml") -> dict:
    """Doc YAML va xac minh cac muc cau hinh, duong dan, thu muc doi chieu.

    Tham so:
        config_path: Duong dan tep YAML.

    Tra ve:
        Dict ket qua.

    Ngoai le:
        ProjectError: Khong doc duoc YAML hoac quy tac khong dat rang buoc.
    """
    try:
        with Path(config_path).open(encoding="utf-8") as handle:
            config = yaml.safe_load(handle)
        validate_sections(config)
        validate_paths(config)
        validate_source_manifest(config.get("tep_nguon"))
        validate_report_settings(config)
        config.setdefault("dpi_bieu_do", DEFAULT_CHART_DPI)
        return config
    except (OSError, KeyError, TypeError, ValueError, ProjectError, yaml.YAMLError) as exc:
        raise ProjectError(
            f"{config_path}: invalid configuration ({exc})"
        ) from exc
