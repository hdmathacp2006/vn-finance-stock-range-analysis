"""DS100-styled basic descriptive and distribution chart builders."""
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


LEVEL_CAPTION = (
    "Ghi chu: Cot = trung vi cap nhom (trong so bang nhau theo ma); "
    "thanh sai so = khoang Q1-Q3. Du lieu 07/2021-12/2022."
)


def lookup_values(
    sub: pd.DataFrame,
    markets: list[str],
    name: str,
    cast: Callable[[object], float],
    default: float,
) -> list[float]:
    """Read one column per market, with a default for absent markets.

    Tham so:
        sub: Summary DataFrame indexed by `market`.
        markets: Ordered list of exchange codes.
        name: Column to read.
        cast: Callable converting each value (`float` or `int`).
        default: Value used when a market is absent.
    Tra ve:
        List of values aligned with `markets`.
    Ngoai le:
        None.
    """
    return [
        cast(sub.loc[m, name]) if m in sub.index else default for m in markets
    ]


def annotate_group_bars(
    ax: plt.Axes,
    bars: object,
    meds: list[float],
    q3s: list[float],
    counts: list[int],
) -> None:
    """Write the median and sample size above each non-empty bar.

    Tham so:
        ax: Target Matplotlib Axes object.
        bars: Bar container returned by `ax.bar`.
        meds: Median heights of the bars.
        q3s: Upper quartile heights used for label placement.
        counts: Ticker counts per bar.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    for bar, med_val, q3_val, cnt in zip(bars, meds, q3s, counts):
        if cnt > 0:
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                q3_val + 0.08,
                f"{med_val:.2f}%\n(n={cnt})",
                ha="center",
                va="bottom",
                fontsize=8.5,
            )


def draw_market_group_bars(
    ax: plt.Axes,
    summary: pd.DataFrame,
    markets: list[str],
    group_key: str,
    offset: float,
    width: float,
    color: str,
    legend_label: str,
) -> float:
    """Draw grouped median bars with Q1-Q3 intervals for one group.

    Tham so:
        ax: Target Matplotlib Axes object.
        summary: Summary DataFrame with market, group, quantiles.
        markets: Ordered list of exchange codes.
        group_key: Comparison group code (`ca_hai` or `chi_mot`).
        offset: Horizontal bar offset from market tick position.
        width: Bar width.
        color: Bar fill color hex string.
        legend_label: Legend text for this group.
    Tra ve:
        Maximum Q3 top height observed for y-axis headroom scaling.
    Ngoai le:
        None.
    """
    sub = summary[summary["group"] == group_key].set_index("market")
    meds = lookup_values(sub, markets, "median_pct", float, 0.0)
    q1s = lookup_values(sub, markets, "q1_pct", float, 0.0)
    q3s = lookup_values(sub, markets, "q3_pct", float, 0.0)
    counts = lookup_values(sub, markets, "so_ma", int, 0)
    x = np.arange(len(markets), dtype=float)
    yerr = np.array(
        [
            [max(0.0, m_val - q1) for m_val, q1 in zip(meds, q1s)],
            [max(0.0, q3 - m_val) for m_val, q3 in zip(meds, q3s)],
        ]
    )
    bars = ax.bar(
        x + offset, meds, width=width, color=color, alpha=0.88,
        label=legend_label, yerr=yerr, capsize=4,
    )
    annotate_group_bars(ax, bars, meds, q3s, counts)
    return max(q3s) if q3s else 0.0


def draw_level_bars(
    ax: plt.Axes,
    analyzer: DescriptiveRangeAnalyzer,
    summary: pd.DataFrame,
    markets: list[str],
) -> float:
    """Draw the bars of both groups side by side for every market.

    Tham so:
        ax: Target Matplotlib Axes object.
        analyzer: DescriptiveRangeAnalyzer carrying group keys.
        summary: Summary DataFrame with market, group, quantiles.
        markets: Ordered list of exchange codes.
    Tra ve:
        Largest Q3 height across both groups.
    Ngoai le:
        None.
    """
    width = 0.36
    top_b = draw_market_group_bars(
        ax, summary, markets, analyzer.GROUP_BOTH, -width / 2, width,
        COLOR_BOTH, "Ca hai danh muc tai chinh",
    )
    top_o = draw_market_group_bars(
        ax, summary, markets, analyzer.GROUP_ONE, width / 2, width,
        COLOR_ONE, "Chi mot danh muc tai chinh",
    )
    return max(top_b, top_o)


def plot_market_levels(
    analyzer: DescriptiveRangeAnalyzer,
    df: pd.DataFrame,
    out_path: Path,
    save_fn: Callable[[plt.Figure, Path], Path],
) -> Path:
    """Plot two-level median range with Q1-Q3 intervals by market.

    Tham so:
        analyzer: DescriptiveRangeAnalyzer computing summaries.
        df: Cleaned session-level stock DataFrame.
        out_path: Destination PNG path.
        save_fn: Figure persistence callback.
    Tra ve:
        Path to the generated `h1_muc_bien_do_theo_san.png` file.
    Ngoai le:
        ProjectError: If validation or figure saving fails.
    """
    summary = analyzer.summarize(df, ["market", "group"])
    gaps = analyzer.market_gaps(df)
    top = gaps.loc[int(gaps["chenh_tuyet_doi_dpt"].idxmax())]
    markets = analyzer.ordered_markets(summary["market"].unique())
    fig, ax = plt.subplots(figsize=(9.4, 5.4))
    peak = draw_level_bars(ax, analyzer, summary, markets)
    ax.set_xticks(np.arange(len(markets), dtype=float))
    ax.set_xticklabels([analyzer.market_labels.get(m, m) for m in markets])
    ax.set_ylim(0.0, max(1.0, peak * 1.28))
    gap_str = format_gap_label(float(top["chenh_dpt"]))
    ax.set_xlabel("San giao dich")
    ax.set_ylabel("Trung vi bien do gia theo ma (%)")
    ax.set_title(
        f"Nhom ca hai danh muc on dinh hon; {top['nhan_san']} chenh "
        f"lon nhat ({gap_str})"
    )
    finish_chart(fig, ax, LEVEL_CAPTION, legend_loc="upper right")
    return save_fn(fig, out_path)


def annotate_signed_bars(
    ax: plt.Axes, bars: object, vals: list[float]
) -> None:
    """Label each bar with its signed gap and hide missing bars.

    Tham so:
        ax: Target Matplotlib Axes object.
        bars: Bar container returned by `ax.bar`.
        vals: Signed gap values aligned with the bars (NaN if absent).
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    for bar, val in zip(bars, vals):
        if np.isnan(val):
            bar.set_alpha(0.0)
            continue
        va = "bottom" if val >= 0 else "top"
        pad = 0.05 if val >= 0 else -0.05
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            val + pad,
            f"{val:+.2f}",
            ha="center",
            va=va,
            fontsize=8,
        )


