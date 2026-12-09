"""Headline metrics assembled from the specialised analysis modules."""
import pandas as pd

from .lop_co_so import ProjectError
from .phan_tich_hoc_may import ExplanatoryModeler
from .phan_tich_khong_giam_sat import run_unsupervised_analysis
from .phan_tich_mo_ta import DescriptiveRangeAnalyzer
from .phan_tich_sql import run_sql_analysis
from .phan_tich_thong_ke import run_statistical_inference

UNSUPERVISED_KEYS = (
    "pca_phuong_sai_2d",
    "so_cum_toi_uu",
    "silhouette_phan_cum",
    "silhouette_hac_phan_cum",
    "kmeans_hac_ari",
)


def round_or_none(value: object, digits: int = 4) -> float | None:
    """Round a numeric value, mapping missing values to `None`.

    Tham so:
        value: Number or missing marker (`NaN`, `None`).
        digits: Number of decimal places kept.
    Tra ve:
        Rounded float, or `None` when the value is missing.
    Ngoai le:
        None.
    """
    if value is None or pd.isna(value):
        return None
    return round(float(value), digits)


def gap_columns(gaps: pd.DataFrame) -> dict[str, object]:
    """Convert the per-market signed gaps into flat metric keys.

    Tham so:
        gaps: Market gaps table with `market` and `chenh_dpt`.
    Tra ve:
        Dictionary of `chenh_<market>_dpt` values.
    Ngoai le:
        None.
    """
    return {
        f"chenh_{str(row['market']).lower()}_dpt": round(
            float(row["chenh_dpt"]), 4
        )
        for _, row in gaps.iterrows()
    }


