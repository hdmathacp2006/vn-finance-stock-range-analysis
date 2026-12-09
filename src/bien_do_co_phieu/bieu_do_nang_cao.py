"""Advanced DS100 inference, regression, and log-transform charts."""
from collections.abc import Callable
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .bieu_do_phong_cach import (
    COLOR_BOTH,
    COLOR_ONE,
    add_ds100_caption,
    draw_zero_line,
    apply_ds100_style,
    draw_group_exchange_scatter,
)
from .phan_tich_hoc_may import ExplanatoryModeler
from .phan_tich_mo_ta import DescriptiveRangeAnalyzer
from .phan_tich_thong_ke import StatisticalInferenceAnalyzer


def annotate_forest(
    ax: plt.Axes, y_pos: np.ndarray, inf: pd.DataFrame
) -> None:
    """Write Holm p-values and Cliff's delta beside each interval.

    Tham so:
        ax: Target Matplotlib Axes object.
        y_pos: Vertical positions of the markets.
        inf: Inference summary DataFrame from `market_inference`.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    for yi, (_, row) in zip(y_pos, inf.iterrows()):
        ax.text(
            float(row["ci_cao_95"]) + 0.12,
            yi,
            f"p_H={float(row['p_holm']):.3f}, "
            f"d={float(row['cliffs_delta']):+.2f}",
            va="center",
            ha="left",
            fontsize=8.2,
        )


def forest_xlim(inf: pd.DataFrame) -> tuple[float, float]:
    """Compute x-axis limits leaving room for the annotations.

    Tham so:
        inf: Inference summary DataFrame from `market_inference`.
    Tra ve:
        Tuple `(left, right)` axis limits.
    Ngoai le:
        None.
    """
    min_x = float(np.min(inf["ci_thap_95"]))
    max_x = float(np.max(inf["ci_cao_95"]))
    span = max(1.0, max_x - min_x)
    return min_x - 0.12 * span, max_x + 0.62 * span


def draw_inference_forest_panel(
    ax: plt.Axes, inf: pd.DataFrame
) -> None:
    """Draw Mann-Whitney Holm p-values and 95% CI forest plot.

    Tham so:
        ax: Target Matplotlib Axes object.
        inf: Inference summary DataFrame from `market_inference`.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    y_pos = np.arange(len(inf), dtype=float)
    gaps = inf["chenh_dpt"].to_numpy(dtype=float)
    lows = np.maximum(0.0, gaps - inf["ci_thap_95"].to_numpy(dtype=float))
    highs = np.maximum(0.0, inf["ci_cao_95"].to_numpy(dtype=float) - gaps)
    ax.errorbar(
        gaps, y_pos, xerr=[lows, highs], fmt="o", color=COLOR_BOTH,
        ecolor="#56B4E9", elinewidth=2.2, capsize=5,
        label="Chenh trung vi va KTC 95%",
    )
    ax.axvline(
        0.0, color="#333333", linewidth=1.0, linestyle="--", label="Moc 0 dpt"
    )
    annotate_forest(ax, y_pos, inf)
    ax.set_xlim(*forest_xlim(inf))
    ax.set(yticks=y_pos, yticklabels=inf["nhan_san"].tolist())
    ax.invert_yaxis()
    ax.set_xlabel("Chenh lech (diem phan tram, Ca hai - Chi mot)")
    ax.set_title("Kiem dinh Mann-Whitney U (Holm) va KTC Bootstrap 95%")
    ax.legend(loc="lower left", fontsize=8.2, frameon=False)
    apply_ds100_style(ax, grid_axis="x")


def regression_bar_specs(
    reg: pd.DataFrame, width: float
) -> tuple[tuple[float, np.ndarray, str, str], ...]:
    """Describe the three regression bar series.

    Tham so:
        reg: Regression table from `controlled_gap_regression`.
        width: Bar width used to compute the offsets.
    Tra ve:
        Tuple of `(offset, values, color, label)` per series.
    Ngoai le:
        None.
    """
    cols = (
        ("chenh_ols_khong_kiem_soat_dpt", COLOR_BOTH, "OLS khong kiem soat"),
        ("chenh_ols_co_kiem_soat_dpt", COLOR_ONE, "OLS co kiem soat"),
        ("chenh_ridge_co_kiem_soat_dpt", "#CC79A7", "Ridge (phu, alpha=1)"),
    )
    offsets = (-width, 0.0, width)
    return tuple(
        (off, reg[col].to_numpy(dtype=float), color, label)
        for off, (col, color, label) in zip(offsets, cols)
    )


