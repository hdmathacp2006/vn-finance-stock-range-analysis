"""DS100 2x2 unsupervised dashboard: Scree, PCA biplot, K selection."""
from collections.abc import Callable
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .bieu_do_phong_cach import (
    COLOR_BOTH,
    COLOR_ONE,
    MARKET_COLORS,
    add_ds100_caption,
    apply_ds100_style,
    draw_group_exchange_scatter,
)
from .phan_tich_khong_giam_sat import UnsupervisedRangeAnalyzer
from .phan_tich_mo_ta import DescriptiveRangeAnalyzer


LOADING_ARROW = {
    "arrowstyle": "->",
    "color": "#222222",
    "lw": 1.3,
    "alpha": 0.85,
}
LOADING_LABEL_BOX = {
    "boxstyle": "round,pad=0.14",
    "fc": "white",
    "ec": "none",
    "alpha": 0.78,
}
SILHOUETTE_SPECS = (
    ("silhouette_kmeans", COLOR_BOTH, "s", 2.0, "K-Means"),
    ("silhouette_hac_avg", COLOR_ONE, "^", 1.8, "HAC (avg)"),
)


def annotate_scree(
    ax: plt.Axes, bars: object, pct: np.ndarray, cum: np.ndarray
) -> None:
    """Label scree bars and call out the first two components.

    Tham so:
        ax: Target Matplotlib Axes for the scree plot.
        bars: Bar container returned by `ax.bar`.
        pct: Variance ratio per component in percent.
        cum: Cumulative variance ratio in percent.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    for bar, val in zip(bars, pct):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + 1.5,
            f"{val:.1f}%",
            ha="center",
            va="bottom",
            fontsize=7.6,
        )
    if len(cum) >= 2:
        ax.annotate(
            f"2 PC dau: {cum[1]:.1f}%",
            xy=(1.0, cum[1]),
            xytext=(min(len(pct) - 1, 1.3), max(20.0, cum[1] - 14.0)),
            fontsize=8.0,
            color=COLOR_ONE,
            fontweight="bold",
            arrowprops={"arrowstyle": "->", "color": COLOR_ONE, "lw": 1.1},
        )


def draw_scree_panel(ax: plt.Axes, scree_df: pd.DataFrame) -> None:
    """Draw PCA variance ratio bars and cumulative explained curve.

    Tham so:
        ax: Target Matplotlib Axes for the scree plot.
        scree_df: DataFrame returned by `pca_scree_table`.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    x = np.arange(len(scree_df), dtype=float)
    pct = 100.0 * scree_df["ty_le_phuong_sai"].to_numpy(dtype=float)
    cum = 100.0 * scree_df["phuong_sai_tich_luy"].to_numpy(dtype=float)
    bars = ax.bar(
        x, pct, width=0.56, color=COLOR_BOTH, alpha=0.80,
        label="Phuong sai tung PC (%)",
    )
    ax.plot(
        x, cum, color=COLOR_ONE, marker="o", linewidth=2.0,
        label="Tich luy (%)",
    )
    annotate_scree(ax, bars, pct, cum)
    ax.set_xticks(x)
    ax.set_xticklabels(scree_df["pc"].tolist())
    ax.set_ylim(0.0, 112.0)
    ax.set_xlabel("Thanh phan chinh (SVD)")
    ax.set_ylabel("Ty le phuong sai giai thich (%)")
    ax.set_title("Scree plot: Phuong sai giai thich theo PC")
    ax.legend(loc="center right", fontsize=7.6, frameon=False)
    apply_ds100_style(ax, grid_axis="y")


