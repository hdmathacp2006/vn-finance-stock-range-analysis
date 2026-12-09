"""Unsupervised PCA scree, 2D projection, K-Means, and HAC checks."""
import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .lop_co_so import ProjectError
from .phan_tich_hoc_may import ExplanatoryModeler
from .phan_tich_mo_ta import DescriptiveRangeAnalyzer


def evaluate_single_k(
    scaled: np.ndarray, k: int, seed: int
) -> tuple[dict[str, float] | None, np.ndarray]:
    """Fit K-Means and average-linkage HAC for one cluster count.

    Tham so:
        scaled: Standardized feature matrix `(n_tickers, d)`.
        k: Candidate number of clusters (`>= 2`).
        seed: Deterministic random seed for K-Means.
    Tra ve:
        Tuple `(diagnostic_row_or_none, kmeans_labels)`.
    Ngoai le:
        None.
    """
    km = KMeans(n_clusters=k, n_init=10, random_state=seed)
    km_labels = km.fit_predict(scaled)
    if len(set(km_labels)) < 2:
        return None, km_labels
    sil_km = float(silhouette_score(scaled, km_labels))
    hac = AgglomerativeClustering(n_clusters=k, linkage="average")
    hac_labels = hac.fit_predict(scaled)
    sil_hac = (
        float(silhouette_score(scaled, hac_labels))
        if len(set(hac_labels)) >= 2
        else np.nan
    )
    row = {
        "k": int(k),
        "inertia": float(km.inertia_),
        "silhouette_kmeans": sil_km,
        "silhouette_hac_avg": sil_hac,
        "kmeans_hac_ari": float(adjusted_rand_score(km_labels, hac_labels)),
    }
    return row, km_labels


def median_or_nan(sub: pd.DataFrame, col: str) -> float:
    """Return the median of a column, or NaN when it is absent.

    Tham so:
        sub: DataFrame holding ticker features.
        col: Column name to summarize.
    Tra ve:
        Median as float, or NaN if the column does not exist.
    Ngoai le:
        None.
    """
    return float(sub[col].median()) if col in sub.columns else np.nan


def summarize_cluster_row(
    cid: int,
    sub: pd.DataFrame,
    best_row: dict[str, float],
    market_labels: dict[str, str],
) -> dict[str, object]:
    """Build one cluster profile summary dictionary.

    Tham so:
        cid: Ordered cluster identifier (`0..k-1`).
        sub: Ticker feature rows belonging to cluster `cid`.
        best_row: Diagnostic metrics dictionary for the optimal `K`.
        market_labels: Mapping from exchange codes to display labels.
    Tra ve:
        Dictionary summarizing cluster size, group ratio, and medians.
    Ngoai le:
        None.
    """
    top_mkt = str(sub["market"].mode().iloc[0])
    return {
        "cum_id": int(cid),
        "so_ma": int(len(sub)),
        "ty_le_ca_hai": float(sub["is_ca_hai"].mean()),
        "trung_vi_bien_do_dpt": float(sub["median_pct"].median()),
        "trung_vi_log_close": median_or_nan(sub, "log_close_tv"),
        "trung_vi_log_volume": median_or_nan(sub, "log_volume_tv"),
        "san_chu_dao": market_labels.get(top_mkt, top_mkt),
        "k_toi_uu": int(best_row["k"]),
        "silhouette_score": float(best_row["silhouette_kmeans"]),
        "silhouette_hac_avg": float(best_row["silhouette_hac_avg"]),
        "kmeans_hac_ari": float(best_row["kmeans_hac_ari"]),
        "inertia": float(best_row["inertia"]),
    }


def varying_columns(feats: pd.DataFrame, candidates: list[str]) -> list[str]:
    """Keep candidate columns that have at least 2 varying values.

    Tham so:
        feats: Ticker-level feature DataFrame.
        candidates: Candidate feature column names.
    Tra ve:
        Candidate names with a non-constant numeric series.
    Ngoai le:
        None.
    """
    kept: list[str] = []
    for col in candidates:
        vals = pd.to_numeric(feats[col], errors="coerce").dropna()
        if len(vals) >= 2 and float(vals.std(ddof=0)) > 1e-12:
            kept.append(col)
    return kept


def build_scores_frame(
    feats: pd.DataFrame, coords: np.ndarray, var_ratio: np.ndarray
) -> pd.DataFrame:
    """Assemble the per-ticker PCA score table.

    Tham so:
        feats: Ticker-level feature DataFrame.
        coords: PCA coordinates `(n_tickers, 2)`.
        var_ratio: Explained variance ratios of the two components.
    Tra ve:
        Score DataFrame sorted by market and ticker.
    Ngoai le:
        None.
    """
    scores = pd.DataFrame(
        {
            "ticker": feats["ticker"].astype(str),
            "market": feats["market"].astype(str),
            "group": feats["group"].astype(str),
            "median_pct": feats["median_pct"].astype(float),
            "pc1": coords[:, 0].astype(float),
            "pc2": coords[:, 1].astype(float),
            "pc1_ty_le_phuong_sai": float(var_ratio[0]),
            "pc2_ty_le_phuong_sai": float(var_ratio[1]),
        }
    )
    return scores.sort_values(["market", "ticker"]).reset_index(drop=True)


