"""Shared DS100 styling, captions, palettes, and scatter helpers."""
from collections.abc import Iterable

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .phan_tich_mo_ta import DescriptiveRangeAnalyzer

COLOR_BOTH = "#0072B2"
COLOR_ONE = "#D55E00"
MARKET_COLORS = ("#009E73", "#CC79A7", "#E69F00", "#56B4E9")
MARKET_MARKERS = ("o", "s", "^", "D", "v")


def format_gap_label(value: float) -> str:
    """Format a signed percentage-point gap for annotations.

    Tham so:
        value: Signed gap in percentage points.
    Tra ve:
        Formatted label string, or 'N/A' when value is NaN.
    Ngoai le:
        None.
    """
    if np.isnan(value):
        return "N/A"
    return f"{value:+.3f} dpt"


def market_marker_map(markets: Iterable[str]) -> dict[str, str]:
    """Map configured market codes to distinct Matplotlib markers.

    Tham so:
        markets: Ordered iterable of exchange code strings.
    Tra ve:
        Dictionary mapping each exchange code to a marker symbol.
    Ngoai le:
        None.
    """
    return {
        str(mkt): MARKET_MARKERS[idx % len(MARKET_MARKERS)]
        for idx, mkt in enumerate(markets)
    }


def apply_ds100_style(ax: plt.Axes, grid_axis: str = "y") -> None:
    """Apply clean DS100 styling by removing top/right spines.

    Tham so:
        ax: Target Matplotlib Axes object.
        grid_axis: Axis for light gridlines (`x`, `y`, `both`).
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#444444")
    ax.spines["bottom"].set_color("#444444")
    ax.tick_params(colors="#222222", labelsize=9)
    if grid_axis in ("x", "y", "both"):
        ax.grid(axis=grid_axis, linestyle=":", alpha=0.45, color="#888888")


def add_ds100_caption(fig: plt.Figure, text: str) -> None:
    """Place a concise self-contained DS100 source/method caption.

    Tham so:
        fig: Target Matplotlib Figure object.
        text: Explanatory caption string placed at bottom-left.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    fig.text(
        0.015,
        0.012,
        text,
        fontsize=7.6,
        color="#555555",
        ha="left",
        va="bottom",
    )


def group_specs(
    analyzer: DescriptiveRangeAnalyzer, short: bool
) -> tuple[tuple[str, str, str], tuple[str, str, str]]:
    """Return group key, color, and legend label for both groups.

    Tham so:
        analyzer: Descriptive analyzer carrying the group keys.
        short: Use compact group labels when True.
    Tra ve:
        Tuple of two `(group_key, color, label)` triples.
    Ngoai le:
        None.
    """
    both_lbl = "Ca hai DM" if short else "Ca hai danh muc"
    one_lbl = "Chi mot DM" if short else "Chi mot danh muc"
    return (
        (analyzer.GROUP_BOTH, COLOR_BOTH, both_lbl),
        (analyzer.GROUP_ONE, COLOR_ONE, one_lbl),
    )


def draw_group_exchange_scatter(
    ax: plt.Axes,
    analyzer: DescriptiveRangeAnalyzer,
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    size: int = 48,
    short_group_labels: bool = False,
) -> None:
    """Plot scatter points colored by group and shaped by market.

    Tham so:
        ax: Target Matplotlib Axes object.
        analyzer: Descriptive analyzer carrying markets and labels.
        df: DataFrame with `group`, `market`, `x_col`, and `y_col`.
        x_col: Column name for horizontal coordinates.
        y_col: Column name for vertical coordinates.
        size: Marker size passed to `ax.scatter`.
        short_group_labels: Use compact group labels when needed.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    markers = market_marker_map(analyzer.markets)
    for grp, color, grp_lbl in group_specs(analyzer, short_group_labels):
        g_sub = df[df["group"] == grp]
        for mkt in analyzer.ordered_markets(g_sub["market"].unique()):
            sub = g_sub[g_sub["market"] == mkt]
            if sub.empty:
                continue
            mkt_lbl = analyzer.market_labels.get(mkt, mkt)
            ax.scatter(
                sub[x_col], sub[y_col], color=color,
                marker=markers.get(mkt, "D"), alpha=0.76,
                edgecolors="white", linewidths=0.6, s=size,
                label=f"{grp_lbl} - {mkt_lbl}",
            )


def finish_chart(
    fig: plt.Figure,
    ax: plt.Axes,
    caption: str,
    legend_loc: str = "best",
    grid_axis: str = "y",
) -> None:
    """Add the legend, DS100 style, and caption that end every chart.

    Tham so:
        fig: Target Matplotlib Figure object.
        ax: Target Matplotlib Axes object.
        caption: Explanatory caption placed at the bottom-left.
        legend_loc: Matplotlib legend location string.
        grid_axis: Axis for light gridlines (`x`, `y`, `both`).
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    ax.legend(loc=legend_loc, frameon=False)
    apply_ds100_style(ax, grid_axis=grid_axis)
    add_ds100_caption(fig, caption)


def draw_zero_line(ax: plt.Axes) -> None:
    """Draw the dashed zero-gap reference line.

    Tham so:
        ax: Target Matplotlib Axes object.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    ax.axhline(
        0.0, color="#333333", linewidth=1.0, linestyle="--", label="Moc 0 dpt"
    )


def signed_gap_values(
    sub: pd.DataFrame, keys: list[str], col: str
) -> list[float]:
    """Read a gap column for each key, using NaN when absent.

    Tham so:
        sub: DataFrame indexed by the keys (methods or quarters).
        keys: Ordered list of index keys.
        col: Column holding the signed gaps.
    Tra ve:
        List of floats aligned with `keys` (NaN if missing).
    Ngoai le:
        None.
    """
    return [
        float(sub.loc[k, col])
        if k in sub.index and pd.notna(sub.loc[k, col])
        else np.nan
        for k in keys
    ]
