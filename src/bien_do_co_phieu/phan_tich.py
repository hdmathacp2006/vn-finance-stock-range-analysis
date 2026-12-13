"""Two-level range analysis, sensitivity, quarterly, and LOO checks."""
from pathlib import Path

import numpy as np
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import ProjectError, order_markets, validate_columns

MARKET_GROUP = ["market", "group"]
FINANCE_GROUPS = ["ca_hai", "chi_mot"]
RESERVED_COLS = frozenset(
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


class RangeAnalyzer:
    """Compute descriptive range stats, gaps, and sensitivity tables.

    Tham so:
        config: Analysis rules, market order and thresholds.
    Tra ve:
        RangeAnalyzer instance.
    Ngoai le:
        KeyError: Missing analysis setting.
    """

    def __init__(self, config: dict) -> None:
        """Store validated analysis settings and random seed.

        Tham so:
            config: Validated configuration mapping with `phan_tich`.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `phan_tich` or `seed` is invalid.
        """
        if not isinstance(config, dict) or "phan_tich" not in config:
            raise ProjectError("RangeAnalyzer: missing 'phan_tich' config")
        raw_seed = config.get("seed", 20262)
        if isinstance(raw_seed, bool) or not isinstance(raw_seed, int):
            raise ProjectError("RangeAnalyzer: invalid 'seed' in config")
        self.config = config
        self.settings = config["phan_tich"]
        self.seed = int(raw_seed)

    @classmethod
    def from_config_path(
        cls, config_path: str | Path = "cau_hinh.yaml"
    ) -> "RangeAnalyzer":
        """Create a RangeAnalyzer instance from a YAML config file.

        Tham so:
            config_path: Relative path to the YAML configuration file.
        Tra ve:
            Initialized RangeAnalyzer instance.
        Ngoai le:
            ProjectError: If the configuration file is invalid.
        """
        return cls(load_config(config_path))

    @property
    def markets(self) -> list[str]:
        """Return a defensive copy of configured exchange codes.

        Tham so:
            None.
        Tra ve:
            Ordered list of market code strings.
        Ngoai le:
            None.
        """
        return list(self.settings["thi_truong"])

    @property
    def thresholds(self) -> list[int]:
        """Return a defensive copy of minimum session thresholds.

        Tham so:
            None.
        Tra ve:
            List of positive integer session cutoffs.
        Ngoai le:
            None.
        """
        return list(self.settings["nguong_phien"])

    @property
    def market_labels(self) -> dict[str, str]:
        """Return a defensive copy of exchange display labels.

        Tham so:
            None.
        Tra ve:
            Dictionary mapping market codes to display labels.
        Ngoai le:
            None.
        """
        return dict(self.settings["nhan_thi_truong"])

    def __repr__(self) -> str:
        """Return an unambiguous string representation."""
        return (
            f"{type(self).__name__}(markets={self.markets!r}, "
            f"thresholds={self.thresholds!r})"
        )

    def __eq__(self, other: object) -> bool:
        """Compare two analyzers by settings and seed."""
        if not isinstance(other, RangeAnalyzer):
            return NotImplemented
        return self.settings == other.settings and self.seed == other.seed

    @staticmethod
    def validate_ranges(df: pd.DataFrame, grouping: list[str]) -> None:
        """Validate grouping columns and finite non-negative ranges.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            grouping: Grouping column names required for aggregation.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If schema, missing values, or range fail.
        """
        required = [*grouping, "range_pct"]
        validate_columns(df, required, "Analysis input")
        missing = df[required].isna().any()
        if missing.any():
            cols = missing.index[missing].tolist()
            raise ProjectError(f"Analysis input: missing values in {cols}")
        blank_cols = [
            col
            for col in grouping
            if (
                pd.api.types.is_string_dtype(df[col])
                or df[col].dtype == object
            )
            and bool(df[col].astype(str).str.strip().eq("").any())
        ]
        if blank_cols:
            raise ProjectError(
                f"Analysis input: missing values in {blank_cols}"
            )
        ranges = df["range_pct"]
        if (
            not pd.api.types.is_numeric_dtype(ranges)
            or pd.api.types.is_bool_dtype(ranges)
            or pd.api.types.is_complex_dtype(ranges)
            or not (np.isfinite(ranges) & ranges.ge(0)).all()
        ):
            raise ProjectError("Analysis input: invalid range_pct")

    def per_ticker(self, df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        """Compute level-1 session median and count per ticker.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            by: Unique grouping columns excluding reserved names.
        Tra ve:
            DataFrame with group keys, `ticker`, `median_pct`,
            and `so_phien`.
        Ngoai le:
            ProjectError: If grouping columns or ranges are invalid.
        """
        if (
            not isinstance(by, list)
            or not by
            or any(not isinstance(col, str) or not col.strip() for col in by)
            or len(set(by)) != len(by)
            or RESERVED_COLS.intersection(by)
        ):
            raise ProjectError("Analysis input: invalid grouping columns")
        keys = [*by, "ticker"]
        # Avoid copying df.attrs metadata during groupby aggregation.
        sessions = pd.DataFrame(df, copy=False)
        self.validate_ranges(sessions, keys)
        return sessions.groupby(keys, as_index=False, observed=True).agg(
            median_pct=("range_pct", "median"),
            so_phien=("range_pct", "size"),
        )

    @staticmethod
    def summarize_tickers(
        tickers: pd.DataFrame, by: list[str]
    ) -> pd.DataFrame:
        """Aggregate equal-weight group medians and quartiles.

        Tham so:
            tickers: Per-ticker summary table from `per_ticker`.
            by: Grouping columns retained in the output table.
        Tra ve:
            Table with `so_ma`, `so_phien`, `median_pct`, `q1_pct`,
            and `q3_pct`.
        Ngoai le:
            None.
        """
        groups = tickers.groupby(by, as_index=False, observed=True)
        return groups.agg(
            so_ma=("ticker", "size"),
            so_phien=("so_phien", "sum"),
            median_pct=("median_pct", "median"),
            q1_pct=("median_pct", lambda values: values.quantile(0.25)),
            q3_pct=("median_pct", lambda values: values.quantile(0.75)),
        )

    def summarize(self, df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        """Summarize two-level descriptive stats by specified columns.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            by: Unique non-empty list of grouping column names.
        Tra ve:
            Group-level summary DataFrame.
        Ngoai le:
            ProjectError: If grouping columns or input data are invalid.
        """
        return self.summarize_tickers(self.per_ticker(df, by), by)

    def group_levels(self, df: pd.DataFrame) -> pd.DataFrame:
        """Summarize both finance groups across each exchange.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Summary DataFrame grouped by `market` and `group`.
        Ngoai le:
            ProjectError: If invalid group labels or missing cols exist.
        """
        levels = self.summarize(df, MARKET_GROUP)
        if not levels["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("Analysis input: invalid group label")
        return levels

    @staticmethod
    def differences(levels: pd.DataFrame) -> pd.DataFrame:
        """Compute signed group gap `ca_hai - chi_mot` per market.

        Tham so:
            levels: Market-group summary table with `median_pct`.
        Tra ve:
            Wide table with `market`, `ca_hai`, `chi_mot`, `chenh_dpt`.
        Ngoai le:
            None.
        """
        wide = levels.pivot(
            index="market", columns="group", values="median_pct"
        ).reindex(columns=FINANCE_GROUPS)
        wide.columns.name = None
        wide["chenh_dpt"] = wide["ca_hai"] - wide["chi_mot"]
        return wide.reset_index()

    def answer(self, df: pd.DataFrame) -> dict[str, object]:
        """Compute signed market gaps and find largest absolute gap.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            JSON-safe dictionary answering the research question.
        Ngoai le:
            ProjectError: If no market has both comparison groups.
        """
        gaps = self.differences(self.group_levels(df))
        valid = gaps.dropna(subset=["chenh_dpt"])
        if valid.empty:
            raise ProjectError("Analysis input: no market has both groups")
        gaps_by_market = valid.set_index("market")["chenh_dpt"]
        largest = gaps_by_market.abs().max()
        tied = np.isclose(gaps_by_market.abs(), largest, rtol=0, atol=1e-12)
        labels = self.market_labels
        answers: dict[str, object] = {
            f"chenh_dpt_{market.lower()}": float(gap)
            for market, gap in gaps_by_market.items()
        }
        answers["san_chenh_lon_nhat"] = ", ".join(
            labels.get(market, market)
            for market in gaps_by_market[tied].index
        )
        answers["do_lon_chenh_dpt"] = float(largest)
        return answers

    def largest_gap_market(self, df: pd.DataFrame) -> str:
        """Return the market code with the largest absolute group gap.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Exchange code string with maximum absolute gap.
        Ngoai le:
            ProjectError: If no market contains both comparison groups.
        """
        gaps = self.differences(self.group_levels(df))
        valid = gaps.dropna(subset=["chenh_dpt"])
        if valid.empty:
            raise ProjectError("Analysis input: no market has both groups")
        ordered = order_markets(valid["market"], self.markets)
        valid_idx = valid.set_index("market").loc[ordered]
        return str(valid_idx["chenh_dpt"].abs().idxmax())

    def sensitivity(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compare ticker-equal, pooled-session, and cutoff gaps.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Sensitivity table across weighting and session cutoffs.
        Ngoai le:
            ProjectError: If range values or group labels are invalid.
        """
        sessions = pd.DataFrame(df, copy=False)
        tickers = self.per_ticker(sessions, MARKET_GROUP)
        if not tickers["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("Analysis input: invalid group label")
        base = self.differences(self.summarize_tickers(tickers, MARKET_GROUP))
        groups = sessions.groupby(MARKET_GROUP, observed=True, as_index=False)
        pooled = groups.agg(median_pct=("range_pct", "median"))
        scenarios = [
            base.assign(kich_ban="theo_ma", nguong_phien=0),
            self.differences(pooled).assign(
                kich_ban="gop_phien", nguong_phien=0
            ),
        ]
        for cutoff in self.thresholds:
            eligible = tickers.loc[tickers["so_phien"].ge(cutoff)]
            levels = self.summarize_tickers(eligible, MARKET_GROUP)
            gaps = self.differences(levels).set_index("market")
            gaps = gaps.reindex(base["market"]).reset_index()
            scenarios.append(
                gaps.assign(kich_ban="nguong_phien", nguong_phien=cutoff)
            )
        return pd.concat(scenarios, ignore_index=True)

    def quarterly_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute quarterly two-level medians and signed gaps.

        Tham so:
            df: Cleaned session-level stock DataFrame with `date`.
        Tra ve:
            DataFrame of quarterly group medians and signed gaps.
        Ngoai le:
            ProjectError: If `date` or required columns are invalid.
        """
        sessions = pd.DataFrame(df, copy=False)
        self.validate_ranges(sessions, ["date", "market", "group", "ticker"])
        if not sessions["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("Analysis input: invalid group label")
        dates = pd.to_datetime(sessions["date"], format="ISO8601", errors="coerce")
        if bool(dates.isna().any()):
            raise ProjectError("quarterly_summary: invalid date values")
        with_q = sessions.assign(
            quarter=dates.dt.to_period("Q").astype(str)
        )
        levels = self.summarize(with_q, ["quarter", "market", "group"])
        labels = self.market_labels
        rows: list[dict[str, object]] = []
        for quarter in sorted(levels["quarter"].unique()):
            q_df = levels[levels["quarter"] == quarter]
            for market in order_markets(q_df["market"], self.markets):
                sub = q_df[q_df["market"] == market].set_index("group")
                has_b = "ca_hai" in sub.index
                has_o = "chi_mot" in sub.index
                b_med = (
                    float(sub.loc["ca_hai", "median_pct"])
                    if has_b
                    else np.nan
                )
                o_med = (
                    float(sub.loc["chi_mot", "median_pct"])
                    if has_o
                    else np.nan
                )
                rows.append(
                    {
                        "quarter": quarter,
                        "market": market,
                        "nhan_san": labels.get(market, market),
                        "ca_hai": b_med,
                        "chi_mot": o_med,
                        "chenh_dpt": b_med - o_med,
                        "so_ma_ca_hai": (
                            int(sub.loc["ca_hai", "so_ma"]) if has_b else 0
                        ),
                        "so_ma_chi_mot": (
                            int(sub.loc["chi_mot", "so_ma"]) if has_o else 0
                        ),
                    }
                )
        return pd.DataFrame(rows)

    def leave_one_out(
        self, df: pd.DataFrame, market: str | None = None
    ) -> pd.DataFrame:
        """Assess gap stability when omitting one ticker at a time.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            market: Optional target market; defaults to largest gap.
        Tra ve:
            DataFrame showing new gap and shift after dropping ticker.
        Ngoai le:
            ProjectError: If target market lacks both comparison groups.
        """
        sessions = pd.DataFrame(df, copy=False)
        target = market if market is not None else self.largest_gap_market(df)
        sub_df = sessions[sessions["market"] == target]
        if sub_df.empty:
            raise ProjectError(
                f"leave_one_out: no rows for market {target!r}"
            )
        base_gaps = self.differences(self.group_levels(sub_df)).dropna(
            subset=["chenh_dpt"]
        )
        if base_gaps.empty:
            raise ProjectError(
                f"leave_one_out: market {target!r} lacks both groups"
            )
        base_gap = float(base_gaps["chenh_dpt"].iloc[0])
        label = self.market_labels.get(target, target)
        tickers = self.per_ticker(sub_df, MARKET_GROUP)
        rows = [
            self.leave_one_out_row(sub_df, target, label, base_gap, row)
            for _, row in tickers.iterrows()
        ]
        out = pd.DataFrame(rows)
        out["_abs"] = out["thay_doi_dpt"].abs()
        out = out.sort_values(
            ["_abs", "ticker"], ascending=[False, True], na_position="last"
        )
        return out.drop(columns=["_abs"]).reset_index(drop=True)

    def leave_one_out_row(
        self,
        sub_df: pd.DataFrame,
        market: str,
        label: str,
        base_gap: float,
        ticker_row: pd.Series,
    ) -> dict[str, object]:
        """Compute one leave-one-out sensitivity row.

        Tham so:
            sub_df: Cleaned sessions filtered to `market`.
            market: Exchange code string.
            label: Exchange display label string.
            base_gap: Baseline signed gap of `market`.
            ticker_row: Single ticker summary row to omit.
        Tra ve:
            Dictionary describing gap change when omitting ticker.
        Ngoai le:
            None.
        """
        ticker = str(ticker_row["ticker"])
        remain = sub_df[sub_df["ticker"] != ticker]
        new_gap = np.nan
        shift = np.nan
        same_sign = False
        if not remain.empty:
            levels = self.summarize(remain, MARKET_GROUP)
            if set(FINANCE_GROUPS).issubset(levels["group"]):
                new_gap = float(self.differences(levels)["chenh_dpt"].iloc[0])
                shift = new_gap - base_gap
                same_sign = (new_gap * base_gap > 0) or (
                    new_gap == 0.0 and base_gap == 0.0
                )
        return {
            "market": market,
            "nhan_san": label,
            "ticker": ticker,
            "group": str(ticker_row["group"]),
            "median_ma_pct": float(ticker_row["median_pct"]),
            "so_phien": int(ticker_row["so_phien"]),
            "chenh_goc_dpt": base_gap,
            "chenh_moi_dpt": new_gap,
            "thay_doi_dpt": shift,
            "giu_nguyen_dau": bool(same_sign),
        }


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tong hop so lieu theo cac cot duoc chi dinh.

    Tham so:
        df: bang du lieu da lam sach.
        theo: danh sach ten cot dung de nhom.
    Tra ve:
        Bang moi, moi dong la mot nhom, kem cac cot thong ke mo ta.
    Ngoai le:
        ProjectError: khi thieu cot trong `theo` hoac du lieu loi.
    """
    return RangeAnalyzer(load_config()).summarize(df, theo)


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tra loi cau hoi nghien cuu tu trung vi tinh qua hai cap.

    Tham so:
        df: bang du lieu da lam sach.
    Tra ve:
        Tu dien chi so tra loi cau hoi phan tich.
    Ngoai le:
        ProjectError: khi du lieu khong du de so sanh.
    """
    return RangeAnalyzer(load_config()).answer(df)