def build_loadings_frame(used_cols: list[str], pca: PCA) -> pd.DataFrame:
    """Assemble the PCA loading table of the first two components.

    Tham so:
        used_cols: Feature names used in the projection.
        pca: Fitted two-component PCA model.
    Tra ve:
        Loading DataFrame sorted by 2D magnitude.
    Ngoai le:
        None.
    """
    pc1_load, pc2_load = pca.components_[0], pca.components_[1]
    loadings = pd.DataFrame(
        {
            "dac_trung": used_cols,
            "pc1": pc1_load.astype(float),
            "pc2": pc2_load.astype(float),
            "do_lon_2d": np.hypot(pc1_load, pc2_load).astype(float),
        }
    )
    return loadings.sort_values("do_lon_2d", ascending=False).reset_index(
        drop=True
    )


def relabel_by_median(feats: pd.DataFrame, raw: np.ndarray) -> pd.DataFrame:
    """Attach cluster ids ordered by ascending median range.

    Tham so:
        feats: Ticker-level feature DataFrame.
        raw: Raw K-Means labels aligned with `feats`.
    Tra ve:
        Copy of `feats` with an ordered `cum_id` column.
    Ngoai le:
        None.
    """
    assigned = feats.copy()
    assigned["_raw"] = raw
    medians = assigned.groupby("_raw")["median_pct"].median()
    order = medians.sort_values().index.tolist()
    mapping = {old: idx for idx, old in enumerate(order)}
    assigned["cum_id"] = assigned["_raw"].map(mapping)
    return assigned.drop(columns=["_raw"])


