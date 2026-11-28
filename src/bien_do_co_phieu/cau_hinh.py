"""Load and validate project config using relative paths."""
from datetime import date
from pathlib import Path

import yaml

from .lop_co_so import ProjectError

REQUIRED_SECTIONS = ("gia", "mendeley", "api", "phan_tich", "dau_ra")
INTERIM_KEYS = {"tiep_nhan", "thong_tin_nap", "thong_tin_sach"}
OUTPUT_KEYS = INTERIM_KEYS | {"sach", "bang", "hinh", "tom_tat", "log"}


def validate_sections(config: object) -> None:
    """Validate top-level sections, column maps, and seed value.

    Tham so:
        config: Parsed YAML root object.
    Tra ve:
        None.
    Ngoai le:
        ValueError: If any required section, map, or seed is invalid.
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
    """Validate date window, analysis options, and API page size.

    Tham so:
        config: Configuration mapping with validated sections.
    Tra ve:
        None.
    Ngoai le:
        ValueError: If date window, analysis fields, or page size fail.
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
    thresholds = analysis.get("nguong_phien")
    if not isinstance(thresholds, list) or any(
        isinstance(x, bool) or not isinstance(x, int) or x <= 0
        for x in thresholds
    ):
        raise ValueError("nguong_phien must contain positive integers")
    page_size = config["api"]["kich_thuoc_trang"]
    if isinstance(page_size, bool) or not isinstance(page_size, int):
        raise ValueError("kich_thuoc_trang must be an integer")
    if not 1 <= page_size <= 100:
        raise ValueError("kich_thuoc_trang must be between 1 and 100")


def validate_paths(config: dict) -> None:
    """Validate all configured input and output relative paths.

    Tham so:
        config: Configuration mapping with validated sections.
    Tra ve:
        None.
    Ngoai le:
        ValueError: If a path is missing, rooted, or escapes its dir.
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
    """Read YAML config and validate sections and relative paths.

    Tham so:
        config_path: Path to the YAML configuration file.
    Tra ve:
        Validated configuration dictionary.
    Ngoai le:
        ProjectError: If file or paths violate config rules.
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