def draw_one_loading(
    ax: plt.Axes, lrow: pd.Series, arrow_scale: float
) -> None:
    """Draw one feature loading arrow with its text label.

    Tham so:
        ax: Target Matplotlib Axes for the biplot.
        lrow: Loading row with `pc1`, `pc2`, and `dac_trung`.
        arrow_scale: Scale factor applied to the loading vector.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    dx = float(lrow["pc1"]) * arrow_scale
    dy = float(lrow["pc2"]) * arrow_scale
    ax.annotate(
        "", xy=(dx, dy), xytext=(0.0, 0.0), arrowprops=LOADING_ARROW
    )
    ax.text(
        dx * 1.15,
        dy * 1.15,
        str(lrow["dac_trung"]),
        fontsize=7.6,
        color="#222222",
        ha="center",
        va="center",
        clip_on=True,
        bbox=LOADING_LABEL_BOX,
    )


def draw_loading_arrows(
    ax: plt.Axes, scores_df: pd.DataFrame, loadings_df: pd.DataFrame
) -> None:
    """Overlay top-3 feature loading vectors onto the 2D PCA biplot.

    Tham so:
        ax: Target Matplotlib Axes for the biplot.
        scores_df: PCA 2D coordinate DataFrame.
        loadings_df: Feature loading vectors table.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    max_x = max(1.0, float(np.max(np.abs(scores_df["pc1"].to_numpy()))))
    max_y = max(1.0, float(np.max(np.abs(scores_df["pc2"].to_numpy()))))
    pos_y = max(1.0, float(np.max(scores_df["pc2"].to_numpy())))
    arrow_scale = 0.65 * min(max_x, max_y, pos_y)
    for _, lrow in loadings_df.head(3).iterrows():
        draw_one_loading(ax, lrow, arrow_scale)


def draw_biplot_panel(
    ax: plt.Axes,
    analyzer: DescriptiveRangeAnalyzer,
    scores_df: pd.DataFrame,
    loadings_df: pd.DataFrame,
) -> None:
    """Draw 2D PCA score scatter and top-3 feature loading vectors.

    Tham so:
        ax: Target Matplotlib Axes for the biplot.
        analyzer: Base descriptive analyzer with market labels.
        scores_df: PCA 2D ticker coordinate table.
        loadings_df: Feature loading vectors table.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    var1 = 100.0 * float(scores_df["pc1_ty_le_phuong_sai"].iloc[0])
    var2 = 100.0 * float(scores_df["pc2_ty_le_phuong_sai"].iloc[0])
    draw_group_exchange_scatter(
        ax,
        analyzer,
        scores_df,
        "pc1",
        "pc2",
        size=48,
        short_group_labels=True,
    )
    draw_loading_arrows(ax, scores_df, loadings_df)
    ax.axhline(0.0, color="#999999", linestyle=":", linewidth=0.9)
    ax.axvline(0.0, color="#999999", linestyle=":", linewidth=0.9)
    ax.set_xlabel(f"PC1 ({var1:.1f}% phuong sai)")
    ax.set_ylabel(f"PC2 ({var2:.1f}% phuong sai)")
    ax.set_title("Biplot PCA 2D theo nhom danh muc va san")
    ax.legend(loc="best", fontsize=7.2, frameon=False, ncol=2)
    apply_ds100_style(ax, grid_axis="both")


def draw_silhouette_subpanel(
    ax: plt.Axes, diag_df: pd.DataFrame, best_k: int
) -> None:
    """Draw K-Means and HAC Silhouette curves on one y-axis.

    Tham so:
        ax: Top stacked Matplotlib Axes for Silhouette scores.
        diag_df: DataFrame returned by `clustering_diagnostics`.
        best_k: Optimal cluster count selected by Silhouette.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    ks = diag_df["k"].to_numpy(dtype=int)
    for col, color, marker, lw, label in SILHOUETTE_SPECS:
        ax.plot(
            ks, diag_df[col].to_numpy(dtype=float), color=color,
            marker=marker, linewidth=lw, label=label,
        )
    ax.axvline(
        best_k, color=MARKET_COLORS[0], linestyle=":", linewidth=1.5,
        label=f"K*={best_k}",
    )
    ax.set(
        xticks=ks,
        ylim=(-0.05, 1.0),
        ylabel="Silhouette",
        title="Chon K: Silhouette (tren) & Elbow Inertia (duoi)",
    )
    ax.tick_params(labelbottom=False)
    ax.legend(loc="best", fontsize=7.4, frameon=False, ncol=3)
    apply_ds100_style(ax, grid_axis="both")