class UnsupervisedRangeAnalyzer:
    """Apply PCA and K-Means/HAC clustering on ticker features."""

    FEATURE_CANDIDATES = (
        "median_pct",
        "iqr_pct",
        "std_pct",
        "log_so_phien",
        "log_volume_tv",
        "log_close_tv",
        "ty_le_tang_phien",
    )

    def __init__(self, analyzer: DescriptiveRangeAnalyzer) -> None:
        """Initialize unsupervised analyzer via composition.

        Tham so:
            analyzer: DescriptiveRangeAnalyzer with config and seed.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `analyzer` is invalid.
        """
        if not isinstance(analyzer, DescriptiveRangeAnalyzer):
            raise ProjectError("UnsupervisedRangeAnalyzer: invalid analyzer")
        self.analyzer = analyzer
        self.modeler = ExplanatoryModeler(analyzer)
        self._max_clusters = int(
            analyzer.analysis_cfg.get("so_cum_toi_da", 4)
        )

    @property
    def max_clusters(self) -> int:
        """Return the upper bound on K for K-Means model selection.

        Tham so:
            None.
        Tra ve:
            Integer >= 2 controlling candidate cluster counts.
        Ngoai le:
            None.
        """
        return self._max_clusters

    def __repr__(self) -> str:
        """Return an unambiguous string representation."""
        return (
            f"{type(self).__name__}("
            f"max_clusters={self.max_clusters}, seed={self.analyzer.seed})"
        )

    def prepare_feature_matrix(
        self, df: pd.DataFrame
    ) -> tuple[pd.DataFrame, list[str], np.ndarray]:
        """Build ticker features and standardize non-constant columns.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Tuple `(feats_df, used_feature_cols, scaled_matrix)`.
        Ngoai le:
            ProjectError: If fewer than 3 tickers or < 2 varying cols.
        """
        feats = self.modeler.build_ticker_features(df)
        if len(feats) < 3:
            raise ProjectError(
                "unsupervised: need at least 3 tickers for PCA/KMeans"
            )
        candidates = [c for c in self.FEATURE_CANDIDATES if c in feats.columns]
        used_cols = varying_columns(feats, candidates)
        if len(used_cols) < 2:
            raise ProjectError(
                "unsupervised: need >= 2 varying feature columns"
            )
        prep = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        return feats, used_cols, prep.fit_transform(feats[used_cols])

    def pca_scree_table(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute full SVD/PCA singular values and cumulative variance.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame with PC index, singular value, ratio, and cumsum.
        Ngoai le:
            ProjectError: If inputs fail PCA feature requirements.
        """
        _, _, scaled = self.prepare_feature_matrix(df)
        pca = PCA(random_state=self.analyzer.seed).fit(scaled)
        ratios = pca.explained_variance_ratio_.astype(float)
        return pd.DataFrame(
            {
                "pc": [f"PC{i + 1}" for i in range(len(ratios))],
                "gia_tri_ky_di": pca.singular_values_.astype(float),
                "ty_le_phuong_sai": ratios,
                "phuong_sai_tich_luy": np.cumsum(ratios).astype(float),
            }
        )

    def pca_projection(
        self, df: pd.DataFrame
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Project ticker behavioral profiles onto two principal axes.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Tuple `(scores_df, loadings_df)` with PCA coordinates and
            feature component loadings.
        Ngoai le:
            ProjectError: If inputs fail PCA feature requirements.
        """
        feats, used_cols, scaled = self.prepare_feature_matrix(df)
        pca = PCA(n_components=2, random_state=self.analyzer.seed)
        coords = pca.fit_transform(scaled)
        scores_df = build_scores_frame(
            feats, coords, pca.explained_variance_ratio_
        )
        return scores_df, build_loadings_frame(used_cols, pca)

    def evaluate_k_candidates(
        self, scaled: np.ndarray
    ) -> tuple[list[dict[str, float]], dict[int, np.ndarray]]:
        """Evaluate K-Means and average-linkage HAC across candidate K.

        Tham so:
            scaled: Standardized feature matrix `(n_tickers, d)`.
        Tra ve:
            Tuple `(diagnostic_rows, kmeans_label_map)`.
        Ngoai le:
            ProjectError: If fewer than 3 rows or no valid split exists.
        """
        k_upper = min(self._max_clusters, len(scaled) - 1)
        if k_upper < 2:
            raise ProjectError(
                "cluster_behavior: need at least 3 tickers for clustering"
            )
        rows: list[dict[str, float]] = []
        label_map: dict[int, np.ndarray] = {}
        for k in range(2, k_upper + 1):
            row, labels = evaluate_single_k(scaled, k, self.analyzer.seed)
            if row is not None:
                rows.append(row)
                label_map[k] = labels
        if not rows:
            raise ProjectError(
                "cluster_behavior: unable to form >= 2 distinct clusters"
            )
        return rows, label_map

    def clustering_diagnostics(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute K-Means inertia/silhouette and HAC diagnostics by K.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame of elbow inertia, silhouettes, and ARI per K.
        Ngoai le:
            ProjectError: If ticker count or features are insufficient.
        """
        _, _, scaled = self.prepare_feature_matrix(df)
        rows, _ = self.evaluate_k_candidates(scaled)
        return pd.DataFrame(rows).sort_values("k").reset_index(drop=True)

    def cluster_behavior(
        self, df: pd.DataFrame
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Cluster tickers with K-Means and cross-check with HAC.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Tuple `(profile_df, assignments_df)` sorted by median.
        Ngoai le:
            ProjectError: If ticker count or features are insufficient.
        """
        feats, _, scaled = self.prepare_feature_matrix(df)
        diag_rows, label_map = self.evaluate_k_candidates(scaled)
        best_row = max(diag_rows, key=lambda r: r["silhouette_kmeans"])
        assigned = relabel_by_median(feats, label_map[int(best_row["k"])])
        rows = [
            summarize_cluster_row(
                cid, sub, best_row, self.analyzer.market_labels
            )
            for cid, sub in assigned.groupby("cum_id", sort=True)
        ]
        profile_df = pd.DataFrame(rows).sort_values("cum_id")
        assigned = assigned.sort_values(["cum_id", "market", "ticker"])
        return profile_df.reset_index(drop=True), assigned.reset_index(
            drop=True
        )


def run_unsupervised_analysis(
    df: pd.DataFrame,
    analyzer: DescriptiveRangeAnalyzer | None = None,
) -> dict[str, pd.DataFrame]:
    """Run PCA projection, scree table, and K-Means/HAC clustering.

    Tham so:
        df: Cleaned session-level stock DataFrame.
        analyzer: Optional base descriptive analyzer instance.
    Tra ve:
        Dictionary with `pca_diem`, `pca_tai_trong`, `pca_scree`,
        `phan_cum`, `gan_cum`, and `chan_doan_cum`.
    Ngoai le:
        ProjectError: If inputs fail PCA/clustering requirements.
    """
    base = (
        analyzer
        if analyzer is not None
        else DescriptiveRangeAnalyzer.from_config_path()
    )
    unsup = UnsupervisedRangeAnalyzer(base)
    scores_df, loadings_df = unsup.pca_projection(df)
    profile_df, assigned_df = unsup.cluster_behavior(df)
    return {
        "pca_diem": scores_df,
        "pca_tai_trong": loadings_df,
        "pca_scree": unsup.pca_scree_table(df),
        "phan_cum": profile_df,
        "gan_cum": assigned_df,
        "chan_doan_cum": unsup.clustering_diagnostics(df),
    }