def annotate_value_bars(ax: plt.Axes, bars: object) -> None:
    """Label each bar with its signed height.

    Tham so:
        ax: Target Matplotlib Axes object.
        bars: Bar container returned by `ax.bar`.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    for bar in bars:
        val = float(bar.get_height())
        va = "bottom" if val >= 0 else "top"
        pad = 0.05 if val >= 0 else -0.05
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + pad,
            f"{val:+.2f}",
            ha="center",
            va=va,
            fontsize=7.6,
        )


def draw_regression_comparison_panel(
    ax: plt.Axes, reg: pd.DataFrame
) -> None:
    """Draw unadjusted OLS vs controlled OLS and Ridge market gaps.

    Tham so:
        ax: Target Matplotlib Axes object.
        reg: Regression table from `controlled_gap_regression`.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    x = np.arange(len(reg), dtype=float)
    width = 0.26
    for offset, vals, color, label in regression_bar_specs(reg, width):
        bars = ax.bar(
            x + offset, vals, width=width, color=color, alpha=0.88, label=label
        )
        annotate_value_bars(ax, bars)
    draw_zero_line(ax)
    ax.set_xticks(x)
    ax.set_xticklabels(reg["nhan_san"].tolist())
    ax.set_xlabel("San giao dich")
    ax.set_ylabel("Chenh lech (diem phan tram)")
    ax.set_title("So sanh OLS khong/co kiem soat va Ridge")
    ax.legend(loc="best", fontsize=8.0, frameon=False)
    apply_ds100_style(ax, grid_axis="y")


def plot_inference_and_adjusted_gaps(
    analyzer: DescriptiveRangeAnalyzer,
    inference: StatisticalInferenceAnalyzer,
    modeler: ExplanatoryModeler,
    df: pd.DataFrame,
    out_path: Path,
    save_fn: Callable[[plt.Figure, Path], Path],
) -> Path:
    """Plot Holm-adjusted tests, bootstrap CIs, and OLS/Ridge gaps.

    Tham so:
        analyzer: Base descriptive analyzer.
        inference: StatisticalInferenceAnalyzer instance.
        modeler: ExplanatoryModeler instance.
        df: Cleaned session-level stock DataFrame.
        out_path: Destination PNG path.
        save_fn: Figure persistence callback.
    Tra ve:
        Path to `h5_kiem_dinh_va_kiem_soat.png`.
    Ngoai le:
        ProjectError: If inference, modeling, or saving fails.
    """
    inf = inference.market_inference(df)
    reg = modeler.controlled_gap_regression(df)
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(12.2, 5.5))
    draw_inference_forest_panel(ax_l, inf)
    draw_regression_comparison_panel(ax_r, reg)
    fig.suptitle(
        "Kiem soat gia, thanh khoan va so phien lam thu hep chenh lech "
        "nhung dau am van giu nguyen",
        fontsize=11.0,
        fontweight="bold",
        y=0.98,
    )
    add_ds100_caption(
        fig,
        "Ghi chu: Kiem dinh phi tham so hieu chinh Holm-Bonferroni; "
        "hoi quy kiem soat ln(1+close), ln(1+volume), ln(1+so_phien).",
    )
    return save_fn(fig, out_path)


def choose_transform_column(feats: pd.DataFrame) -> tuple[str, str, str]:
    """Select raw and log feature columns for DS100 transformation plot.

    Tham so:
        feats: Ticker-level behavioral feature table.
    Tra ve:
        Tuple `(log_col, raw_axis_label, log_axis_label)`.
    Ngoai le:
        None.
    """
    if "log_close_tv" in feats.columns:
        return "log_close_tv", "Gia dong cua trung vi (VND)", "ln(1 + gia)"
    if "log_volume_tv" in feats.columns:
        return "log_volume_tv", "Khoi luong trung vi", "ln(1 + khoi luong)"
    return "log_so_phien", "So phien giao dich", "ln(1 + so phien)"