def draw_elbow_subpanel(
    ax: plt.Axes, diag_df: pd.DataFrame, best_k: int
) -> None:
    """Draw K-Means elbow inertia on its own single-unit y-axis.

    Tham so:
        ax: Bottom stacked Matplotlib Axes for K-Means inertia.
        diag_df: DataFrame returned by `clustering_diagnostics`.
        best_k: Optimal cluster count selected by Silhouette.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    ks = diag_df["k"].to_numpy(dtype=int)
    inertia = diag_df["inertia"].to_numpy(dtype=float)
    ax.plot(
        ks, inertia, color="#444444", marker="o", linestyle="--",
        linewidth=1.8, label="Inertia K-Means",
    )
    ax.axvline(best_k, color=MARKET_COLORS[0], linestyle=":", linewidth=1.5)
    y_top = max(1.0, float(np.max(inertia)) * 1.18)
    ax.set(
        xticks=ks,
        ylim=(0.0, y_top),
        xlabel="So cum K",
        ylabel="Inertia (WCSS)",
    )
    ax.legend(loc="upper right", fontsize=7.4, frameon=False)
    apply_ds100_style(ax, grid_axis="both")


def annotate_cluster_bars(
    ax: plt.Axes, bars: object, profile_df: pd.DataFrame
) -> None:
    """Write the median, size, and dominant market above each bar.

    Tham so:
        ax: Target Matplotlib Axes for cluster profile bars.
        bars: Bar container returned by `ax.bar`.
        profile_df: Cluster profile table from `cluster_behavior`.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    for bar, (_, prow) in zip(bars, profile_df.iterrows()):
        val = float(prow["trung_vi_bien_do_dpt"])
        pct_both = 100.0 * float(prow["ty_le_ca_hai"])
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + 0.08,
            f"{val:.2f}%\n(n={int(prow['so_ma'])}, "
            f"{pct_both:.0f}% 2DM, {prow['san_chu_dao']})",
            ha="center",
            va="bottom",
            fontsize=7.8,
        )


def draw_cluster_profile_panel(
    ax: plt.Axes, profile_df: pd.DataFrame
) -> tuple[int, float]:
    """Draw K-Means cluster median range bars annotated with size.

    Tham so:
        ax: Target Matplotlib Axes for cluster profile bars.
        profile_df: Cluster profile table from `cluster_behavior`.
    Tra ve:
        Tuple `(optimal_k, silhouette_score)`.
    Ngoai le:
        None.
    """
    x = np.arange(len(profile_df), dtype=float)
    meds = profile_df["trung_vi_bien_do_dpt"].to_numpy(dtype=float)
    colors = [
        MARKET_COLORS[i % len(MARKET_COLORS)] for i in range(len(profile_df))
    ]
    bars = ax.bar(x, meds, width=0.52, color=colors, alpha=0.88)
    annotate_cluster_bars(ax, bars, profile_df)
    k_opt = int(profile_df["k_toi_uu"].iloc[0])
    sil = float(profile_df["silhouette_score"].iloc[0])
    ari = float(profile_df["kmeans_hac_ari"].iloc[0])
    ax.set(
        xticks=x,
        xticklabels=[f"Cum {int(c)}" for c in profile_df["cum_id"]],
        ylim=(0.0, max(1.0, float(np.max(meds)) * 1.32)),
        xlabel="Cum hanh vi K-Means (sap theo trung vi tang dan)",
        ylabel="Trung vi bien do gia (%)",
        title=f"Ho so cum (K={k_opt}, Sil={sil:.3f}, ARI={ari:.2f})",
    )
    apply_ds100_style(ax, grid_axis="y")
    return k_opt, sil