def draw_sensitivity_bars(
    ax: plt.Axes,
    analyzer: DescriptiveRangeAnalyzer,
    sens: pd.DataFrame,
    methods: list[str],
    markets: list[str],
) -> None:
    """Draw grouped signed gap bars across sensitivity methods.

    Tham so:
        ax: Target Matplotlib Axes object.
        analyzer: DescriptiveRangeAnalyzer providing market labels.
        sens: Sensitivity comparison DataFrame.
        methods: Ordered list of sensitivity method codes.
        markets: Ordered list of market codes.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    x = np.arange(len(methods), dtype=float)
    width = min(0.25, 0.72 / max(1, len(markets)))
    half = width * (len(markets) - 1) / 2
    offsets = np.linspace(-half, half, len(markets))
    for idx, (market, offset) in enumerate(zip(markets, offsets)):
        sub = sens[sens["market"] == market].set_index("phuong_phap")
        vals = signed_gap_values(sub, methods, "chenh_dpt")
        bars = ax.bar(
            x + offset,
            np.nan_to_num(vals, nan=0.0),
            width=width,
            color=MARKET_COLORS[idx % len(MARKET_COLORS)],
            alpha=0.88,
            label=analyzer.market_labels.get(market, market),
        )
        annotate_signed_bars(ax, bars, vals)


def sensitivity_labels(analyzer: DescriptiveRangeAnalyzer) -> dict[str, str]:
    """Build display labels of the sensitivity methods.

    Tham so:
        analyzer: DescriptiveRangeAnalyzer carrying the thresholds.
    Tra ve:
        Mapping of method code to its x-axis label.
    Ngoai le:
        None.
    """
    labels = {"bang_nhau": "Bang nhau (2 cap)", "gop_phien": "Gop phien"}
    for k in analyzer.thresholds:
        labels[f"nguong_{k}_phien"] = f">= {k} phien"
    return labels


def plot_sensitivity(
    analyzer: DescriptiveRangeAnalyzer,
    df: pd.DataFrame,
    out_path: Path,
    save_fn: Callable[[plt.Figure, Path], Path],
) -> Path:
    """Plot signed group gaps across weighting and session filters.

    Tham so:
        analyzer: DescriptiveRangeAnalyzer computing sensitivity table.
        df: Cleaned session-level stock DataFrame.
        out_path: Destination PNG path.
        save_fn: Figure persistence callback.
    Tra ve:
        Path to the generated `h2_do_nhay_trong_so_nguong.png` file.
    Ngoai le:
        ProjectError: If validation or figure saving fails.
    """
    sens = analyzer.sensitivity_comparison(df)
    methods = list(dict.fromkeys(sens["phuong_phap"].tolist()))
    labels = sensitivity_labels(analyzer)
    markets = analyzer.ordered_markets(sens["market"].unique())
    fig, ax = plt.subplots(figsize=(9.8, 5.4))
    draw_sensitivity_bars(ax, analyzer, sens, methods, markets)
    draw_zero_line(ax)
    ax.set_xticks(np.arange(len(methods), dtype=float))
    ax.set_xticklabels([labels.get(m, m) for m in methods])
    ax.set_xlabel("Phuong phap tong hop va nguong so phien")
    ax.set_ylabel("Chenh lech (diem phan tram, Ca hai - Chi mot)")
    ax.set_title(
        "Chenh lech am giu vung qua cac cach tinh trong so va nguong phien"
    )
    caption = (
        "Ghi chu: So sanh chuan 2 cap theo ma voi gop phien va loc ma "
        "co >= 20, >= 60 phien giao dich."
    )
    finish_chart(fig, ax, caption)
    return save_fn(fig, out_path)
