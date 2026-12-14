"""Supplementary regression and classification models."""

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression, Ridge
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .lop_co_so import ProjectError, order_markets
from .thong_ke import FINANCE_GROUPS, RangeAnalyzer

COVARIATE_CANDIDATES = ("log_so_phien", "log_volume", "log_close")
CLASSIFIER_NUMERIC = (
    "median_pct",
    "iqr_pct",
    "log_so_phien",
    "log_volume",
    "log_close",
)


class ExplanatoryModeler:
    """Fit sklearn Pipelines for gap regression and classification.

    Tham so:
        analyzer: Analyzer providing per-ticker summaries.
    Tra ve:
        ExplanatoryModeler instance.
    Ngoai le:
        ProjectError: Invalid analyzer.
    """

    def __init__(self, analyzer: RangeAnalyzer) -> None:
        """Initialize ML modeler via composition with RangeAnalyzer.

        Tham so:
            analyzer: RangeAnalyzer providing validation, seed, and cfg.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `analyzer` is not a RangeAnalyzer instance.
        """
        if not isinstance(analyzer, RangeAnalyzer):
            raise ProjectError("ExplanatoryModeler: invalid analyzer")
        self.analyzer = analyzer
        raw_alpha = analyzer.settings.get("ridge_alpha", 1.0)
        if (
            isinstance(raw_alpha, bool)
            or not isinstance(raw_alpha, (int, float))
            or not np.isfinite(raw_alpha)
            or float(raw_alpha) <= 0.0
        ):
            raise ProjectError(
                "ExplanatoryModeler: ridge_alpha must be > 0"
            )
        self._ridge_alpha = float(raw_alpha)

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
            f"{type(self).__name__}(ridge_alpha={self.ridge_alpha}, "
            f"seed={self.analyzer.seed})"
        )

    @staticmethod
    def median_log_value(sub: pd.DataFrame, col: str) -> float:
        """Return log1p of median non-negative numeric values.

        Tham so:
            sub: Session subset DataFrame for a single ticker.
            col: Numeric source column name (`volume` or `close`).
        Tra ve:
            Log-transformed median value, or NaN if unavailable.
        Ngoai le:
            None.
        """
        if col not in sub.columns:
            return np.nan
        vals = pd.to_numeric(sub[col], errors="coerce").dropna()
        if vals.empty:
            return np.nan
        return float(np.log1p(max(0.0, float(vals.median()))))

    def build_ticker_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Aggregate ticker-level features from cleaned session rows.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame with one row per ticker and modeling features.
        Ngoai le:
            ProjectError: If required columns or ranges are invalid.
        """
        sessions = pd.DataFrame(df, copy=False)
        self.analyzer.validate_ranges(
            sessions, ["market", "group", "ticker"]
        )
        if not sessions["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("ExplanatoryModeler: invalid group label")
        rows: list[dict[str, object]] = []
        keys = ["market", "group", "ticker"]
        for (mkt, grp, tkr), sub in sessions.groupby(keys, sort=True):
            arr = sub["range_pct"].to_numpy(dtype=float)
            q1 = float(np.percentile(arr, 25))
            q3 = float(np.percentile(arr, 75))
            n_sess = int(len(arr))
            rec: dict[str, object] = {
                "market": str(mkt),
                "group": str(grp),
                "ticker": str(tkr),
                "la_ca_hai": int(grp == "ca_hai"),
                "median_pct": float(np.median(arr)),
                "iqr_pct": q3 - q1,
                "so_phien": n_sess,
                "log_so_phien": float(np.log1p(n_sess)),
            }
            for src_col, feat_col in (
                ("volume", "log_volume"),
                ("close", "log_close"),
            ):
                val = self.median_log_value(sub, src_col)
                if not np.isnan(val):
                    rec[feat_col] = val
            rows.append(rec)
        return (
            pd.DataFrame(rows)
            .sort_values(["market", "ticker"])
            .reset_index(drop=True)
        )

    @staticmethod
    def build_regression_preprocessor(
        cov_cols: list[str], pass_cols: list[str]
    ) -> ColumnTransformer:
        """Build preprocessing ColumnTransformer for OLS and Ridge.

        Tham so:
            cov_cols: Standardized numeric covariate column names.
            pass_cols: Dummy and interaction column names passed as-is.
        Tra ve:
            Configured `ColumnTransformer` instance.
        Ngoai le:
            None.
        """
        num_pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        return ColumnTransformer(
            [
                ("num", num_pipe, cov_cols),
                ("pass", "passthrough", pass_cols),
            ],
            remainder="drop",
        )

    @staticmethod
    def compute_price_correlation(feats: pd.DataFrame) -> float:
        """Compute Pearson correlation between log_close and range.

        Tham so:
            feats: Ticker-level feature DataFrame.
        Tra ve:
            Pearson correlation coefficient, or NaN if unavailable.
        Ngoai le:
            None.
        """
        if "log_close" not in feats.columns:
            return np.nan
        sub = feats[["log_close", "median_pct"]].dropna()
        if (
            len(sub) < 2
            or float(sub["log_close"].std()) == 0.0
            or float(sub["median_pct"].std()) == 0.0
        ):
            return np.nan
        return float(sub["log_close"].corr(sub["median_pct"]))

    def compute_mean_cv_r2(
        self, pipe: Pipeline, design: pd.DataFrame, y: np.ndarray
    ) -> float:
        """Compute cross-validated R2 when enough tickers exist.

        Tham so:
            pipe: Unfitted regression `Pipeline` instance.
            design: Feature design DataFrame.
            y: Target array of per-ticker median ranges.
        Tra ve:
            Mean cross-validated R2 score, or NaN if < 4 tickers.
        Ngoai le:
            None.
        """
        if len(design) < 4:
            return np.nan
        n_splits = min(5, len(design) // 2)
        cv = KFold(
            n_splits=n_splits, shuffle=True, random_state=self.analyzer.seed
        )
        scores = cross_val_score(pipe, design, y, cv=cv, scoring="r2")
        return float(np.mean(scores))

    def controlled_gap_regression(self, df: pd.DataFrame) -> pd.DataFrame:
        """Estimate unadjusted OLS, controlled OLS, and Ridge gaps.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame comparing raw, OLS, and Ridge adjusted gaps.
        Ngoai le:
            ProjectError: If markets lack comparison groups or invalid.
        """
        gaps_df = (
            self.analyzer.differences(self.analyzer.group_levels(df))
            .dropna(subset=["chenh_dpt"])
            .set_index("market")
        )
        if gaps_df.empty:
            raise ProjectError(
                "controlled_gap_regression: no market has both groups"
            )
        markets = order_markets(gaps_df.index, self.analyzer.markets)
        feats = self.build_ticker_features(df)
        feats = feats[feats["market"].isin(markets)].reset_index(drop=True)
        cov_cols = [
            col
            for col in COVARIATE_CANDIDATES
            if col in feats.columns and bool(feats[col].notna().any())
        ]
        pass_cols: list[str] = []
        design_data: dict[str, pd.Series] = {}
        for mkt in markets:
            m_col, g_col = f"mkt_{mkt}", f"gap_{mkt}"
            in_mkt = (feats["market"] == mkt).astype(float)
            design_data[m_col] = in_mkt
            design_data[g_col] = in_mkt * feats["la_ca_hai"].astype(float)
            pass_cols.extend([m_col, g_col])
        for col in cov_cols:
            design_data[col] = feats[col]
        design = pd.DataFrame(design_data)
        y = feats["median_pct"].to_numpy(dtype=float)

        unadj = LinearRegression(fit_intercept=False).fit(
            design[pass_cols], y
        )
        unadj_coefs = dict(zip(pass_cols, unadj.coef_))

        # Use fit_intercept=False on OLS because `mkt_*` dummies span
        # the constant vector (avoiding dummy-variable collinearity).
        ols_pre = self.build_regression_preprocessor(cov_cols, pass_cols)
        ridge_pre = self.build_regression_preprocessor(cov_cols, pass_cols)
        ols_pipe = Pipeline(
            [("pre", ols_pre), ("reg", LinearRegression(fit_intercept=False))]
        )
        ridge_pipe = Pipeline(
            [("pre", ridge_pre), ("reg", Ridge(alpha=self.ridge_alpha))]
        )
        ols_pipe.fit(design, y)
        ridge_pipe.fit(design, y)

        ols_names = ols_pipe.named_steps["pre"].get_feature_names_out()
        rdg_names = ridge_pipe.named_steps["pre"].get_feature_names_out()
        ols_coefs = dict(zip(ols_names, ols_pipe.named_steps["reg"].coef_))
        rdg_coefs = dict(zip(rdg_names, ridge_pipe.named_steps["reg"].coef_))
        r2_ols = self.compute_mean_cv_r2(ols_pipe, design, y)
        r2_ridge = self.compute_mean_cv_r2(ridge_pipe, design, y)
        corr = self.compute_price_correlation(feats)
        labels = self.analyzer.market_labels
        cov_text = ", ".join(cov_cols)
        rows = [
            {
                "market": mkt,
                "nhan_san": labels.get(mkt, mkt),
                "so_ma": int((feats["market"] == mkt).sum()),
                "chenh_trung_vi_dpt": float(gaps_df.loc[mkt, "chenh_dpt"]),
                "chenh_ols_khong_kiem_soat_dpt": float(
                    unadj_coefs[f"gap_{mkt}"]
                ),
                "chenh_ols_co_kiem_soat_dpt": float(
                    ols_coefs[f"pass__gap_{mkt}"]
                ),
                "chenh_ridge_co_kiem_soat_dpt": float(
                    rdg_coefs[f"pass__gap_{mkt}"]
                ),
                "r2_cv_ols": r2_ols,
                "r2_cv_ridge": r2_ridge,
                "tuong_quan_gia_bien_do": corr,
                "bien_kiem_soat": cov_text,
            }
            for mkt in markets
        ]
        return pd.DataFrame(rows)

    def classify_group_behavior(self, df: pd.DataFrame) -> pd.DataFrame:
        """Run Stratified CV LogisticRegression classifying `ca_hai`.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            One-row DataFrame with CV ROC-AUC and balanced accuracy.
        Ngoai le:
            ProjectError: If either group has fewer than 2 tickers.
        """
        feats = self.build_ticker_features(df)
        y = feats["la_ca_hai"].to_numpy(dtype=int)
        min_count = min(int((y == 0).sum()), int((y == 1).sum()))
        if min_count < 2:
            raise ProjectError(
                "classify_group_behavior: at least 2 tickers per group needed"
            )
        num_cols = [
            col
            for col in CLASSIFIER_NUMERIC
            if col in feats.columns and bool(feats[col].notna().any())
        ]
        x_df = feats[num_cols + ["market"]]
        num_pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        pre = ColumnTransformer(
            [
                ("num", num_pipe, num_cols),
                ("cat", OneHotEncoder(handle_unknown="ignore"), ["market"]),
            ]
        )
        clf = Pipeline(
            [
                ("pre", pre),
                (
                    "clf",
                    LogisticRegression(
                        max_iter=1000,
                        class_weight="balanced",
                        random_state=self.analyzer.seed,
                    ),
                ),
            ]
        )
        n_splits = min(5, min_count)
        cv = StratifiedKFold(
            n_splits=n_splits, shuffle=True, random_state=self.analyzer.seed
        )
        roc_auc = float(
            np.mean(cross_val_score(clf, x_df, y, cv=cv, scoring="roc_auc"))
        )
        bal_acc = float(
            np.mean(
                cross_val_score(
                    clf, x_df, y, cv=cv, scoring="balanced_accuracy"
                )
            )
        )
        return pd.DataFrame(
            [
                {
                    "mo_hinh": "LogisticRegression",
                    "so_ma": int(len(feats)),
                    "so_fold": n_splits,
                    "roc_auc_tb": roc_auc,
                    "balanced_accuracy_tb": bal_acc,
                    "dac_trung_su_dung": ", ".join(num_cols + ["market"]),
                }
            ]
        )

    def summary_metrics(
        self,
        df: pd.DataFrame,
        top_market: str,
        reg: pd.DataFrame | None = None,
        cls_df: pd.DataFrame | None = None,
    ) -> dict[str, object]:
        """Build flat JSON-ready ML summary metrics for `tom_tat.json`.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            top_market: Exchange code with the largest descriptive gap.
            reg: Optional precomputed regression summary DataFrame.
            cls_df: Optional precomputed classifier summary DataFrame.
        Tra ve:
            Dictionary with OLS, Ridge, and LogisticRegression metrics.
        Ngoai le:
            ProjectError: If regression or classification fails.
        """
        reg_tbl = (
            reg if reg is not None else self.controlled_gap_regression(df)
        )
        cls_tbl = (
            cls_df
            if cls_df is not None
            else self.classify_group_behavior(df)
        )
        match = reg_tbl[reg_tbl["market"] == top_market]
        if match.empty:
            raise ProjectError(
                f"summary_metrics: market {top_market!r} missing in reg"
            )
        row = match.iloc[0]
        return {
            "ols_khong_kiem_soat_san_lon_nhat_dpt": round(
                float(row["chenh_ols_khong_kiem_soat_dpt"]), 4
            ),
            "ols_co_kiem_soat_san_lon_nhat_dpt": round(
                float(row["chenh_ols_co_kiem_soat_dpt"]), 4
            ),
            "ridge_co_kiem_soat_san_lon_nhat_dpt": round(
                float(row["chenh_ridge_co_kiem_soat_dpt"]), 4
            ),
            "ml_logistic_roc_auc": round(
                float(cls_tbl.iloc[0]["roc_auc_tb"]), 4
            ),
        }
