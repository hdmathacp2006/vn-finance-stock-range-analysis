"""Helper functions for the supervised machine learning pipelines."""
import numpy as np
import pandas as pd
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

from .lop_co_so import ProjectError


def has_values(sub: pd.DataFrame, col: str) -> bool:
    """Check that a column exists and holds at least one value.

    Tham so:
        sub: Session rows belonging to one ticker.
        col: Column name to test.
    Tra ve:
        True when the column exists and is not entirely missing.
    Ngoai le:
        None.
    """
    return col in sub.columns and bool(sub[col].notna().any())


def liquidity_features(sub: pd.DataFrame) -> dict[str, float]:
    """Compute optional volume, price, and up-session features.

    Tham so:
        sub: Session rows belonging to one ticker.
    Tra ve:
        Dictionary with the features available in `sub`.
    Ngoai le:
        None.
    """
    feats: dict[str, float] = {}
    if has_values(sub, "volume"):
        med_v = max(0.0, float(sub["volume"].median()))
        feats["log_volume_tv"] = float(np.log1p(med_v))
    if has_values(sub, "close"):
        med_c = max(0.0, float(sub["close"].median()))
        feats["log_close_tv"] = float(np.log1p(med_c))
    if has_values(sub, "close") and has_values(sub, "open"):
        feats["ty_le_tang_phien"] = float((sub["close"] > sub["open"]).mean())
    return feats


def summarize_ticker_features(
    market: str,
    group: str,
    ticker: str,
    sub: pd.DataFrame,
    both_key: str,
) -> dict[str, object]:
    """Compute behavioral and liquidity features for one ticker.

    Tham so:
        market: Exchange code string.
        group: Catalog group identifier (`ca_hai` or `chi_mot`).
        ticker: Stock ticker symbol.
        sub: Session rows belonging to the ticker.
        both_key: Group label for `ca_hai`.
    Tra ve:
        Dictionary of leak-free ticker-level features.
    Ngoai le:
        None.
    """
    rng_arr = sub["range_pct"].to_numpy(dtype=float)
    q1 = float(np.percentile(rng_arr, 25))
    q3 = float(np.percentile(rng_arr, 75))
    std_val = float(np.std(rng_arr, ddof=1)) if rng_arr.size > 1 else 0.0
    rec: dict[str, object] = {
        "ticker": str(ticker),
        "market": str(market),
        "group": str(group),
        "is_ca_hai": int(group == both_key),
        "median_pct": float(np.median(rng_arr)),
        "iqr_pct": q3 - q1,
        "std_pct": std_val,
        "so_phien": int(rng_arr.size),
        "log_so_phien": float(np.log1p(rng_arr.size)),
    }
    rec.update(liquidity_features(sub))
    return rec


def build_regression_design(
    feats: pd.DataFrame, markets: list[str]
) -> tuple[pd.DataFrame, list[str], list[str]]:
    """Construct regression design matrix with market and gap dummies.

    Tham so:
        feats: Ticker-level feature DataFrame.
        markets: Ordered list of market codes present in gaps table.
    Tra ve:
        Tuple `(design_df, numeric_control_cols, indicator_cols)`.
    Ngoai le:
        None.
    """
    num_cols = [
        c
        for c in ("log_volume_tv", "log_close_tv", "log_so_phien")
        if c in feats.columns
    ]
    design = feats[num_cols].copy()
    mkt_cols: list[str] = []
    gap_cols: list[str] = []
    for mkt in markets:
        m_col, g_col = f"mkt__{mkt}", f"gap__{mkt}"
        is_mkt = (feats["market"] == mkt).astype(float)
        design[m_col] = is_mkt
        design[g_col] = is_mkt * feats["is_ca_hai"].astype(float)
        mkt_cols.append(m_col)
        gap_cols.append(g_col)
    return design, num_cols, mkt_cols + gap_cols


def numeric_pipeline() -> Pipeline:
    """Build the median-impute and standardize pipeline.

    Tham so:
        None.
    Tra ve:
        Unfitted scikit-learn `Pipeline` for numeric columns.
    Ngoai le:
        None.
    """
    return Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )


def regression_preprocessor(
    num_cols: list[str], pass_cols: list[str]
) -> ColumnTransformer:
    """Build the regression preprocessor.

    Tham so:
        num_cols: Numeric control column names.
        pass_cols: Market and interaction indicator column names.
    Tra ve:
        `ColumnTransformer` scaling controls and passing indicators.
    Ngoai le:
        None.
    """
    return ColumnTransformer(
        [
            ("num", numeric_pipeline(), num_cols),
            ("ind", "passthrough", pass_cols),
        ]
    )


