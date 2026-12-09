"""Non-parametric statistical inference and bootstrap intervals."""
from collections.abc import Sequence

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

from .lop_co_so import ProjectError
from .phan_tich_mo_ta import DescriptiveRangeAnalyzer

INFERENCE_COLS = [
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


def extract_group_arrays(
    tickers: pd.DataFrame, both_key: str, one_key: str
) -> tuple[np.ndarray, np.ndarray]:
    """Extract `median_pct` arrays for both comparison groups.

    Tham so:
        tickers: Per-ticker summary table with `group` and `median_pct`.
        both_key: Identifier string for the both-catalogs group.
        one_key: Identifier string for the single-catalog group.
    Tra ve:
        Tuple `(both_values, one_values)` as float NumPy arrays.
    Ngoai le:
        None.
    """
    b_arr = tickers.loc[
        tickers["group"] == both_key, "median_pct"
    ].to_numpy(dtype=float)
    o_arr = tickers.loc[
        tickers["group"] == one_key, "median_pct"
    ].to_numpy(dtype=float)
    return b_arr, o_arr


class StatisticalInferenceAnalyzer:
    """Run non-parametric hypothesis tests and bootstrap intervals."""

    def __init__(self, analyzer: DescriptiveRangeAnalyzer) -> None:
        """Initialize inference helper via composition with analyzer.

        Tham so:
            analyzer: DescriptiveRangeAnalyzer with config and data.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `analyzer` is not the base analyzer.
        """
        if not isinstance(analyzer, DescriptiveRangeAnalyzer):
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
        """Apply step-down Holm-Bonferroni correction for tests.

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
            market_code: Scope code (`ALL` or configured market).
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
        med_both, med_one = float(np.median(both)), float(np.median(one))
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

    def collect_scope_rows(
        self, valid: pd.DataFrame, rng: np.random.Generator
    ) -> list[dict[str, object]]:
        """Run the pair inference for the pooled sample and each market.

        Tham so:
            valid: Validated cleaned session-level DataFrame.
            rng: Deterministic NumPy random generator.
        Tra ve:
            List of inference rows for scopes containing both groups.
        Ngoai le:
            ProjectError: If ticker medians cannot be computed.
        """
        both_k, one_k = self.analyzer.GROUP_BOTH, self.analyzer.GROUP_ONE
        rows: list[dict[str, object]] = []
        pooled = self.analyzer.ticker_medians(valid, extra_cols=["group"])
        all_b, all_o = extract_group_arrays(pooled, both_k, one_k)
        if all_b.size > 0 and all_o.size > 0:
            rows.append(self.infer_pair("ALL", "Toan mau", all_b, all_o, rng))
        mkt_tk = self.analyzer.ticker_medians(
            valid, extra_cols=["market", "group"]
        )
        for mkt in self.analyzer.ordered_markets(mkt_tk["market"].unique()):
            b_arr, o_arr = extract_group_arrays(
                mkt_tk[mkt_tk["market"] == mkt], both_k, one_k
            )
            if b_arr.size > 0 and o_arr.size > 0:
                lbl = self.analyzer.market_labels.get(mkt, mkt)
                rows.append(self.infer_pair(mkt, lbl, b_arr, o_arr, rng))
        return rows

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
        rows = self.collect_scope_rows(valid, rng)
        if not rows:
            raise ProjectError(
                "market_inference: no scope contains both groups"
            )
        out = pd.DataFrame(rows)
        out["p_holm"] = self.holm_adjust(out["p_value"].tolist())
        return out[INFERENCE_COLS]


def run_statistical_inference(
    df: pd.DataFrame,
    analyzer: DescriptiveRangeAnalyzer | None = None,
) -> pd.DataFrame:
    """Run non-parametric inference and bootstrap confidence intervals.

    Tham so:
        df: Cleaned session-level stock DataFrame.
        analyzer: Optional base descriptive analyzer instance.
    Tra ve:
        DataFrame with Mann-Whitney U, Holm p-values, Cliff's delta, CI.
    Ngoai le:
        ProjectError: If input data or configuration is invalid.
    """
    base = (
        analyzer
        if analyzer is not None
        else DescriptiveRangeAnalyzer.from_config_path()
    )
    return StatisticalInferenceAnalyzer(base).market_inference(df)
