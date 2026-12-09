"""DS100-styled distribution and quarterly trajectory chart builders."""
from collections.abc import Callable
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .bieu_do_phong_cach import (
    COLOR_BOTH,
    COLOR_ONE,
    MARKET_COLORS,
    draw_zero_line,
    finish_chart,
    format_gap_label,
    signed_gap_values,
)
from .phan_tich_mo_ta import DescriptiveRangeAnalyzer


def draw_violins(
    ax: plt.Axes, arrays: tuple[np.ndarray, np.ndarray], colors: tuple
) -> None:
    """Draw KDE violin densities for groups with enough variation.

    Tham so:
        ax: Target Matplotlib Axes object.
        arrays: Tuple of the two groups' ticker medians.
        colors: Tuple of two group hex color strings.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    for pos, vals, color in zip((1.0, 2.0), arrays, colors):
        if len(vals) >= 2 and float(np.std(vals)) > 1e-12:
            vp = ax.violinplot(
                [vals], positions=[pos], widths=0.62, showmeans=False,
                showmedians=False, showextrema=False,
            )
            for body in vp["bodies"]:
                body.set_facecolor(color)
                body.set_edgecolor(color)
                body.set_alpha(0.20)


def draw_kde_violins_and_box(
    ax: plt.Axes,
    both_vals: np.ndarray,
    one_vals: np.ndarray,
    colors: tuple[str, str],
) -> None:
    """Draw KDE violin densities and inner boxplots for two groups.

    Tham so:
        ax: Target Matplotlib Axes object.
        both_vals: Array of ticker medians in `ca_hai`.
        one_vals: Array of ticker medians in `chi_mot`.
        colors: Tuple of two group hex color strings.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    draw_violins(ax, (both_vals, one_vals), colors)
    bp = ax.boxplot(
        [both_vals, one_vals],
        positions=[1.0, 2.0],
        widths=0.22,
        patch_artist=True,
        showfliers=False,
        medianprops={"color": "#111111", "linewidth": 2.0},
    )
    for patch, color in zip(bp["boxes"], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.35)


def scatter_jittered_group(
    ax: plt.Axes,
    pos: float,
    vals: np.ndarray,
    color: str,
    label: str,
    rng: np.random.Generator,
) -> None:
    """Scatter one group with horizontal jitter and a median label.

    Tham so:
        ax: Target Matplotlib Axes object.
        pos: Horizontal position of the group.
        vals: Array of ticker medians in the group.
        color: Group hex color string.
        label: Legend label of the group.
        rng: Deterministic NumPy random generator.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    jitter = rng.uniform(-0.10, 0.10, size=len(vals))
    ax.scatter(
        pos + jitter, vals, color=color, alpha=0.72, edgecolors="white",
        linewidths=0.6, s=40, zorder=3, label=label,
    )
    med_val = float(np.median(vals))
    ax.text(
        pos + 0.34, med_val, f"TV={med_val:.2f}%", va="center", ha="left",
        fontsize=9, fontweight="bold",
    )


def draw_jittered_points(
    ax: plt.Axes,
    both_vals: np.ndarray,
    one_vals: np.ndarray,
    colors: tuple[str, str],
    seed: int,
) -> None:
    """Overlay jittered points and median labels to avoid overlap.

    Tham so:
        ax: Target Matplotlib Axes object.
        both_vals: Array of ticker medians in `ca_hai`.
        one_vals: Array of ticker medians in `chi_mot`.
        colors: Tuple of two group hex color strings.
        seed: Deterministic random seed for horizontal jitter.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    rng = np.random.default_rng(seed)
    names = (
        f"Ca hai danh muc (n={len(both_vals)})",
        f"Chi mot danh muc (n={len(one_vals)})",
    )
    groups = zip((1.0, 2.0), (both_vals, one_vals), colors, names)
    for pos, vals, color, lbl in groups:
        scatter_jittered_group(ax, pos, vals, color, lbl, rng)


def group_value_arrays(
    analyzer: DescriptiveRangeAnalyzer, df: pd.DataFrame, target: str
) -> tuple[np.ndarray, np.ndarray]:
    """Extract ticker medians of both groups in one market.

    Tham so:
        analyzer: DescriptiveRangeAnalyzer computing ticker medians.
        df: Cleaned session-level stock DataFrame.
        target: Exchange code of the market.
    Tra ve:
        Tuple of `ca_hai` and `chi_mot` median arrays.
    Ngoai le:
        ProjectError: If validation fails.
    """
    per_ticker = analyzer.ticker_medians(
        df[df["market"] == target], extra_cols=["group"]
    )
    both = per_ticker["group"] == analyzer.GROUP_BOTH
    one = per_ticker["group"] == analyzer.GROUP_ONE
    return (
        per_ticker.loc[both, "median_pct"].to_numpy(dtype=float),
        per_ticker.loc[one, "median_pct"].to_numpy(dtype=float),
    )


