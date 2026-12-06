"""Descriptive range analysis across financial stock groups."""
from collections.abc import Iterable, Sequence
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression, LogisticRegression, Ridge
from sklearn.model_selection import (
    KFold,
    StratifiedKFold,
    cross_val_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .cau_hinh import load_config
from .lop_co_so import (
    ProjectError,
    validate_columns,
    validate_non_all_null,
    validate_numeric_series,
)


class RangeAnalyzer:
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
            raise ProjectError("RangeAnalyzer: missing 'phan_tich' config")
        if "seed" not in config:
            raise ProjectError("RangeAnalyzer: missing 'seed' in config")
        self.config = config
        self.analysis_cfg = config["phan_tich"]
        self.seed = int(config["seed"])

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
        if not isinstance(other, RangeAnalyzer):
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
            Dictionary with median, Q1, Q3, IQR, mean, std, min, max.
        Ngoai le:
            ProjectError: If no finite numeric values are present.
        """
        arr = (
            pd.to_numeric(values, errors="coerce")
            .dropna()
            .to_numpy(dtype=float)
        )
        if len(arr) == 0:
            raise ProjectError(
                "compute_descriptive_stats: no valid numeric values"
            )
        q1 = float(np.percentile(arr, 25))
        q3 = float(np.percentile(arr, 75))
        std = float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0
        return {
            "trung_vi": float(np.median(arr)),
            "q1": q1,
            "q3": q3,
            "iqr": q3 - q1,
            "trung_binh": float(np.mean(arr)),
            "do_lech_chuan": std,
            "nho_nhat": float(np.min(arr)),
            "lon_nhat": float(np.max(arr)),
        }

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
        if not isinstance(df, pd.DataFrame):
            raise ProjectError(f"{source_name}: expected a DataFrame")
        req_list = list(dict.fromkeys(required_cols))
        validate_columns(df, req_list, source_name)
        validate_non_all_null(df, req_list, source_name)
        out = df.copy()
        if "range_pct" in req_list:
            out["range_pct"] = validate_numeric_series(
                out, "range_pct", source_name
            )
            out = out.dropna(subset=["range_pct"])
            if out.empty:
                raise ProjectError(f"{source_name}: no valid range_pct rows")
        return out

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
            key_vals = (
                keys
                if isinstance(keys, tuple) and len(group_cols) > 1
                else (keys[0] if isinstance(keys, tuple) else keys,)
            )
            arr = series.to_numpy(dtype=float)
            q1 = float(np.percentile(arr, 25))
            q3 = float(np.percentile(arr, 75))
            record: dict[str, object] = dict(zip(group_cols, key_vals))
            record.update(
                {
                    "so_phien": int(len(arr)),
                    "trung_vi_ma": float(np.median(arr)),
                    "q1_ma": q1,
                    "q3_ma": q3,
                    "iqr_ma": q3 - q1,
                }
            )
            rows.append(record)
        return pd.DataFrame(rows).sort_values(group_cols).reset_index(
            drop=True
        )

    def summarize(self, df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
        """Summarize two-level descriptive statistics by specified cols.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            theo: Non-empty list of grouping column names.
        Tra ve:
            Summary DataFrame with one row per group and stats cols.
        Ngoai le:
            ProjectError: If `theo` is empty or columns are invalid.
        """
        if (
            not isinstance(theo, list)
            or not theo
            or any(not isinstance(c, str) or not c.strip() for c in theo)
        ):
            raise ProjectError(
                "tong_hop: `theo` must be a non-empty list of strings"
            )
        req_cols = list(dict.fromkeys(["ticker", "range_pct", *theo]))
        valid = self.validate_frame(df, req_cols, "tong_hop")
        per_ticker = self.ticker_medians(valid, extra_cols=theo)
        rows: list[dict[str, object]] = []
        for keys, sub in per_ticker.groupby(theo, sort=True):
            key_vals = (
                keys
                if isinstance(keys, tuple) and len(theo) > 1
                else (keys[0] if isinstance(keys, tuple) else keys,)
            )
            stats = self.compute_descriptive_stats(sub["trung_vi_ma"])
            record: dict[str, object] = dict(zip(theo, key_vals))
            record.update(
                {
                    "so_ma": int(len(sub)),
                    "so_phien": int(sub["so_phien"].sum()),
                    **stats,
                }
            )
            rows.append(record)
        return pd.DataFrame(rows).sort_values(theo).reset_index(drop=True)

    def ordered_markets(self, present: Iterable[str]) -> list[str]:
        """Order present market codes using configured priority order.

        Tham so:
            present: Iterable of market codes observed in the data.
        Tra ve:
            Ordered list of unique market codes.
        Ngoai le:
            None.
        """
        present_set = {str(m) for m in present}
        ordered = [m for m in self.markets if m in present_set]
        extras = sorted(present_set - set(ordered))
        return ordered + extras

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
            has_both = (
                self.GROUP_BOTH in sub.index and self.GROUP_ONE in sub.index
            )
            if not has_both and not keep_incomplete:
                continue
            both = (
                sub.loc[self.GROUP_BOTH]
                if self.GROUP_BOTH in sub.index
                else None
            )
            one = (
                sub.loc[self.GROUP_ONE]
                if self.GROUP_ONE in sub.index
                else None
            )
            med_both = float(both["trung_vi"]) if both is not None else np.nan
            med_one = float(one["trung_vi"]) if one is not None else np.nan
            gap = med_both - med_one if has_both else np.nan
            rows.append(
                {
                    "market": market,
                    "nhan_san": self.market_labels.get(market, market),
                    "so_ma_ca_hai": (
                        int(both["so_ma"]) if both is not None else 0
                    ),
                    "so_ma_chi_mot": (
                        int(one["so_ma"]) if one is not None else 0
                    ),
                    "so_phien_ca_hai": (
                        int(both["so_phien"]) if both is not None else 0
                    ),
                    "so_phien_chi_mot": (
                        int(one["so_phien"]) if one is not None else 0
                    ),
                    "trung_vi_ca_hai": med_both,
                    "trung_vi_chi_mot": med_one,
                    "chenh_dpt": gap,
                    "chenh_tuyet_doi_dpt": abs(gap) if has_both else np.nan,
                }
            )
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
        rows: list[dict[str, object]] = []
        for (market, group), sub in valid.groupby(
            ["market", "group"], sort=True
        ):
            stats = self.compute_descriptive_stats(sub["range_pct"])
            rows.append(
                {
                    "market": market,
                    "group": group,
                    "so_ma": int(sub["ticker"].nunique()),
                    "so_phien": int(len(sub)),
                    **stats,
                }
            )
        return pd.DataFrame(rows)

    def sensitivity_comparison(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compare market gaps across weighting and session thresholds.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame comparing gaps across baseline, pooled, and
            minimum-session threshold filters.
        Ngoai le:
            ProjectError: If input data fails validation.
        """
        valid = self.validate_frame(
            df, ["ticker", "market", "group", "range_pct"], "sensitivity"
        )
        frames: list[pd.DataFrame] = []
        baseline = self.market_gaps(valid).assign(phuong_phap="bang_nhau")
        frames.append(baseline)

        pooled_sum = self.pooled_session_summary(valid)
        pooled = self.pivot_market_gaps(
            pooled_sum, keep_incomplete=True
        ).assign(phuong_phap="gop_phien")
        frames.append(pooled)

        counts = valid.groupby(["market", "ticker"])["range_pct"].transform(
            "count"
        )
        all_markets = self.ordered_markets(valid["market"].unique())
        for min_sessions in self.thresholds:
            label = f"nguong_{min_sessions}_phien"
            filtered = valid.loc[counts >= min_sessions]
            if filtered.empty:
                part = self.empty_gap_rows(all_markets, label)
            else:
                part_sum = self.summarize(filtered, ["market", "group"])
                part = self.pivot_market_gaps(
                    part_sum, keep_incomplete=True
                )
                present = set(part["market"]) if not part.empty else set()
                missing = [m for m in all_markets if m not in present]
                if missing:
                    part = pd.concat(
                        [part, self.empty_gap_rows(missing, label)],
                        ignore_index=True,
                    )
                part["phuong_phap"] = label
            frames.append(part)

        cols = [
            "phuong_phap",
            "market",
            "nhan_san",
            "so_ma_ca_hai",
            "so_ma_chi_mot",
            "so_phien_ca_hai",
            "so_phien_chi_mot",
            "trung_vi_ca_hai",
            "trung_vi_chi_mot",
            "chenh_dpt",
            "chenh_tuyet_doi_dpt",
        ]
        return pd.concat(frames, ignore_index=True)[cols]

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
        rows = [
            {
                "phuong_phap": method_label,
                "market": m,
                "nhan_san": self.market_labels.get(m, m),
                "so_ma_ca_hai": 0,
                "so_ma_chi_mot": 0,
                "so_phien_ca_hai": 0,
                "so_phien_chi_mot": 0,
                "trung_vi_ca_hai": np.nan,
                "trung_vi_chi_mot": np.nan,
                "chenh_dpt": np.nan,
                "chenh_tuyet_doi_dpt": np.nan,
            }
            for m in markets
        ]
        return pd.DataFrame(rows)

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
        if pd.api.types.is_datetime64_any_dtype(series):
            dates = series
        else:
            fmt = self.analysis_cfg["dinh_dang_ngay"]
            dates = pd.to_datetime(series, format=fmt, errors="coerce")
        if (
            bool(dates.isna().all())
            or bool((series.notna() & dates.isna()).any())
        ):
            raise ProjectError(
                f"{source_name}: invalid or unparseable date values"
            )
        return dates

    def quarterly_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute quarterly two-level medians and signed gaps by market.

        Tham so:
            df: Cleaned session-level stock DataFrame with `date`.
        Tra ve:
            DataFrame of quarterly group medians and gaps per market.
        Ngoai le:
            ProjectError: If required columns or dates are invalid.
        """
        valid = self.validate_frame(
            df,
            ["ticker", "date", "market", "group", "range_pct"],
            "quarterly_summary",
        )
        dates = self.parse_dates(valid["date"], "quarterly_summary")
        valid["quarter"] = dates.dt.to_period("Q").astype(str)
        summary = self.summarize(valid, ["market", "quarter", "group"])
        rows: list[dict[str, object]] = []
        for market in self.ordered_markets(summary["market"].unique()):
            mkt_df = summary[summary["market"] == market]
            for quarter in sorted(mkt_df["quarter"].unique()):
                sub = mkt_df[mkt_df["quarter"] == quarter].set_index("group")
                both = (
                    sub.loc[self.GROUP_BOTH]
                    if self.GROUP_BOTH in sub.index
                    else None
                )
                one = (
                    sub.loc[self.GROUP_ONE]
                    if self.GROUP_ONE in sub.index
                    else None
                )
                med_both = (
                    float(both["trung_vi"]) if both is not None else np.nan
                )
                med_one = (
                    float(one["trung_vi"]) if one is not None else np.nan
                )
                has_both = both is not None and one is not None
                gap = med_both - med_one if has_both else np.nan
                rows.append(
                    {
                        "market": market,
                        "nhan_san": self.market_labels.get(market, market),
                        "quarter": quarter,
                        "so_ma_ca_hai": (
                            int(both["so_ma"]) if both is not None else 0
                        ),
                        "so_ma_chi_mot": (
                            int(one["so_ma"]) if one is not None else 0
                        ),
                        "so_phien_ca_hai": (
                            int(both["so_phien"]) if both is not None else 0
                        ),
                        "so_phien_chi_mot": (
                            int(one["so_phien"]) if one is not None else 0
                        ),
                        "trung_vi_ca_hai": med_both,
                        "trung_vi_chi_mot": med_one,
                        "chenh_dpt": gap,
                        "chenh_tuyet_doi_dpt": (
                            abs(gap) if has_both else np.nan
                        ),
                    }
                )
        return pd.DataFrame(rows)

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
        valid = self.validate_frame(
            df,
            ["ticker", "market", "group", "range_pct"],
            "leave_one_out",
        )
        target = (
            market if market is not None else self.largest_gap_market(valid)
        )
        sub = valid[valid["market"] == target]
        if sub.empty:
            raise ProjectError(
                f"leave_one_out: no rows found for market {target!r}"
            )
        per_ticker = self.ticker_medians(sub, extra_cols=["market", "group"])
        both_all = per_ticker.loc[
            per_ticker["group"] == self.GROUP_BOTH, "trung_vi_ma"
        ]
        one_all = per_ticker.loc[
            per_ticker["group"] == self.GROUP_ONE, "trung_vi_ma"
        ]
        if both_all.empty or one_all.empty:
            raise ProjectError(
                f"leave_one_out: market {target!r} lacks both groups"
            )
        base_gap = float(np.median(both_all)) - float(np.median(one_all))
        rows: list[dict[str, object]] = []
        for idx, row in per_ticker.iterrows():
            rem = per_ticker.drop(index=idx)
            rem_both = rem.loc[rem["group"] == self.GROUP_BOTH, "trung_vi_ma"]
            rem_one = rem.loc[rem["group"] == self.GROUP_ONE, "trung_vi_ma"]
            if rem_both.empty or rem_one.empty:
                med_both_new = np.nan
                med_one_new = np.nan
                new_gap = np.nan
                shift = np.nan
                same_sign = False
            else:
                med_both_new = float(np.median(rem_both))
                med_one_new = float(np.median(rem_one))
                new_gap = med_both_new - med_one_new
                shift = new_gap - base_gap
                same_sign = bool(
                    (new_gap * base_gap) > 0
                    or (new_gap == 0.0 and base_gap == 0.0)
                )
            rows.append(
                {
                    "market": str(row["market"]),
                    "ticker": str(row["ticker"]),
                    "group": str(row["group"]),
                    "so_phien": int(row["so_phien"]),
                    "trung_vi_ma": float(row["trung_vi_ma"]),
                    "chenh_goc_dpt": base_gap,
                    "trung_vi_ca_hai_moi": med_both_new,
                    "trung_vi_chi_mot_moi": med_one_new,
                    "chenh_moi_dpt": new_gap,
                    "thay_doi_dpt": shift,
                    "giu_nguyen_dau": same_sign,
                }
            )
        out = pd.DataFrame(rows)
        out["_abs_shift"] = out["thay_doi_dpt"].abs()
        out = out.sort_values(
            ["_abs_shift", "ticker"],
            ascending=[False, True],
            na_position="last",
        ).drop(columns=["_abs_shift"])
        return out.reset_index(drop=True)

    def answer_question(self, df: pd.DataFrame) -> dict[str, object]:
        """Produce JSON-serializable summary metrics answering the question.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Flat dictionary of headline metrics and per-market gaps.
        Ngoai le:
            ProjectError: If required groups or markets are missing.
        """
        valid = self.validate_frame(
            df, self.REQUIRED_CLEAN_COLS, "tra_loi_cau_hoi"
        )
        grp_sum = self.summarize(valid, ["group"]).set_index("group")
        if (
            self.GROUP_BOTH not in grp_sum.index
            or self.GROUP_ONE not in grp_sum.index
        ):
            raise ProjectError(
                "tra_loi_cau_hoi: missing ca_hai or chi_mot group"
            )
        med_both = float(grp_sum.loc[self.GROUP_BOTH, "trung_vi"])
        med_one = float(grp_sum.loc[self.GROUP_ONE, "trung_vi"])
        gaps = self.market_gaps(valid)
        top_idx = int(gaps["chenh_tuyet_doi_dpt"].idxmax())
        top = gaps.loc[top_idx]
        result: dict[str, object] = {
            "so_phien_sach": int(len(valid)),
            "so_ma_co_phieu": int(valid["ticker"].nunique()),
            "trung_vi_ca_hai_dpt": round(med_both, 4),
            "trung_vi_chi_mot_dpt": round(med_one, 4),
            "chenh_tong_dpt": round(med_both - med_one, 4),
            "san_chenh_lon_nhat": str(top["nhan_san"]),
            "chenh_lon_nhat_dpt": round(float(top["chenh_dpt"]), 4),
            "chenh_tuyet_doi_lon_nhat_dpt": round(
                float(top["chenh_tuyet_doi_dpt"]), 4
            ),
        }
        for _, row in gaps.iterrows():
            key = f"chenh_{str(row['market']).lower()}_dpt"
            result[key] = round(float(row["chenh_dpt"]), 4)

        top_market = str(top["market"])
        inf_df = StatisticalInferenceAnalyzer(self).market_inference(valid)
        top_inf = inf_df[inf_df["market"] == top_market].iloc[0]
        modeler = ExplanatoryModeler(self)
        reg_df = modeler.controlled_gap_regression(valid)
        top_reg = reg_df[reg_df["market"] == top_market].iloc[0]
        result["p_value_san_lon_nhat"] = round(
            float(top_inf["p_value"]), 6
        )
        result["p_holm_san_lon_nhat"] = round(
            float(top_inf["p_holm"]), 6
        )
        result["cliffs_delta_san_lon_nhat"] = round(
            float(top_inf["cliffs_delta"]), 4
        )
        result["ci95_san_lon_nhat_thap_dpt"] = round(
            float(top_inf["ci_thap_95"]), 4
        )
        result["ci95_san_lon_nhat_cao_dpt"] = round(
            float(top_inf["ci_cao_95"]), 4
        )
        result["chenh_ols_goc_san_lon_nhat_dpt"] = round(
            float(top_reg["chenh_ols_khong_kiem_soat_dpt"]), 4
        )
        result["chenh_ols_kiem_soat_san_lon_nhat_dpt"] = round(
            float(top_reg["chenh_ols_co_kiem_soat_dpt"]), 4
        )
        result["chenh_ridge_kiem_soat_san_lon_nhat_dpt"] = round(
            float(top_reg["chenh_ridge_co_kiem_soat_dpt"]), 4
        )
        corr_val = top_reg["tuong_quan_gia_bien_do"]
        result["tuong_quan_gia_bien_do"] = (
            round(float(corr_val), 4) if pd.notna(corr_val) else None
        )
        try:
            cls_df = modeler.classify_group_behavior(valid).set_index(
                "mo_hinh"
            )
            result["auc_phan_loai_logreg"] = round(
                float(cls_df.loc["LogisticRegression", "roc_auc_tb"]), 4
            )
            result["auc_phan_loai_rf"] = round(
                float(cls_df.loc["RandomForestClassifier", "roc_auc_tb"]), 4
            )
        except ProjectError:
            result["auc_phan_loai_logreg"] = None
            result["auc_phan_loai_rf"] = None
        return result


class StatisticalInferenceAnalyzer:
    """Run non-parametric hypothesis tests and bootstrap intervals."""

    def __init__(self, analyzer: RangeAnalyzer) -> None:
        """Initialize inference helper via composition with RangeAnalyzer.

        Tham so:
            analyzer: RangeAnalyzer instance providing config and data.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `analyzer` is not a RangeAnalyzer.
        """
        if not isinstance(analyzer, RangeAnalyzer):
            raise ProjectError(
                "StatisticalInferenceAnalyzer: invalid analyzer"
            )
        self.analyzer = analyzer
        cfg = analyzer.analysis_cfg
        self._n_bootstrap = int(cfg.get("so_mau_bootstrap", 2000))
        self._alpha = float(cfg.get("muc_y_nghia", 0.05))

    @property
    def n_bootstrap(self) -> int:
        """Return the configured bootstrap resample count.

        Tham so:
            None.
        Tra ve:
            Integer number of bootstrap replicates.
        Ngoai le:
            None.
        """
        return self._n_bootstrap

    @property
    def alpha(self) -> float:
        """Return the configured significance level alpha.

        Tham so:
            None.
        Tra ve:
            Significance level in `(0, 1)`.
        Ngoai le:
            None.
        """
        return self._alpha

    def __repr__(self) -> str:
        """Return an unambiguous string representation."""
        return (
            f"{type(self).__name__}("
            f"n_bootstrap={self.n_bootstrap}, alpha={self.alpha})"
        )

    @staticmethod
    def cliffs_delta(x: np.ndarray, y: np.ndarray) -> float:
        """Compute exact Cliff's delta effect size between two arrays.

        Tham so:
            x: Numeric 1-D array for group 1 (`ca_hai`).
            y: Numeric 1-D array for group 2 (`chi_mot`).
        Tra ve:
            Cliff's delta in `[-1.0, 1.0]`.
        Ngoai le:
            ProjectError: If either array is empty.
        """
        x_arr = np.asarray(x, dtype=float)
        y_arr = np.asarray(y, dtype=float)
        if x_arr.size == 0 or y_arr.size == 0:
            raise ProjectError("cliffs_delta: both arrays must be non-empty")
        diff = x_arr[:, None] - y_arr[None, :]
        n_gt = int(np.sum(diff > 0))
        n_lt = int(np.sum(diff < 0))
        return float((n_gt - n_lt) / (x_arr.size * y_arr.size))

    @staticmethod
    def interpret_cliffs_delta(delta: float) -> str:
        """Map absolute Cliff's delta to Romano effect-size thresholds.

        Tham so:
            delta: Signed Cliff's delta statistic.
        Tra ve:
            Vietnamese magnitude label (`khong_dang_ke`, `nho`,
            `trung_binh`, or `lon`).
        Ngoai le:
            None.
        """
        abs_d = abs(float(delta))
        if abs_d < 0.147:
            return "khong_dang_ke"
        if abs_d < 0.33:
            return "nho"
        if abs_d < 0.474:
            return "trung_binh"
        return "lon"

    @staticmethod
    def holm_adjust(p_values: Sequence[float]) -> list[float]:
        """Apply step-down Holm-Bonferroni correction for multiple tests.

        Tham so:
            p_values: Sequence of raw p-values in `[0, 1]`.
        Tra ve:
            List of Holm-adjusted p-values in original input order.
        Ngoai le:
            ProjectError: If `p_values` is empty or outside `[0, 1]`.
        """
        m = len(p_values)
        if m == 0:
            raise ProjectError("holm_adjust: p_values must be non-empty")
        vals = [float(p) for p in p_values]
        if any(np.isnan(p) or p < 0.0 or p > 1.0 for p in vals):
            raise ProjectError("holm_adjust: p_values must lie in [0, 1]")
        order = sorted(range(m), key=lambda i: vals[i])
        adjusted = [0.0] * m
        running_max = 0.0
        for rank, orig_idx in enumerate(order):
            scaled = (m - rank) * vals[orig_idx]
            running_max = min(1.0, max(running_max, scaled))
            adjusted[orig_idx] = running_max
        return adjusted

    def bootstrap_median_gap(
        self,
        vals_both: np.ndarray,
        vals_one: np.ndarray,
        rng: np.random.Generator,
    ) -> tuple[float, float]:
        """Compute percentile bootstrap CI for difference in medians.

        Tham so:
            vals_both: Ticker-level medians for `ca_hai`.
            vals_one: Ticker-level medians for `chi_mot`.
            rng: Deterministic NumPy random generator.
        Tra ve:
            Tuple `(ci_low, ci_high)` at confidence `1 - alpha`.
        Ngoai le:
            ProjectError: If either input array is empty.
        """
        arr_b = np.asarray(vals_both, dtype=float)
        arr_o = np.asarray(vals_one, dtype=float)
        if arr_b.size == 0 or arr_o.size == 0:
            raise ProjectError(
                "bootstrap_median_gap: both arrays must be non-empty"
            )
        idx_b = rng.integers(
            0, arr_b.size, size=(self._n_bootstrap, arr_b.size)
        )
        idx_o = rng.integers(
            0, arr_o.size, size=(self._n_bootstrap, arr_o.size)
        )
        gaps = np.median(arr_b[idx_b], axis=1) - np.median(
            arr_o[idx_o], axis=1
        )
        low_q = 100.0 * (self._alpha / 2.0)
        high_q = 100.0 * (1.0 - self._alpha / 2.0)
        return float(np.percentile(gaps, low_q)), float(
            np.percentile(gaps, high_q)
        )

    def infer_pair(
        self,
        market_code: str,
        market_label: str,
        both: np.ndarray,
        one: np.ndarray,
        rng: np.random.Generator,
    ) -> dict[str, object]:
        """Compute Mann-Whitney U, Cliff's delta, and bootstrap CI.

        Tham so:
            market_code: Scope code (`ALL`, `HOSE`, `HNX`, or `UPCOM`).
            market_label: Human-readable scope label.
            both: Array of ticker medians in `ca_hai`.
            one: Array of ticker medians in `chi_mot`.
            rng: Deterministic NumPy random generator.
        Tra ve:
            Dictionary of inference metrics for the given scope.
        Ngoai le:
            ProjectError: If either group array is empty.
        """
        u_res = mannwhitneyu(both, one, alternative="two-sided")
        delta = self.cliffs_delta(both, one)
        med_both = float(np.median(both))
        med_one = float(np.median(one))
        ci_low, ci_high = self.bootstrap_median_gap(both, one, rng)
        return {
            "market": market_code,
            "nhan_san": market_label,
            "so_ma_ca_hai": int(both.size),
            "so_ma_chi_mot": int(one.size),
            "trung_vi_ca_hai": med_both,
            "trung_vi_chi_mot": med_one,
            "chenh_dpt": med_both - med_one,
            "ci_thap_95": ci_low,
            "ci_cao_95": ci_high,
            "ci_khong_chua_0": bool(ci_low > 0.0 or ci_high < 0.0),
            "mannwhitney_u": float(u_res.statistic),
            "p_value": float(u_res.pvalue),
            "cliffs_delta": delta,
            "muc_do_hieu_ung": self.interpret_cliffs_delta(delta),
        }

    def market_inference(self, df: pd.DataFrame) -> pd.DataFrame:
        """Run Mann-Whitney U, Holm adjustment, and bootstrap inference.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame with test statistics, raw and Holm p-values,
            Cliff's delta, and 95% bootstrap confidence intervals.
        Ngoai le:
            ProjectError: If required columns or groups are missing.
        """
        valid = self.analyzer.validate_frame(
            df, ["ticker", "market", "group", "range_pct"], "market_inference"
        )
        rng = np.random.default_rng(self.analyzer.seed)
        rows: list[dict[str, object]] = []

        all_tickers = self.analyzer.ticker_medians(valid, extra_cols=["group"])
        all_b = all_tickers.loc[
            all_tickers["group"] == self.analyzer.GROUP_BOTH, "trung_vi_ma"
        ].to_numpy(dtype=float)
        all_o = all_tickers.loc[
            all_tickers["group"] == self.analyzer.GROUP_ONE, "trung_vi_ma"
        ].to_numpy(dtype=float)
        if all_b.size > 0 and all_o.size > 0:
            rows.append(
                self.infer_pair("ALL", "Toan mau", all_b, all_o, rng)
            )

        mkt_tickers = self.analyzer.ticker_medians(
            valid, extra_cols=["market", "group"]
        )
        mkts = self.analyzer.ordered_markets(mkt_tickers["market"].unique())
        for mkt in mkts:
            sub = mkt_tickers[mkt_tickers["market"] == mkt]
            b_arr = sub.loc[
                sub["group"] == self.analyzer.GROUP_BOTH, "trung_vi_ma"
            ].to_numpy(dtype=float)
            o_arr = sub.loc[
                sub["group"] == self.analyzer.GROUP_ONE, "trung_vi_ma"
            ].to_numpy(dtype=float)
            if b_arr.size == 0 or o_arr.size == 0:
                continue
            lbl = self.analyzer.market_labels.get(mkt, mkt)
            rows.append(self.infer_pair(mkt, lbl, b_arr, o_arr, rng))
        if not rows:
            raise ProjectError(
                "market_inference: no scope contains both groups"
            )
        out = pd.DataFrame(rows)
        out["p_holm"] = self.holm_adjust(out["p_value"].tolist())
        cols = [
            "market",
            "nhan_san",
            "so_ma_ca_hai",
            "so_ma_chi_mot",
            "trung_vi_ca_hai",
            "trung_vi_chi_mot",
            "chenh_dpt",
            "ci_thap_95",
            "ci_cao_95",
            "ci_khong_chua_0",
            "mannwhitney_u",
            "p_value",
            "p_holm",
            "cliffs_delta",
            "muc_do_hieu_ung",
        ]
        return out[cols]


class ExplanatoryModeler:
    """Fit sklearn Pipelines to adjust covariates and classify groups."""

    def __init__(self, analyzer: RangeAnalyzer) -> None:
        """Initialize ML helper via composition with RangeAnalyzer.

        Tham so:
            analyzer: RangeAnalyzer instance providing config and stats.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `analyzer` is not a RangeAnalyzer.
        """
        if not isinstance(analyzer, RangeAnalyzer):
            raise ProjectError("ExplanatoryModeler: invalid analyzer")
        self.analyzer = analyzer
        self._ridge_alpha = float(
            analyzer.analysis_cfg.get("ridge_alpha", 1.0)
        )

    @property
    def ridge_alpha(self) -> float:
        """Return the L2 penalty strength used in Ridge regression.

        Tham so:
            None.
        Tra ve:
            Positive float regularization parameter.
        Ngoai le:
            None.
        """
        return self._ridge_alpha

    def __repr__(self) -> str:
        """Return an unambiguous string representation."""
        return (
            f"{type(self).__name__}("
            f"ridge_alpha={self.ridge_alpha}, seed={self.analyzer.seed})"
        )

    def build_ticker_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Aggregate leak-free ticker-level features for ML pipelines.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame with one row per ticker and behavioral features.
        Ngoai le:
            ProjectError: If required columns or values are invalid.
        """
        valid = self.analyzer.validate_frame(
            df, ["ticker", "market", "group", "range_pct"], "ticker_features"
        )
        has_vol = "volume" in valid.columns
        has_close = "close" in valid.columns
        has_open = "open" in valid.columns
        if has_vol:
            valid["volume"] = pd.to_numeric(valid["volume"], errors="coerce")
        if has_close:
            valid["close"] = pd.to_numeric(valid["close"], errors="coerce")
        if has_open:
            valid["open"] = pd.to_numeric(valid["open"], errors="coerce")

        rows: list[dict[str, object]] = []
        for (market, group, ticker), sub in valid.groupby(
            ["market", "group", "ticker"], sort=True
        ):
            rng_arr = sub["range_pct"].to_numpy(dtype=float)
            q1 = float(np.percentile(rng_arr, 25))
            q3 = float(np.percentile(rng_arr, 75))
            std_val = (
                float(np.std(rng_arr, ddof=1)) if rng_arr.size > 1 else 0.0
            )
            rec: dict[str, object] = {
                "ticker": str(ticker),
                "market": str(market),
                "group": str(group),
                "is_ca_hai": int(group == self.analyzer.GROUP_BOTH),
                "trung_vi_ma": float(np.median(rng_arr)),
                "iqr_ma": q3 - q1,
                "do_lech_chuan_ma": std_val,
                "so_phien": int(rng_arr.size),
                "log_so_phien": float(np.log1p(rng_arr.size)),
            }
            if has_vol and sub["volume"].notna().any():
                med_v = max(0.0, float(sub["volume"].median()))
                rec["log_volume_tv"] = float(np.log1p(med_v))
            if has_close and sub["close"].notna().any():
                med_c = max(0.0, float(sub["close"].median()))
                rec["log_close_tv"] = float(np.log1p(med_c))
            if (
                has_close
                and has_open
                and sub["close"].notna().any()
                and sub["open"].notna().any()
            ):
                rec["ty_le_tang_phien"] = float(
                    (sub["close"] > sub["open"]).mean()
                )
            rows.append(rec)
        return (
            pd.DataFrame(rows)
            .sort_values(["market", "ticker"])
            .reset_index(drop=True)
        )

    def controlled_gap_regression(self, df: pd.DataFrame) -> pd.DataFrame:
        """Estimate unadjusted OLS, controlled OLS, and Ridge gaps.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame comparing unadjusted OLS, controlled OLS, and
            Ridge covariate-adjusted market gaps.
        Ngoai le:
            ProjectError: If required groups or features are missing.
        """
        feats = self.build_ticker_features(df)
        gaps_df = self.analyzer.market_gaps(df).set_index("market")
        markets = self.analyzer.ordered_markets(gaps_df.index)
        num_cols = [
            c
            for c in ("log_volume_tv", "log_close_tv", "log_so_phien")
            if c in feats.columns
        ]
        design = feats[num_cols].copy()
        mkt_cols: list[str] = []
        gap_cols: list[str] = []
        for mkt in markets:
            m_col = f"mkt__{mkt}"
            g_col = f"gap__{mkt}"
            is_mkt = (feats["market"] == mkt).astype(float)
            design[m_col] = is_mkt
            design[g_col] = is_mkt * feats["is_ca_hai"].astype(float)
            mkt_cols.append(m_col)
            gap_cols.append(g_col)

        pass_cols = mkt_cols + gap_cols
        y = feats["trung_vi_ma"].to_numpy(dtype=float)

        unadj_ols = LinearRegression(fit_intercept=False)
        unadj_ols.fit(design[pass_cols], y)
        unadj_map = dict(zip(pass_cols, unadj_ols.coef_))

        num_pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        prep = ColumnTransformer(
            [
                ("num", num_pipe, num_cols),
                ("ind", "passthrough", pass_cols),
            ]
        )
        ols_pipe = Pipeline(
            [
                ("prep", prep),
                ("reg", LinearRegression(fit_intercept=False)),
            ]
        )
        ridge_pipe = Pipeline(
            [
                ("prep", prep),
                ("reg", Ridge(alpha=self._ridge_alpha)),
            ]
        )
        ols_pipe.fit(design, y)
        ridge_pipe.fit(design, y)
        r2_ols_train = float(ols_pipe.score(design, y))
        r2_ols_cv = np.nan
        r2_ridge_cv = np.nan
        if len(feats) >= 4:
            n_splits = min(5, len(feats) // 2)
            kf = KFold(
                n_splits=n_splits,
                shuffle=True,
                random_state=self.analyzer.seed,
            )
            r2_ols_cv = float(
                np.mean(
                    cross_val_score(ols_pipe, design, y, cv=kf, scoring="r2")
                )
            )
            r2_ridge_cv = float(
                np.mean(
                    cross_val_score(
                        ridge_pipe, design, y, cv=kf, scoring="r2"
                    )
                )
            )

        ols_names = list(ols_pipe.named_steps["prep"].get_feature_names_out())
        ols_map = dict(zip(ols_names, ols_pipe.named_steps["reg"].coef_))
        ridge_names = list(
            ridge_pipe.named_steps["prep"].get_feature_names_out()
        )
        ridge_map = dict(
            zip(ridge_names, ridge_pipe.named_steps["reg"].coef_)
        )
        price_corr = (
            float(feats["log_close_tv"].corr(feats["trung_vi_ma"]))
            if "log_close_tv" in feats.columns
            else np.nan
        )
        ctrl_text = ", ".join(num_cols)
        rows: list[dict[str, object]] = []
        for mkt in markets:
            med_gap = float(gaps_df.loc[mkt, "chenh_dpt"])
            ols_raw = float(unadj_map.get(f"gap__{mkt}", np.nan))
            ols_adj = float(ols_map.get(f"ind__gap__{mkt}", np.nan))
            ridge_adj = float(ridge_map.get(f"ind__gap__{mkt}", np.nan))
            rows.append(
                {
                    "market": mkt,
                    "nhan_san": self.analyzer.market_labels.get(mkt, mkt),
                    "chenh_trung_vi_dpt": med_gap,
                    "chenh_ols_khong_kiem_soat_dpt": ols_raw,
                    "chenh_ols_co_kiem_soat_dpt": ols_adj,
                    "thay_doi_ols_dpt": ols_adj - ols_raw,
                    "chenh_ridge_co_kiem_soat_dpt": ridge_adj,
                    "r2_ols_huan_luyen": r2_ols_train,
                    "r2_ols_cv": r2_ols_cv,
                    "r2_ridge_cv": r2_ridge_cv,
                    "tuong_quan_gia_bien_do": price_corr,
                    "bien_kiem_soat": ctrl_text,
                }
            )
        return pd.DataFrame(rows)

    def classify_group_behavior(self, df: pd.DataFrame) -> pd.DataFrame:
        """Evaluate ticker-level ML classifiers predicting `ca_hai` group.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame with cross-validated ROC-AUC, balanced accuracy,
            and top permutation-importance features per model.
        Ngoai le:
            ProjectError: If either class has fewer than 2 tickers.
        """
        feats = self.build_ticker_features(df)
        y = feats["is_ca_hai"].to_numpy(dtype=int)
        counts = np.bincount(y)
        if counts.size < 2 or int(counts.min()) < 2:
            raise ProjectError(
                "classify_group_behavior: need >= 2 tickers per group"
            )
        num_cols = [
            c
            for c in (
                "trung_vi_ma",
                "iqr_ma",
                "do_lech_chuan_ma",
                "log_so_phien",
                "log_volume_tv",
                "log_close_tv",
                "ty_le_tang_phien",
            )
            if c in feats.columns
        ]
        cat_cols = ["market"]
        x_df = feats[num_cols + cat_cols]
        n_splits = min(5, int(counts.min()))
        cv = StratifiedKFold(
            n_splits=n_splits,
            shuffle=True,
            random_state=self.analyzer.seed,
        )
        models = (
            (
                "LogisticRegression",
                LogisticRegression(
                    max_iter=1000, random_state=self.analyzer.seed
                ),
            ),
            (
                "RandomForestClassifier",
                RandomForestClassifier(
                    n_estimators=200,
                    max_depth=4,
                    min_samples_leaf=3,
                    random_state=self.analyzer.seed,
                ),
            ),
        )
        rows: list[dict[str, object]] = []
        for name, estimator in models:
            num_pipe = Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                ]
            )
            prep = ColumnTransformer(
                [
                    ("num", num_pipe, num_cols),
                    ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
                ]
            )
            pipe = Pipeline([("prep", prep), ("clf", estimator)])
            aucs = cross_val_score(
                pipe, x_df, y, cv=cv, scoring="roc_auc"
            )
            accs = cross_val_score(
                pipe, x_df, y, cv=cv, scoring="balanced_accuracy"
            )
            pipe.fit(x_df, y)
            perm = permutation_importance(
                pipe,
                x_df,
                y,
                scoring="roc_auc",
                n_repeats=10,
                random_state=self.analyzer.seed,
            )
            ranked = sorted(
                zip(x_df.columns, perm.importances_mean),
                key=lambda item: item[1],
                reverse=True,
            )[:3]
            top_str = "; ".join(f"{col} ({imp:.3f})" for col, imp in ranked)
            rows.append(
                {
                    "mo_hinh": name,
                    "so_ma": int(len(feats)),
                    "so_fold": int(n_splits),
                    "roc_auc_tb": float(np.mean(aucs)),
                    "roc_auc_dlc": float(np.std(aucs, ddof=1))
                    if len(aucs) > 1
                    else 0.0,
                    "balanced_acc_tb": float(np.mean(accs)),
                    "dac_trung_quan_trong_top3": top_str,
                }
            )
        return pd.DataFrame(rows)


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tong hop so lieu theo cac cot duoc chi dinh.

    Tham so:
        df: bang du lieu da lam sach.
        theo: danh sach ten cot dung de nhom.
    Tra ve:
        Bang moi, moi dong la mot nhom, kem cac cot thong ke mo ta.
    Ngoai le:
        ProjectError: khi thieu cot hoac du lieu khong hop le.
    """
    return RangeAnalyzer.from_config_path().summarize(df, theo)


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tra loi cau hoi phan tich bang cac chi so mo ta tong hop.

    Tham so:
        df: bang du lieu da lam sach.
    Tra ve:
        Tu dien chi so tra loi cau hoi phan tich.
    Ngoai le:
        ProjectError: khi thieu cot, rong hoac thieu nhom so sanh.
    """
    return RangeAnalyzer.from_config_path().answer_question(df)