def draw_dashboard_panels(
    fig: plt.Figure,
    analyzer: DescriptiveRangeAnalyzer,
    results: tuple[pd.DataFrame, ...],
) -> int:
    """Draw the four dashboard panels on the figure grid.

    Tham so:
        fig: Target Matplotlib Figure with a constrained layout.
        analyzer: Base descriptive analyzer.
        results: Tuple `(scree, scores, loadings, profile, diag)`.
    Tra ve:
        Optimal cluster count shown in the dashboard.
    Ngoai le:
        None.
    """
    scree_df, scores_df, loadings_df, profile_df, diag_df = results
    gs = fig.add_gridspec(2, 2)
    draw_scree_panel(fig.add_subplot(gs[0, 0]), scree_df)
    draw_biplot_panel(
        fig.add_subplot(gs[0, 1]), analyzer, scores_df, loadings_df
    )
    k_opt, _ = draw_cluster_profile_panel(
        fig.add_subplot(gs[1, 1]), profile_df
    )
    sub_gs = gs[1, 0].subgridspec(2, 1, hspace=0.12)
    ax_sil = fig.add_subplot(sub_gs[0, 0])
    draw_silhouette_subpanel(ax_sil, diag_df, k_opt)
    draw_elbow_subpanel(
        fig.add_subplot(sub_gs[1, 0], sharex=ax_sil), diag_df, k_opt
    )
    return k_opt


def add_dashboard_title(
    fig: plt.Figure, scores_df: pd.DataFrame, k_opt: int, sil: float
) -> None:
    """Add the dashboard title and the methodology caption.

    Tham so:
        fig: Target Matplotlib Figure object.
        scores_df: PCA 2D coordinate DataFrame.
        k_opt: Optimal cluster count.
        sil: Silhouette score of the optimal clustering.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    var2d = 100.0 * float(
        scores_df["pc1_ty_le_phuong_sai"].iloc[0]
        + scores_df["pc2_ty_le_phuong_sai"].iloc[0]
    )
    fig.suptitle(
        f"Cau truc khong giam sat: 2 PC dau giu {var2d:.1f}% phuong sai, "
        f"tach ro {k_opt} cum hanh vi (Sil={sil:.3f})",
        fontsize=11.5,
        fontweight="bold",
        y=0.98,
    )
    add_ds100_caption(
        fig,
        "Ghi chu: Chuan hoa z-score truoc SVD/PCA va phan cum; "
        "tach rieng truc tung Silhouette va Inertia (khong dung 2 truc).",
    )


def plot_pca_and_clusters(
    analyzer: DescriptiveRangeAnalyzer,
    unsup: UnsupervisedRangeAnalyzer,
    df: pd.DataFrame,
    out_path: Path,
    save_fn: Callable[[plt.Figure, Path], Path],
) -> Path:
    """Plot 2x2 dashboard of Scree, PCA, K-selection, and Clusters.

    Tham so:
        analyzer: Base descriptive analyzer.
        unsup: UnsupervisedRangeAnalyzer running PCA and clustering.
        df: Cleaned session-level stock DataFrame.
        out_path: Destination PNG path.
        save_fn: Figure persistence callback.
    Tra ve:
        Path to `h6_pca_va_phan_cum.png`.
    Ngoai le:
        ProjectError: If unsupervised analysis or saving fails.
    """
    scree_df = unsup.pca_scree_table(df)
    scores_df, loadings_df = unsup.pca_projection(df)
    profile_df, _ = unsup.cluster_behavior(df)
    diag_df = unsup.clustering_diagnostics(df)
    fig = plt.figure(figsize=(13.2, 9.8), layout="constrained")
    fig.get_layout_engine().set(
        w_pad=0.14, h_pad=0.14, rect=(0.0, 0.05, 1.0, 0.88)
    )
    results = (scree_df, scores_df, loadings_df, profile_df, diag_df)
    k_opt = draw_dashboard_panels(fig, analyzer, results)
    sil = float(profile_df["silhouette_score"].iloc[0])
    add_dashboard_title(fig, scores_df, k_opt, sil)
    return save_fn(fig, out_path)
