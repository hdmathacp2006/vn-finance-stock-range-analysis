"""Two-level descriptive range analysis and sensitivity checks."""
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import (
    ProjectError,
    compute_descriptive_stats,
    compute_level_one_stats,
    order_markets,
    validate_analysis_frame,
    validate_columns,
)
from .phan_tich_do_nhay import (
    build_signed_gap_row,
    compute_leave_one_out,
    compute_pooled_session_summary,
    compute_quarterly_summary,
    compute_sensitivity_comparison,
    empty_gap_rows as build_empty_gap_rows,
    parse_configured_dates,
)


class DescriptiveRangeAnalyzer:
    """Compute two-level descriptive range statistics and gap checks."""

    REQUIRED_CLEAN_COLS = (
        "ticker",
        "date",
        "market",
        "group",
        "subgroup",
        "range_pct",
    )
    GROUP_BOTH = "ca_hai"
    GROUP_ONE = "chi_mot"
    RESERVED_GROUP_COLS = frozenset(
        {
            "ticker",
            "range_pct",
            "median_pct",
            "so_phien",
            "so_ma",
            "q1_pct",
            "q3_pct",
        }
    )

    def __init__(self, config: dict) -> None:
        """Initialize the analyzer with a validated configuration map.

        Tham so:
            config: Validated configuration dictionary from YAML.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If required config sections are missing.
        """
        if not isinstance(config, dict) or "phan_tich" not in config:
            raise ProjectError(
                "DescriptiveRangeAnalyzer: missing 'phan_tich' config"
            )
        raw_seed = config.get("seed", 20262)
        if isinstance(raw_seed, bool) or not isinstance(raw_seed, int):
            raise ProjectError(
                "DescriptiveRangeAnalyzer: invalid 'seed' in config"
            )
        self.config = config
        self.analysis_cfg = config["phan_tich"]
        self.settings = self.analysis_cfg
        self.seed = int(raw_seed)

    @classmethod
    def from_config_path(
        cls, config_path: str | Path = "cau_hinh.yaml"
    ) -> "DescriptiveRangeAnalyzer":
        """Create an analyzer instance from a YAML configuration file.

        Tham so:
            config_path: Relative path to the YAML configuration file.
        Tra ve:
            Initialized analyzer instance.
        Ngoai le:
            ProjectError: If the configuration file is invalid.
        """
        return cls(load_config(config_path))

    @property
    def markets(self) -> list[str]:
        """Return a defensive copy of configured market codes.

        Tham so:
            None.
        Tra ve:
            Ordered list of market code strings.
        Ngoai le:
            None.
        """
        return list(self.analysis_cfg["thi_truong"])

    @property
    def thresholds(self) -> list[int]:
        """Return a defensive copy of minimum session thresholds.

        Tham so:
            None.
        Tra ve:
            List of positive integer session thresholds.
        Ngoai le:
            None.
        """
        return list(self.analysis_cfg["nguong_phien"])

    @property
    def market_labels(self) -> dict[str, str]:
        """Return a defensive copy of market display labels.

        Tham so:
            None.
        Tra ve:
            Dictionary mapping market codes to display labels.
        Ngoai le:
            None.
        """
        return dict(self.analysis_cfg["nhan_thi_truong"])

    def __repr__(self) -> str:
        """Return an unambiguous representation of the analyzer."""
        return (
            f"{type(self).__name__}("
            f"markets={self.markets!r}, "
            f"thresholds={self.thresholds!r})"
        )

    def __eq__(self, other: object) -> bool:
        """Compare two analyzers by their effective configuration."""
        if not isinstance(other, DescriptiveRangeAnalyzer):
            return NotImplemented
        return (
            self.analysis_cfg == other.analysis_cfg
            and self.seed == other.seed
        )

    @staticmethod
    def compute_descriptive_stats(values: pd.Series) -> dict[str, float]:
        """Compute NumPy descriptive statistics on a numeric series.

        Tham so:
            values: Numeric pandas Series to summarize.
        Tra ve:
            Dict with median_pct, q1_pct, q3_pct, and spread metrics.
        Ngoai le:
            ProjectError: If no finite numeric values are present.
        """
        return compute_descriptive_stats(values)

    @staticmethod
    def validate_ranges(df: pd.DataFrame, grouping: list[str]) -> None:
        """Validate grouping columns and non-negative finite ranges.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            grouping: Column names used for grouping.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If columns or `range_pct` values are invalid.
        """
        required = [*grouping, "range_pct"]
        validate_columns(df, required, "Analysis input")
        if df[required].isna().any().any():
            cols = df[required].columns[df[required].isna().any()]
            raise ProjectError(
                f"Analysis input: missing values in {list(cols)}"
            )
        ranges = df["range_pct"]
        if (
            not pd.api.types.is_numeric_dtype(ranges)
            or pd.api.types.is_bool_dtype(ranges)
            or pd.api.types.is_complex_dtype(ranges)
            or not (np.isfinite(ranges) & ranges.ge(0)).all()
        ):
            raise ProjectError("Analysis input: invalid range_pct")

    def validate_frame(
        self,
        df: pd.DataFrame,
        required_cols: Iterable[str],
        source_name: str,
    ) -> pd.DataFrame:
        """Validate schema, non-null columns, and numeric range_pct.

        Tham so:
            df: Input DataFrame to validate without mutating it.
            required_cols: Column names required for the operation.
            source_name: Context name included in error messages.
        Tra ve:
            Validated defensive copy of the input DataFrame.
        Ngoai le:
            ProjectError: If table is empty, missing, or non-numeric.
        """
        return validate_analysis_frame(df, required_cols, source_name)

    def ordered_markets(self, present: Iterable[str]) -> list[str]:
        """Order present market codes using configured priority order.

        Tham so:
            present: Iterable of market codes observed in the data.
        Tra ve:
            Ordered list of unique market codes.
        Ngoai le:
            None.
        """
        return order_markets(present, self.markets)

    def ticker_medians(
        self,
        df: pd.DataFrame,
        extra_cols: list[str] | None = None,
    ) -> pd.DataFrame:
        """Compute level-1 intraday range medians per stock ticker.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            extra_cols: Optional grouping columns alongside `ticker`.
        Tra ve:
            DataFrame with one row per ticker group and level-1 stats.
        Ngoai le:
            ProjectError: If required columns or values are invalid.
        """
        group_cols = list(dict.fromkeys([*(extra_cols or []), "ticker"]))
        req_cols = list(dict.fromkeys(["ticker", "range_pct", *group_cols]))
        valid = self.validate_frame(df, req_cols, "ticker_medians")
        rows: list[dict[str, object]] = []
        for keys, series in valid.groupby(group_cols, sort=True)["range_pct"]:
            key_vals = keys if isinstance(keys, tuple) else (keys,)
            rec: dict[str, object] = dict(zip(group_cols, key_vals))
            rec.update(compute_level_one_stats(series))
            rows.append(rec)
        return (
            pd.DataFrame(rows)
            .sort_values(group_cols)
            .reset_index(drop=True)
        )

    def per_ticker(self, df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        """Compute per-ticker median range and session count per group.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            by: Unique grouping columns excluding `ticker` and stats.
        Tra ve:
            Table with keys, `ticker`, `median_pct`, and `so_phien`.
        Ngoai le:
            ProjectError: If grouping columns or ranges are invalid.
        """
        if (
            not isinstance(by, list)
            or not by
            or any(not isinstance(c, str) or not c.strip() for c in by)
            or len(set(by)) != len(by)
            or self.RESERVED_GROUP_COLS.intersection(by)
        ):
            raise ProjectError("Analysis input: invalid grouping columns")
        self.validate_frame(df, [*by, "ticker", "range_pct"], "per_ticker")
        self.validate_ranges(df, [*by, "ticker"])
        cols = [*by, "ticker", "median_pct", "so_phien"]
        return self.ticker_medians(df, extra_cols=by)[cols]

    @staticmethod
    def summarize_tickers(
        tickers: pd.DataFrame, by: list[str]
    ) -> pd.DataFrame:
        """Aggregate equal-weight group medians and quartiles by ticker.

        Tham so:
            tickers: Per-ticker summary table from `per_ticker`.
            by: Grouping column names retained in the output.
        Tra ve:
            DataFrame with `so_ma`, `so_phien`, `median_pct`, `q1_pct`.
        Ngoai le:
            ProjectError: If any group has no valid median values.
        """
        rows: list[dict[str, object]] = []
        for keys, sub in tickers.groupby(by, sort=True):
            key_vals = (
                keys
                if isinstance(keys, tuple) and len(by) > 1
                else (keys[0] if isinstance(keys, tuple) else keys,)
            )
            stats = compute_descriptive_stats(sub["median_pct"])
            rec: dict[str, object] = dict(zip(by, key_vals))
            rec.update(
                {
                    "so_ma": int(len(sub)),
                    "so_phien": int(sub["so_phien"].sum()),
                    **stats,
                }
            )
            rows.append(rec)
        return pd.DataFrame(rows).sort_values(by).reset_index(drop=True)

    def summarize(self, df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        """Summarize two-level descriptive statistics by specified cols.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            by: Non-empty list of grouping column names.
        Tra ve:
            Summary DataFrame with one row per group and stats cols.
        Ngoai le:
            ProjectError: If `by` is empty or columns are invalid.
        """
        if (
            not isinstance(by, list)
            or not by
            or any(not isinstance(c, str) or not c.strip() for c in by)
        ):
            raise ProjectError(
                "tong_hop: `theo` must be a non-empty list of strings"
            )
        req_cols = list(dict.fromkeys(["ticker", "range_pct", *by]))
        valid = self.validate_frame(df, req_cols, "tong_hop")
        return self.summarize_tickers(self.per_ticker(valid, by), by)

    def build_gap_row(
        self,
        market: str,
        sub: pd.DataFrame,
        keep_incomplete: bool = False,
        extra: dict[str, object] | None = None,
    ) -> dict[str, object] | None:
        """Build a signed gap dictionary from a group-indexed table.

        Tham so:
            market: Exchange code string.
            sub: Summary DataFrame indexed by `group`.
            keep_incomplete: Keep rows missing one group as NaN.
            extra: Optional extra metadata fields inserted after label.
        Tra ve:
            Dictionary of group counts and signed gap, or None.
        Ngoai le:
            None.
        """
        return build_signed_gap_row(
            self, market, sub, keep_incomplete=keep_incomplete, extra=extra
        )

    def pivot_market_gaps(
        self, summary: pd.DataFrame, keep_incomplete: bool = False
    ) -> pd.DataFrame:
        """Pivot `(market, group)` summary into signed gap rows.

        Tham so:
            summary: Summarized DataFrame with `market` and `group`.
            keep_incomplete: Keep markets missing one group as NaN.
        Tra ve:
            DataFrame of market medians and signed gaps.
        Ngoai le:
            None.
        """
        rows: list[dict[str, object]] = []
        for market in self.ordered_markets(summary["market"].unique()):
            sub = summary[summary["market"] == market].set_index("group")
            rec = self.build_gap_row(
                market, sub, keep_incomplete=keep_incomplete
            )
            if rec is not None:
                rows.append(rec)
        return pd.DataFrame(rows)

    def market_gaps(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute signed and absolute group gaps for each market.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame of two-level medians and gaps per market.
        Ngoai le:
            ProjectError: If no market contains both comparison groups.
        """
        summary = self.summarize(df, ["market", "group"])
        gaps = self.pivot_market_gaps(summary, keep_incomplete=False)
        if gaps.empty:
            raise ProjectError(
                "market_gaps: no market contains both ca_hai and chi_mot"
            )
        return gaps

    def largest_gap_market(self, df: pd.DataFrame) -> str:
        """Identify the market with the largest absolute group gap.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Market code string with maximum absolute gap.
        Ngoai le:
            ProjectError: If market gaps cannot be computed.
        """
        gaps = self.market_gaps(df)
        idx = int(gaps["chenh_tuyet_doi_dpt"].idxmax())
        return str(gaps.loc[idx, "market"])

    def pooled_session_summary(self, valid: pd.DataFrame) -> pd.DataFrame:
        """Compute direct session-pooled medians by `(market, group)`.

        Tham so:
            valid: Validated session-level stock DataFrame.
        Tra ve:
            DataFrame of pooled session statistics per market/group.
        Ngoai le:
            ProjectError: If numeric statistics fail to compute.
        """
        return compute_pooled_session_summary(self, valid)

    def empty_gap_rows(
        self, markets: list[str], method_label: str
    ) -> pd.DataFrame:
        """Create NaN placeholder gap rows for markets without data.

        Tham so:
            markets: List of market codes lacking data.
            method_label: Sensitivity method identifier string.
        Tra ve:
            DataFrame of placeholder rows filled with NaN gaps.
        Ngoai le:
            None.
        """
        return build_empty_gap_rows(self, markets, method_label)

    def sensitivity_comparison(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compare market gaps across weighting and session thresholds.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame comparing baseline, pooled, and filtered gaps.
        Ngoai le:
            ProjectError: If input data fails validation.
        """
        return compute_sensitivity_comparison(self, df)

    def parse_dates(self, series: pd.Series, source_name: str) -> pd.Series:
        """Parse date strings using configured format with validation.

        Tham so:
            series: Pandas Series of dates or date strings.
            source_name: Context label included in error messages.
        Tra ve:
            Parsed datetime Series.
        Ngoai le:
            ProjectError: If any non-null date fails parsing.
        """
        return parse_configured_dates(self, series, source_name)

    def quarterly_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute quarterly two-level medians and gaps by market.

        Tham so:
            df: Cleaned session-level stock DataFrame with `date`.
        Tra ve:
            DataFrame of quarterly group medians and gaps per market.
        Ngoai le:
            ProjectError: If required columns or dates are invalid.
        """
        return compute_quarterly_summary(self, df)

    def leave_one_out(
        self, df: pd.DataFrame, market: str | None = None
    ) -> pd.DataFrame:
        """Assess sensitivity of a market gap when dropping each ticker.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            market: Target market code; defaults to largest-gap market.
        Tra ve:
            DataFrame showing gap shift when each ticker is omitted.
        Ngoai le:
            ProjectError: If market is missing or lacks both groups.
        """
        return compute_leave_one_out(self, df, market=market)