def set_distribution_axes(
    ax: plt.Axes, label: str, gap: float, y_top: float
) -> None:
    """Set ticks, limits, labels, and title of the distribution chart.

    Tham so:
        ax: Target Matplotlib Axes object.
        label: Display label of the target market.
        gap: Signed median gap in percentage points.
        y_top: Upper y-axis limit.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    ax.set(
        xticks=[1.0, 2.0],
        xticklabels=["Ca hai danh muc", "Chi mot danh muc"],
        xlim=(0.42, 2.85),
        ylim=(0.0, y_top),
        xlabel=f"Nhom phan nganh tai san {label}",
        ylabel="Trung vi bien do theo tung ma (%)",
        title=(
            f"Tai {label}, nhom chi mot danh muc lech phai manh "
            f"(chenh {format_gap_label(gap)})"
        ),
    )


def plot_ticker_distribution(
    analyzer: DescriptiveRangeAnalyzer,
    df: pd.DataFrame,
    out_path: Path,
    save_fn: Callable[[plt.Figure, Path], Path],
    seed: int,
) -> Path:
    """Plot KDE violin, boxplot, and jittered points on top-gap market.

    Tham so:
        analyzer: DescriptiveRangeAnalyzer computing ticker medians.
        df: Cleaned session-level stock DataFrame.
        out_path: Destination PNG path.
        save_fn: Figure persistence callback.
        seed: Deterministic seed for jitter offsets.
    Tra ve:
        Path to the generated `h3_phan_bo_theo_ma.png` file.
    Ngoai le:
        ProjectError: If validation or figure saving fails.
    """
    target = analyzer.largest_gap_market(df)
    label = analyzer.market_labels.get(target, target)
    both_vals, one_vals = group_value_arrays(analyzer, df, target)
    fig, ax = plt.subplots(figsize=(9.0, 5.5))
    colors = (COLOR_BOTH, COLOR_ONE)
    draw_kde_violins_and_box(ax, both_vals, one_vals, colors)
    draw_jittered_points(ax, both_vals, one_vals, colors, seed)
    gap = float(np.median(both_vals)) - float(np.median(one_vals))
    y_top = max(1.0, float(np.max(np.r_[both_vals, one_vals])) * 1.18)
    set_distribution_axes(ax, label, gap, y_top)
    caption = (
        "Ghi chu: Violin KDE cho thay mat do va duoi phan bo; hop = Q1-Q3; "
        "cac diem co jitter nhe de tranh chong diem."
    )
    finish_chart(fig, ax, caption, legend_loc="upper right")
    return save_fn(fig, out_path)


def draw_quarter_lines(
    ax: plt.Axes,
    analyzer: DescriptiveRangeAnalyzer,
    qtr: pd.DataFrame,
    quarters: list[str],
) -> None:
    """Draw one signed-gap line per market across quarters.

    Tham so:
        ax: Target Matplotlib Axes object.
        analyzer: DescriptiveRangeAnalyzer providing labels.
        qtr: Quarterly summary DataFrame.
        quarters: Sorted list of quarter labels.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    x = np.arange(len(quarters), dtype=float)
    for idx, market in enumerate(
        analyzer.ordered_markets(qtr["market"].unique())
    ):
        sub = qtr[qtr["market"] == market].set_index("quarter")
        ax.plot(
            x,
            signed_gap_values(sub, quarters, "chenh_dpt"),
            marker="o",
            linewidth=2.2,
            color=MARKET_COLORS[idx % len(MARKET_COLORS)],
            label=analyzer.market_labels.get(market, market),
        )


def plot_quarterly_gaps(
    analyzer: DescriptiveRangeAnalyzer,
    df: pd.DataFrame,
    out_path: Path,
    save_fn: Callable[[plt.Figure, Path], Path],
) -> Path:
    """Plot quarterly signed group gaps across stock markets.

    Tham so:
        analyzer: DescriptiveRangeAnalyzer computing quarterly gaps.
        df: Cleaned session-level stock DataFrame.
        out_path: Destination PNG path.
        save_fn: Figure persistence callback.
    Tra ve:
        Path to the generated `h4_chenh_lech_theo_quy.png` file.
    Ngoai le:
        ProjectError: If validation or figure saving fails.
    """
    qtr = analyzer.quarterly_summary(df)
    quarters = sorted(qtr["quarter"].unique())
    fig, ax = plt.subplots(figsize=(9.4, 5.4))
    draw_quarter_lines(ax, analyzer, qtr, quarters)
    draw_zero_line(ax)
    ax.set_xticks(np.arange(len(quarters), dtype=float))
    ax.set_xticklabels(quarters)
    ax.set_xlabel("Quy giao dich")
    ax.set_ylabel("Chenh lech (diem phan tram, Ca hai - Chi mot)")
    ax.set_title("Chenh lech am duy tri qua nhieu quy, ro nhat tai UPCoM")
    caption = (
        "Ghi chu: Moi diem la chenh lech trung vi cap ma trong quy; "
        "duong net dut = moc 0 dpt (khong khac biet)."
    )
    finish_chart(fig, ax, caption, grid_axis="both")
    return save_fn(fig, out_path)