def draw_ols_trend_line(
    ax: plt.Axes, x_log: np.ndarray, y_val: np.ndarray
) -> tuple[float, float]:
    """Fit and plot an OLS linear trend line on log-transformed x.

    Tham so:
        ax: Target Matplotlib Axes object.
        x_log: Natural log-transformed horizontal array.
        y_val: Vertical ticker median range array.
    Tra ve:
        Tuple `(pearson_r, r_squared)`, or `(nan, nan)` if constant.
    Ngoai le:
        None.
    """
    if len(x_log) < 2 or float(np.std(x_log)) <= 1e-12:
        return np.nan, np.nan
    r_val = float(np.corrcoef(x_log, y_val)[0, 1])
    slope, intercept = np.polyfit(x_log, y_val, 1)
    x_line = np.linspace(float(np.min(x_log)), float(np.max(x_log)), 100)
    ax.plot(
        x_line,
        slope * x_line + intercept,
        color="#222222",
        linewidth=2.0,
        linestyle="--",
        label=f"Tuyen tinh OLS (r={r_val:+.2f})",
    )
    return r_val, r_val * r_val


def style_log_panels(
    axes: tuple[plt.Axes, plt.Axes],
    labels: tuple[str, str],
    fit: tuple[float, float],
) -> None:
    """Set labels, titles, legend, and style of both panels.

    Tham so:
        axes: Tuple `(raw_axes, log_axes)`.
        labels: Tuple `(raw_axis_label, log_axis_label)`.
        fit: Tuple `(pearson_r, r_squared)` of the trend line.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    ax_l, ax_r = axes
    r_val, r2_val = fit
    ax_l.set_xlabel(labels[0])
    ax_l.set_ylabel("Trung vi bien do theo ma (%)")
    ax_l.set_title("Truoc bien doi: lech phai manh, diem bi don sat truc Y")
    apply_ds100_style(ax_l, grid_axis="both")
    r_txt = (
        f"r={r_val:+.3f}, R^2={r2_val:.3f}" if np.isfinite(r_val) else "N/A"
    )
    ax_r.set_xlabel(labels[1])
    ax_r.set_title(f"Sau bien doi log: tuyen tinh hoa ({r_txt})")
    ax_r.legend(loc="upper right", fontsize=7.2, frameon=False, ncol=2)
    apply_ds100_style(ax_r, grid_axis="both")


def add_log_title(fig: plt.Figure) -> None:
    """Add the super-title and the juxtaposition caption.

    Tham so:
        fig: Target Matplotlib Figure object.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    fig.suptitle(
        "Bien doi log giam don diem va lam ro quan he am giua thi gia va "
        "bien do gia",
        fontsize=11.0,
        fontweight="bold",
        y=0.98,
    )
    add_ds100_caption(
        fig,
        "Ghi chu: Doi chieu song song (juxtaposition) cung truc Y theo "
        "DS100 Lec 8; moi diem la 1 co phieu (alpha=0.75).",
    )


def plot_log_price_transformation(
    analyzer: DescriptiveRangeAnalyzer,
    modeler: ExplanatoryModeler,
    df: pd.DataFrame,
    out_path: Path,
    save_fn: Callable[[plt.Figure, Path], Path],
) -> Path:
    """Plot raw vs log-transformed price against range (DS100 Lec 8).

    Tham so:
        analyzer: Base descriptive analyzer.
        modeler: ExplanatoryModeler building ticker-level features.
        df: Cleaned session-level stock DataFrame.
        out_path: Destination PNG path.
        save_fn: Figure persistence callback.
    Tra ve:
        Path to `h7_bien_doi_log_gia_bien_do.png`.
    Ngoai le:
        ProjectError: If validation or saving fails.
    """
    feats = modeler.build_ticker_features(df)
    log_col, raw_label, log_label = choose_transform_column(feats)
    x_log = feats[log_col].to_numpy(dtype=float)
    feats_plot = feats.assign(_raw_x=np.expm1(x_log), _log_x=x_log)
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(12.2, 5.4), sharey=True)
    for ax, col in ((ax_l, "_raw_x"), (ax_r, "_log_x")):
        draw_group_exchange_scatter(
            ax, analyzer, feats_plot, col, "median_pct", size=46
        )
    fit = draw_ols_trend_line(
        ax_r, x_log, feats["median_pct"].to_numpy(dtype=float)
    )
    style_log_panels((ax_l, ax_r), (raw_label, log_label), fit)
    add_log_title(fig)
    return save_fn(fig, out_path)
