"""Supervised machine learning pipelines for gap adjustment."""
import pandas as pd
from sklearn.model_selection import StratifiedKFold

from .lop_co_so import ProjectError
from .phan_tich_hoc_may_ho_tro import (
    CLASSIFIER_NUMERIC,
    build_classifiers,
    build_regression_design,
    evaluate_classifier_cv,
    fit_and_score_regressors,
    gap_regression_rows,
    class_targets,
    summarize_ticker_features,
)
from .phan_tich_mo_ta import DescriptiveRangeAnalyzer


class ExplanatoryModeler:
    """Fit sklearn Pipelines for covariate adjustment and groups."""

    def __init__(self, analyzer: DescriptiveRangeAnalyzer) -> None:
        """Initialize ML helper via composition with analyzer.

        Tham so:
            analyzer: DescriptiveRangeAnalyzer with config and stats.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `analyzer` is not the base analyzer.
        """
        if not isinstance(analyzer, DescriptiveRangeAnalyzer):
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
        for col in ("volume", "close", "open"):
            if col in valid.columns:
                valid[col] = pd.to_numeric(valid[col], errors="coerce")
        rows = [
            summarize_ticker_features(
                mkt, grp, tkr, sub, self.analyzer.GROUP_BOTH
            )
            for (mkt, grp, tkr), sub in valid.groupby(
                ["market", "group", "ticker"], sort=True
            )
        ]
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
        design, num_cols, pass_cols = build_regression_design(feats, markets)
        y = feats["median_pct"].to_numpy(dtype=float)
        fitted = fit_and_score_regressors(
            design, y, num_cols, pass_cols, self._ridge_alpha,
            self.analyzer.seed,
        )
        labels = self.analyzer.market_labels
        return pd.DataFrame(
            gap_regression_rows(
                markets, gaps_df, labels, fitted, feats, num_cols
            )
        )

    def classify_group_behavior(self, df: pd.DataFrame) -> pd.DataFrame:
        """Evaluate ticker-level classifiers predicting `ca_hai`.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame with cross-validated ROC-AUC, balanced accuracy,
            and top permutation-importance features per model.
        Ngoai le:
            ProjectError: If either class has fewer than 2 tickers.
        """
        feats = self.build_ticker_features(df)
        y, min_count = class_targets(feats)
        num_cols = [c for c in CLASSIFIER_NUMERIC if c in feats.columns]
        x_df = feats[num_cols + ["market"]]
        seed = self.analyzer.seed
        cv = StratifiedKFold(
            n_splits=min(5, min_count), shuffle=True, random_state=seed
        )
        return pd.DataFrame(
            [
                evaluate_classifier_cv(
                    name, est, x_df, y, num_cols, ["market"], cv, seed
                )
                for name, est in build_classifiers(seed)
            ]
        )


def run_supervised_ml(
    df: pd.DataFrame,
    analyzer: DescriptiveRangeAnalyzer | None = None,
) -> dict[str, pd.DataFrame]:
    """Run controlled OLS/Ridge regressions and group classifiers.

    Tham so:
        df: Cleaned session-level stock DataFrame.
        analyzer: Optional base descriptive analyzer instance.
    Tra ve:
        Dictionary containing `hoi_quy` and `phan_loai` DataFrames.
    Ngoai le:
        ProjectError: If input data or ticker counts are insufficient.
    """
    base = (
        analyzer
        if analyzer is not None
        else DescriptiveRangeAnalyzer.from_config_path()
    )
    modeler = ExplanatoryModeler(base)
    return {
        "hoi_quy": modeler.controlled_gap_regression(df),
        "phan_loai": modeler.classify_group_behavior(df),
    }