def headline_fields(
    valid: pd.DataFrame, med_both: float, med_one: float, top: pd.Series
) -> dict[str, object]:
    """Build the headline metrics of the analytical question.

    Tham so:
        valid: Validated cleaned session-level DataFrame.
        med_both: Median range of the `ca_hai` group.
        med_one: Median range of the `chi_mot` group.
        top: Market row with the largest absolute gap.
    Tra ve:
        Dictionary of counts, group medians, and the largest gap.
    Ngoai le:
        None.
    """
    return {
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


def descriptive_metrics(
    analyzer: DescriptiveRangeAnalyzer, valid: pd.DataFrame
) -> tuple[dict[str, object], pd.Series]:
    """Compute group medians and per-market gaps.

    Tham so:
        analyzer: Descriptive analyzer carrying the configuration.
        valid: Validated cleaned session-level DataFrame.
    Tra ve:
        Tuple of the metric dictionary and the largest-gap market row.
    Ngoai le:
        ProjectError: If a comparison group is missing.
    """
    summary = analyzer.summarize(valid, ["group"]).set_index("group")
    both, one = analyzer.GROUP_BOTH, analyzer.GROUP_ONE
    if both not in summary.index or one not in summary.index:
        raise ProjectError(
            "tra_loi_cau_hoi: missing ca_hai or chi_mot group"
        )
    med_both = float(summary.loc[both, "median_pct"])
    med_one = float(summary.loc[one, "median_pct"])
    gaps = analyzer.market_gaps(valid)
    top = gaps.loc[int(gaps["chenh_tuyet_doi_dpt"].idxmax())]
    result = headline_fields(valid, med_both, med_one, top)
    result.update(gap_columns(gaps))
    return result, top


def inference_metrics(
    analyzer: DescriptiveRangeAnalyzer,
    valid: pd.DataFrame,
    market: str,
) -> dict[str, object]:
    """Compute test statistics for the market with the largest gap.

    Tham so:
        analyzer: Descriptive analyzer carrying the configuration.
        valid: Validated cleaned session-level DataFrame.
        market: Exchange code of the largest-gap market.
    Tra ve:
        Dictionary of p-values, effect size, and bootstrap interval.
    Ngoai le:
        ProjectError: If inference cannot be computed.
    """
    inf_df = run_statistical_inference(valid, analyzer)
    row = inf_df[inf_df["market"] == market].iloc[0]
    return {
        "p_value_san_lon_nhat": round(float(row["p_value"]), 6),
        "p_holm_san_lon_nhat": round(float(row["p_holm"]), 6),
        "cliffs_delta_san_lon_nhat": round(float(row["cliffs_delta"]), 4),
        "ci95_san_lon_nhat_thap_dpt": round(float(row["ci_thap_95"]), 4),
        "ci95_san_lon_nhat_cao_dpt": round(float(row["ci_cao_95"]), 4),
    }


def regression_metrics(
    modeler: ExplanatoryModeler, valid: pd.DataFrame, market: str
) -> dict[str, object]:
    """Compute controlled-gap regression metrics for one market.

    Tham so:
        modeler: Explanatory modeler bound to the analyzer.
        valid: Validated cleaned session-level DataFrame.
        market: Exchange code of the largest-gap market.
    Tra ve:
        Dictionary of OLS, Ridge gaps and price-range correlation.
    Ngoai le:
        ProjectError: If the regression cannot be fitted.
    """
    reg_df = modeler.controlled_gap_regression(valid)
    row = reg_df[reg_df["market"] == market].iloc[0]
    return {
        "chenh_ols_goc_san_lon_nhat_dpt": round(
            float(row["chenh_ols_khong_kiem_soat_dpt"]), 4
        ),
        "chenh_ols_kiem_soat_san_lon_nhat_dpt": round(
            float(row["chenh_ols_co_kiem_soat_dpt"]), 4
        ),
        "chenh_ridge_kiem_soat_san_lon_nhat_dpt": round(
            float(row["chenh_ridge_co_kiem_soat_dpt"]), 4
        ),
        "tuong_quan_gia_bien_do": round_or_none(
            row["tuong_quan_gia_bien_do"]
        ),
    }


def classification_metrics(
    modeler: ExplanatoryModeler, valid: pd.DataFrame
) -> dict[str, object]:
    """Compute cross-validated AUC of the group classifiers.

    Tham so:
        modeler: Explanatory modeler bound to the analyzer.
        valid: Validated cleaned session-level DataFrame.
    Tra ve:
        Dictionary of AUC values, or `None` values if unavailable.
    Ngoai le:
        None.
    """
    try:
        cls_df = modeler.classify_group_behavior(valid)
        cls_df = cls_df.set_index("mo_hinh")
        return {
            "auc_phan_loai_logreg": round(
                float(cls_df.loc["LogisticRegression", "roc_auc_tb"]), 4
            ),
            "auc_phan_loai_rf": round(
                float(
                    cls_df.loc["RandomForestClassifier", "roc_auc_tb"]
                ),
                4,
            ),
        }
    except ProjectError:
        return {"auc_phan_loai_logreg": None, "auc_phan_loai_rf": None}


def unsupervised_metrics(
    analyzer: DescriptiveRangeAnalyzer, valid: pd.DataFrame
) -> dict[str, object]:
    """Compute PCA and clustering headline metrics.

    Tham so:
        analyzer: Descriptive analyzer carrying the configuration.
        valid: Validated cleaned session-level DataFrame.
    Tra ve:
        Dictionary of PCA variance and clustering scores, or `None`.
    Ngoai le:
        None.
    """
    try:
        res = run_unsupervised_analysis(valid, analyzer)
    except ProjectError:
        return dict.fromkeys(UNSUPERVISED_KEYS)
    scores, prof = res["pca_diem"], res["phan_cum"]
    var_2d = float(
        scores["pc1_ty_le_phuong_sai"].iloc[0]
        + scores["pc2_ty_le_phuong_sai"].iloc[0]
    )
    return {
        "pca_phuong_sai_2d": round(var_2d, 4),
        "so_cum_toi_uu": int(prof["k_toi_uu"].iloc[0]),
        "silhouette_phan_cum": round(
            float(prof["silhouette_score"].iloc[0]), 4
        ),
        "silhouette_hac_phan_cum": round_or_none(
            prof["silhouette_hac_avg"].iloc[0]
        ),
        "kmeans_hac_ari": round(float(prof["kmeans_hac_ari"].iloc[0]), 4),
    }


def sql_metrics(
    analyzer: DescriptiveRangeAnalyzer,
    valid: pd.DataFrame,
    market: str,
) -> dict[str, object]:
    """Cross-check session counts and high-range share with SQL.

    Tham so:
        analyzer: Descriptive analyzer carrying the configuration.
        valid: Validated cleaned session-level DataFrame.
        market: Exchange code of the largest-gap market.
    Tra ve:
        Dictionary of the SQL session count and weighted share.
    Ngoai le:
        ProjectError: If the SQL profile cannot be computed.
    """
    profile = run_sql_analysis(valid, analyzer)["ho_so_san_nhom"]
    top = profile[profile["market"] == market]
    weighted = float(
        (top["ty_le_phien_bien_do_cao_pct"] * top["so_phien_sql"]).sum()
        / top["so_phien_sql"].sum()
    )
    return {
        "sql_so_phien_doi_chieu": int(profile["so_phien_sql"].sum()),
        "ty_le_phien_bien_do_cao_san_lon_nhat_pct": round(weighted, 4),
    }
