"""Shared base types, exceptions, and audit logging utilities."""
from abc import ABC, abstractmethod
from collections.abc import Iterable
from pathlib import Path

import pandas as pd


class ProjectError(Exception):
    """Domain error for invalid data, config, or analysis state."""


class DataSource(ABC):
    """Abstract interface for raw data source readers."""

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
    """Track ordered milestones and the four defect counters."""

    def __init__(self) -> None:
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
            value = int(count)
        except (TypeError, ValueError) as exc:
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


def validate_non_all_null(
    df: pd.DataFrame,
    cols: Iterable[str],
    source_name: str,
) -> None:
    """Verify that none of the specified columns are entirely missing.

    Tham so:
        df: Non-empty DataFrame to inspect.
        cols: Column names to check for all-missing values.
        source_name: Source label included in error messages.
    Tra ve:
        None.
    Ngoai le:
        ProjectError: If any column is absent or entirely missing.
    """
    for col in cols:
        if col not in df.columns:
            raise ProjectError(f"{source_name}: missing column {col!r}")
        series = df[col]
        is_missing = series.isna()
        if pd.api.types.is_string_dtype(series) or series.dtype == object:
            blank = series.astype("string").str.strip().eq("").fillna(True)
            is_missing = is_missing | blank
        if bool(is_missing.all()):
            raise ProjectError(
                f"{source_name}: column {col!r} is entirely missing"
            )


def validate_numeric_series(
    df: pd.DataFrame,
    col: str,
    source_name: str,
) -> pd.Series:
    """Validate and convert a column to finite numeric values.

    Tham so:
        df: DataFrame containing the target column.
        col: Column name to convert to numeric dtype.
        source_name: Source label included in error messages.
    Tra ve:
        Numeric pandas Series converted from `df[col]`.
    Ngoai le:
        ProjectError: If column is missing, all-null, or non-numeric.
    """
    validate_non_all_null(df, [col], source_name)
    raw = df[col]
    numeric = pd.to_numeric(raw, errors="coerce")
    if bool(numeric.isna().all()):
        raise ProjectError(
            f"{source_name}: column {col!r} has no valid numbers"
        )
    bad_mask = raw.notna() & numeric.isna()
    if bool(bad_mask.any()):
        raise ProjectError(
            f"{source_name}: non-numeric values in column {col!r}"
        )
    return numeric