def mean_cv_r2(
    pipe: Pipeline, design: pd.DataFrame, y: np.ndarray, seed: int
) -> float:
    """Average cross-validated R-squared of a regression pipeline.

    Tham so:
        pipe: Unfitted regression pipeline.
        design: Design DataFrame.
        y: Target vector.
        seed: Deterministic random seed for K-Fold splits.
    Tra ve:
        Mean R-squared, or NaN when fewer than 4 tickers exist.
    Ngoai le:
        None.
    """
    if len(y) < 4:
        return float("nan")
    kf = KFold(n_splits=min(5, len(y) // 2), shuffle=True, random_state=seed)
    scores = cross_val_score(pipe, design, y, cv=kf, scoring="r2")
    return float(np.mean(scores))


def coefficient_map(pipe: Pipeline) -> dict[str, float]:
    """Map transformed feature names to fitted coefficients.

    Tham so:
        pipe: Fitted pipeline with `prep` and `reg` steps.
    Tra ve:
        Dictionary of feature name to coefficient.
    Ngoai le:
        None.
    """
    names = list(pipe.named_steps["prep"].get_feature_names_out())
    return dict(zip(names, pipe.named_steps["reg"].coef_))


def fit_and_score_regressors(
    design: pd.DataFrame,
    y: np.ndarray,
    num_cols: list[str],
    pass_cols: list[str],
    ridge_alpha: float,
    seed: int,
) -> dict[str, object]:
    """Fit unadjusted OLS, controlled OLS, and Ridge pipelines.

    Tham so:
        design: Design DataFrame built by `build_regression_design`.
        y: Target vector of per-ticker median ranges.
        num_cols: Numeric control column names.
        pass_cols: Market and interaction indicator column names.
        ridge_alpha: Positive L2 penalty strength for Ridge.
        seed: Deterministic random seed for K-Fold splits.
    Tra ve:
        Dictionary of coefficient maps and R-squared scores.
    Ngoai le:
        None.
    """
    unadj = LinearRegression(fit_intercept=False).fit(design[pass_cols], y)
    prep = regression_preprocessor(num_cols, pass_cols)
    steps = [("prep", prep), ("reg", LinearRegression(fit_intercept=False))]
    ols_pipe = Pipeline(steps).fit(design, y)
    ridge_steps = [("prep", prep), ("reg", Ridge(alpha=ridge_alpha))]
    ridge_pipe = Pipeline(ridge_steps).fit(design, y)
    return {
        "unadj_map": dict(zip(pass_cols, unadj.coef_)),
        "ols_map": coefficient_map(ols_pipe),
        "ridge_map": coefficient_map(ridge_pipe),
        "r2_ols_train": float(ols_pipe.score(design, y)),
        "r2_ols_cv": mean_cv_r2(ols_pipe, design, y, seed),
        "r2_ridge_cv": mean_cv_r2(ridge_pipe, design, y, seed),
    }


def top_feature_text(
    pipe: Pipeline,
    x_df: pd.DataFrame,
    y: np.ndarray,
    seed: int,
) -> str:
    """Rank features by permutation importance and format the top 3.

    Tham so:
        pipe: Fitted classifier pipeline.
        x_df: Feature DataFrame.
        y: Binary target array.
        seed: Deterministic random seed for permutation importance.
    Tra ve:
        Semicolon-separated `feature (importance)` text.
    Ngoai le:
        None.
    """
    perm = permutation_importance(
        pipe, x_df, y, scoring="roc_auc", n_repeats=10, random_state=seed
    )
    ranked = sorted(
        zip(x_df.columns, perm.importances_mean),
        key=lambda item: item[1],
        reverse=True,
    )[:3]
    return "; ".join(f"{col} ({imp:.3f})" for col, imp in ranked)


def evaluate_classifier_cv(
    name: str,
    estimator: object,
    x_df: pd.DataFrame,
    y: np.ndarray,
    num_cols: list[str],
    cat_cols: list[str],
    cv: StratifiedKFold,
    seed: int,
) -> dict[str, object]:
    """Cross-validate one classifier pipeline and rank top features.

    Tham so:
        name: Model display name string.
        estimator: Unfitted scikit-learn classifier instance.
        x_df: Feature DataFrame.
        y: Binary target array (`is_ca_hai`).
        num_cols: Numeric feature column names.
        cat_cols: Categorical feature column names.
        cv: StratifiedKFold splitter.
        seed: Deterministic random seed for permutation importance.
    Tra ve:
        Dictionary of CV ROC-AUC, balanced accuracy, and top-3 features.
    Ngoai le:
        None.
    """
    prep = ColumnTransformer(
        [
            ("num", numeric_pipeline(), num_cols),
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
        ]
    )
    pipe = Pipeline([("prep", prep), ("clf", estimator)])
    aucs = cross_val_score(pipe, x_df, y, cv=cv, scoring="roc_auc")
    accs = cross_val_score(pipe, x_df, y, cv=cv, scoring="balanced_accuracy")
    pipe.fit(x_df, y)
    return {
        "mo_hinh": name,
        "so_ma": int(len(x_df)),
        "so_fold": int(cv.n_splits),
        "roc_auc_tb": float(np.mean(aucs)),
        "roc_auc_dlc": float(np.std(aucs, ddof=1)) if len(aucs) > 1 else 0.0,
        "balanced_acc_tb": float(np.mean(accs)),
        "dac_trung_quan_trong_top3": top_feature_text(pipe, x_df, y, seed),
    }


CLASSIFIER_NUMERIC = (
    "median_pct",
    "iqr_pct",
    "std_pct",
    "log_so_phien",
    "log_volume_tv",
    "log_close_tv",
    "ty_le_tang_phien",
)


def build_classifiers(seed: int) -> tuple[tuple[str, object], ...]:
    """Create the unfitted group classifiers.

    Tham so:
        seed: Deterministic random seed shared by the models.
    Tra ve:
        Tuple of `(model_name, estimator)` pairs.
    Ngoai le:
        None.
    """
    forest = RandomForestClassifier(
        n_estimators=200, max_depth=4, min_samples_leaf=3, random_state=seed
    )
    return (
        (
            "LogisticRegression",
            LogisticRegression(max_iter=1000, random_state=seed),
        ),
        ("RandomForestClassifier", forest),
    )


def gap_regression_row(
    market: str,
    label: str,
    median_gap: float,
    fitted: dict[str, object],
    price_corr: float,
    controls: list[str],
) -> dict[str, object]:
    """Assemble one market row of the controlled-gap table.

    Tham so:
        market: Exchange code string.
        label: Display label of the exchange.
        median_gap: Signed two-level median gap in percentage points.
        fitted: Output of `fit_and_score_regressors`.
        price_corr: Correlation of log price and median range.
        controls: Numeric control column names.
    Tra ve:
        Dictionary of unadjusted, controlled, and Ridge gaps.
    Ngoai le:
        None.
    """
    unadj = float(fitted["unadj_map"].get(f"gap__{market}", np.nan))
    ols = float(fitted["ols_map"].get(f"ind__gap__{market}", np.nan))
    ridge = float(fitted["ridge_map"].get(f"ind__gap__{market}", np.nan))
    return {
        "market": market,
        "nhan_san": label,
        "chenh_trung_vi_dpt": median_gap,
        "chenh_ols_khong_kiem_soat_dpt": unadj,
        "chenh_ols_co_kiem_soat_dpt": ols,
        "thay_doi_ols_dpt": ols - unadj,
        "chenh_ridge_co_kiem_soat_dpt": ridge,
        "r2_ols_huan_luyen": fitted["r2_ols_train"],
        "r2_ols_cv": fitted["r2_ols_cv"],
        "r2_ridge_cv": fitted["r2_ridge_cv"],
        "tuong_quan_gia_bien_do": price_corr,
        "bien_kiem_soat": ", ".join(controls),
    }


def gap_regression_rows(
    markets: list[str],
    gaps_df: pd.DataFrame,
    labels: dict[str, str],
    fitted: dict[str, object],
    feats: pd.DataFrame,
    controls: list[str],
) -> list[dict[str, object]]:
    """Assemble the controlled-gap rows for every market.

    Tham so:
        markets: Ordered exchange codes.
        gaps_df: Market gaps table indexed by `market`.
        labels: Mapping of exchange code to display label.
        fitted: Output of `fit_and_score_regressors`.
        feats: Ticker-level feature DataFrame.
        controls: Numeric control column names.
    Tra ve:
        List of row dictionaries, one per market.
    Ngoai le:
        None.
    """
    corr = float("nan")
    if "log_close_tv" in feats.columns:
        corr = float(feats["log_close_tv"].corr(feats["median_pct"]))
    return [
        gap_regression_row(
            mkt,
            labels.get(mkt, mkt),
            float(gaps_df.loc[mkt, "chenh_dpt"]),
            fitted,
            corr,
            controls,
        )
        for mkt in markets
    ]


def class_targets(feats: pd.DataFrame) -> tuple[np.ndarray, int]:
    """Extract the binary target and the smaller class size.

    Tham so:
        feats: Ticker-level feature DataFrame.
    Tra ve:
        Tuple of the `is_ca_hai` array and the minimum class count.
    Ngoai le:
        ProjectError: If either class has fewer than 2 tickers.
    """
    y = feats["is_ca_hai"].to_numpy(dtype=int)
    counts = np.bincount(y)
    if counts.size < 2 or int(counts.min()) < 2:
        raise ProjectError(
            "classify_group_behavior: need >= 2 tickers per group"
        )
    return y, int(counts.min())
