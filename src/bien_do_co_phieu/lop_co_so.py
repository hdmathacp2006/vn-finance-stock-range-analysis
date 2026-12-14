"""Shared base types, exceptions, and audit logging utilities."""
import hashlib
import json
from abc import ABC, abstractmethod
from collections.abc import Iterable
from operator import index
from pathlib import Path

import pandas as pd


class ProjectError(Exception):
    """Domain error for invalid data, config, or analysis state.

    Tham so:
        args: Error message and context.
    Tra ve:
        ProjectError instance.
    Ngoai le:
        None.
    """


class DataSource(ABC):
    """Abstract interface for raw data source readers.

    Tham so:
        None.
    Tra ve:
        DataSource instance.
    Ngoai le:
        TypeError: Cannot instantiate the abstract reader.
    """

    @abstractmethod
    def read(self, file_path: Path) -> pd.DataFrame:
        """Read input data into a DataFrame without writing files.

        Tham so:
            file_path: Path to the input file or directory.
        Tra ve:
            Parsed DataFrame with standardized column names.
        Ngoai le:
            ProjectError: If file, schema, or values are invalid.
        """


class CleaningLog:
    """Track ordered milestones and the four defect counters.

    Tham so:
        None.
    Tra ve:
        CleaningLog instance.
    Ngoai le:
        None.
    """

    def __init__(self) -> None:
        """Initialize empty step counts and four defect counters.

        Tham so:
            None.
        Tra ve:
            None.
        Ngoai le:
            None.
        """
        self._steps: dict[str, int] = {}
        self._defects: dict[str, int] = dict(
            gia_tri_thieu=0,
            ban_ghi_trung=0,
            kieu_sai=0,
            danh_muc_chuan_hoa=0,
        )

    @staticmethod
    def parse_non_negative(count: int, label: str) -> int:
        """Validate and convert a counter value to a non-negative int.

        Tham so:
            count: Raw numeric count to validate.
            label: Context label used in error messages.
        Tra ve:
            Validated non-negative integer.
        Ngoai le:
            ProjectError: If `count` is a bool, non-integer, or < 0.
        """
        if isinstance(count, bool):
            raise ProjectError(f"CleaningLog: boolean count at {label!r}")
        try:
            value = index(count)
        except TypeError as exc:
            raise ProjectError(
                f"CleaningLog: invalid count at {label!r}"
            ) from exc
        if value < 0:
            raise ProjectError(
                f"CleaningLog: negative count at {label!r}: {value}"
            )
        return value

    @property
    def steps(self) -> dict[str, int]:
        """Return a defensive copy of recorded pipeline milestones.

        Tham so:
            None.
        Tra ve:
            Dictionary mapping milestone names to row counts.
        Ngoai le:
            None.
        """
        return self._steps.copy()

    @property
    def stats(self) -> dict[str, int]:
        """Return a defensive copy of the four defect counters.

        Tham so:
            None.
        Tra ve:
            Dictionary mapping defect keys to integer counts.
        Ngoai le:
            None.
        """
        return self._defects.copy()

    def record_defect(self, category: str, count: int) -> None:
        """Accumulate processed items into a declared defect counter.

        Tham so:
            category: Declared defect counter key.
            count: Non-negative count of cells, rows, or symbols.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `category` is unknown or `count` invalid.
        """
        if category not in self._defects:
            raise ProjectError(
                f"CleaningLog: unknown defect category {category!r}"
            )
        self._defects[category] += self.parse_non_negative(count, category)

    def record_step(self, step_name: str, count: int) -> None:
        """Record a non-negative count at a named pipeline milestone.

        Tham so:
            step_name: Milestone identifier.
            count: Non-negative integer count at the milestone.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `count` is invalid or negative.
        """
        self._steps[step_name] = self.parse_non_negative(count, step_name)

    def __len__(self) -> int:
        """Return the number of recorded pipeline milestones."""
        return len(self._steps)

    def __repr__(self) -> str:
        """Return an unambiguous string representation of the log."""
        return f"{type(self).__name__}({len(self)} steps, {self.stats!r})"


def validate_columns(
    df: pd.DataFrame,
    required_cols: Iterable[str],
    source_name: str,
) -> None:
    """Verify that a DataFrame is non-empty and has required columns.

    Tham so:
        df: DataFrame to validate.
        required_cols: Iterable of required column names.
        source_name: Source label included in error messages.
    Tra ve:
        None.
    Ngoai le:
        ProjectError: If columns are missing or DataFrame is empty.
    """
    missing = set(required_cols).difference(df.columns)
    if missing:
        cols = ", ".join(sorted(missing))
        raise ProjectError(f"{source_name}: missing columns {cols}")
    if df.empty:
        raise ProjectError(f"{source_name}: empty table")


def order_markets(
    present: Iterable[str], configured: Iterable[str]
) -> list[str]:
    """Order observed market codes using configured priority order.

    Tham so:
        present: Iterable of market codes observed in the data.
        configured: Ordered iterable of preferred market codes.
    Tra ve:
        Ordered list of unique market codes.
    Ngoai le:
        None.
    """
    present_set = {str(m) for m in present}
    ordered = [str(m) for m in configured if str(m) in present_set]
    extras = sorted(present_set - set(ordered))
    return ordered + extras


def read_json_mapping(path: Path) -> dict:
    """Read a JSON object mapping if present, else return empty dict.

    Tham so:
        path: Path to the JSON file.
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
        raise ProjectError(f"{path}: failed to read JSON ({exc})") from exc
    if not isinstance(data, dict):
        raise ProjectError(f"{path}: JSON root must be an object")
    return data


def write_json_mapping(path: Path, payload: dict) -> None:
    """Write a dictionary to UTF-8 JSON with two-space indentation.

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
        raise ProjectError(f"{path}: failed to write JSON ({exc})") from exc


def file_hash(path: Path) -> str:
    """Return a SHA-256 digest without loading the price archive into memory.

    Tham so:
        path: Input file.
    Tra ve:
        Lowercase hexadecimal digest.
    Ngoai le:
        OSError: Cannot open input.
    """
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rules_hash(config: dict) -> str:
    """Identify only settings that affect the shared clean sample.

    Tham so:
        config: Validated pipeline settings.
    Tra ve:
        Stable SHA-256 digest.
    Ngoai le:
        KeyError: Missing configuration section.
    """
    rules = {key: config[key] for key in ("gia", "mendeley", "api")}
    rules["phan_tich"] = {
        key: value
        for key, value in config["phan_tich"].items()
        if key not in {"nguong_phien", "ridge_alpha", "nhan_thi_truong"}
    }
    return hashlib.sha256(json.dumps(rules, sort_keys=True).encode()).hexdigest()


def input_hashes(config: dict) -> dict[str, str]:
    """Record all sources read by DataLoader.

    Tham so:
        config: Validated pipeline settings.
    Tra ve:
        Relative file names and SHA-256 digests.
    Ngoai le:
        OSError: Cannot read an input.
    """
    files = [Path(config[key]["duong_dan"]) for key in ("gia", "mendeley")]
    files.append(Path(config["api"]["doi_chieu"]))
    files.extend(sorted(Path(config["api"]["duong_dan"]).glob("page-*.json")))
    return {path.as_posix(): file_hash(path) for path in files}
