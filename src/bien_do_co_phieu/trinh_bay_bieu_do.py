"""Shared chart styles and within-market distribution plot."""

import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from .phan_tich import MARKET_GROUP, RangeAnalyzer

COLORS = ["#0F766E", "#C2592B"]


def style_axes(
    ax: Axes,
    title: str,
    subtitle: str,
    xlabel: str,
    ylabel: str,
) -> None:
    """Apply consistent publication styling to chart axes.

    Tham so:
        ax: Target Matplotlib Axes instance.
        title: Bold left-aligned primary chart title.
        subtitle: Concise interpretive subtitle under the title.
        xlabel: Horizontal axis label.
        ylabel: Vertical axis label.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    ax.set_facecolor("#FFFFFF")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#94A3B8")
    ax.spines["bottom"].set_color("#94A3B8")
    ax.spines["left"].set_linewidth(0.9)
    ax.spines["bottom"].set_linewidth(0.9)
    ax.set_axisbelow(True)
    ax.yaxis.grid(
        True, linestyle="--", linewidth=0.7, color="#CBD5E1", alpha=0.55
    )
    ax.tick_params(colors="#334155", labelsize=9)
    ax.set_xlabel(xlabel, fontsize=9.5, color="#1E293B", labelpad=6)
    ax.set_ylabel(ylabel, fontsize=9.5, color="#1E293B", labelpad=6)
    ax.set_title(
        title,
        loc="left",
        fontsize=11.5,
        fontweight="bold",
        color="#0F172A",
        pad=22,
    )
    if subtitle:
        ax.text(
            0.0,
            1.02,
            subtitle,
            transform=ax.transAxes,
            fontsize=8.6,
            color="#475569",
            va="bottom",
            ha="left",
            clip_on=False,
        )


def style_legend(ax: Axes, loc: str = "best", ncol: int = 1) -> None:
    """Render a clean bordered legend on the axes.

    Tham so:
        ax: Target Matplotlib Axes instance.
        loc: Matplotlib legend placement string.
        ncol: Number of legend columns.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    leg = ax.legend(
        loc=loc,
        ncol=ncol,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#E2E8F0",
        framealpha=0.96,
        fontsize=8.5,
    )
    leg.get_frame().set_linewidth(0.8)


def range_subtitle(
    medians: pd.DataFrame, market_labels: dict[str, str]
) -> str:
    """Build a data-driven subtitle for the market range chart.

    Tham so:
        medians: Pivoted table of group medians indexed by market.
        market_labels: Mapping from internal market codes to labels.
    Tra ve:
        Subtitle string naming the largest-gap market when available.
    Ngoai le:
        None.
    """
    gaps = (medians["ca_hai"] - medians["chi_mot"]).dropna()
    if gaps.empty:
        return "Trung vị hai cấp (%): so sánh hai nhóm theo thị trường"
    top_mkt = str(gaps.abs().idxmax())
    top_lbl = market_labels.get(top_mkt, top_mkt)
    return (
        "Trung vị hai cấp (%): chênh lệch tuyệt đối "
        f"lớn nhất tại {top_lbl}"
    )


def annotate_range_gaps(
    ax: Axes, positions: np.ndarray, medians: pd.DataFrame
) -> None:
    """Annotate signed group gaps above each paired market bar cluster.

    Tham so:
        ax: Target Matplotlib Axes instance.
        positions: X positions corresponding to ordered markets.
        medians: Pivoted table of group medians indexed by market.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    both = medians["ca_hai"]
    one = medians["chi_mot"]
    gaps = (both - one).dropna()
    if gaps.empty:
        return
    max_abs = float(gaps.abs().max())
    top_span = float(
        max(both.max(skipna=True), one.max(skipna=True))
    )
    offset = max(0.45, top_span * 0.08)
    for pos, market in zip(positions, medians.index):
        if market not in gaps.index:
            continue
        gap = float(gaps.loc[market])
        peak = float(max(both.loc[market], one.loc[market]))
        is_top = bool(np.isclose(abs(gap), max_abs, rtol=0, atol=1e-12))
        fg = "#C2592B" if is_top else "#475569"
        bg = "#FFF7ED" if is_top else "#F8FAFC"
        edge = "#FDBA74" if is_top else "#CBD5E1"
        ax.text(
            float(pos),
            peak + offset,
            f"Δ = {gap:+.2f} đpt",
            ha="center",
            va="bottom",
            fontsize=8.2,
            fontweight="bold" if is_top else "normal",
            color=fg,
            bbox={
                "boxstyle": "round,pad=0.25",
                "facecolor": bg,
                "edgecolor": edge,
                "linewidth": 0.8,
            },
        )


def annotate_focal_series(
    ax: Axes, xs: list[int], ys: np.ndarray
) -> None:
    """Annotate point values cleanly above or below the focal line.

    Tham so:
        ax: Target Matplotlib Axes instance.
        xs: Integer x coordinates along the quarter axis.
        ys: Signed gap values for each quarter.
    Tra ve:
        None.
    Ngoai le:
        None.
    """
    for idx, (x_val, y_val) in enumerate(zip(xs, ys)):
        if not np.isfinite(y_val):
            continue
        above = y_val >= 0 or (
            0 < idx < len(ys) - 1
            and y_val > ys[idx - 1]
            and y_val > ys[idx + 1]
        )
        dy = 9 if above else -12
        ax.annotate(
            f"{y_val:+.2f}",
            (x_val, float(y_val)),
            textcoords="offset points",
            xytext=(0, dy),
            ha="center",
            va="bottom" if above else "top",
            fontsize=8.0,
            fontweight="bold",
            color="#9A3412",
        )


def distribution_figure(analyzer: RangeAnalyzer, df: pd.DataFrame) -> Figure:
    """Plot per-ticker median distribution on the largest-gap market.

    Tham so:
        analyzer: Shared descriptive analyzer.
        df: Cleaned session-level stock DataFrame.
    Tra ve:
        Matplotlib Figure with boxplots and jittered ticker points.
    Ngoai le:
        ProjectError: If no market contains both comparison groups.
    """
    target = analyzer.largest_gap_market(df)
    label = analyzer.market_labels.get(target, target)
    tickers = analyzer.per_ticker(
        df[df["market"] == target], MARKET_GROUP
    )
    both_vals = tickers.loc[
        tickers["group"] == "ca_hai", "median_pct"
    ].to_numpy(dtype=float)
    one_vals = tickers.loc[
        tickers["group"] == "chi_mot", "median_pct"
    ].to_numpy(dtype=float)

    fig = Figure(
        figsize=(8.2, 5.0), layout="constrained", facecolor="#FFF"
    )
    ax = fig.subplots()
    bp = ax.boxplot(
        [both_vals, one_vals],
        positions=[1.0, 2.0],
        widths=0.28,
        patch_artist=True,
        showfliers=False,
        medianprops={"color": "#0F172A", "linewidth": 2.2},
        whiskerprops={"color": "#64748B", "linewidth": 1.1},
        capprops={"color": "#64748B", "linewidth": 1.1},
    )
    for patch, color in zip(bp["boxes"], COLORS):
        patch.set_facecolor(color)
        patch.set_alpha(0.24)
        patch.set_edgecolor(color)
        patch.set_linewidth(1.3)

    rng = np.random.default_rng(analyzer.seed)
    names = (
        f"Cả hai nguồn (n={len(both_vals)})",
        f"Chỉ một nguồn (n={len(one_vals)})",
    )
    meds: list[float] = []
    for pos, vals, color, name in zip(
        (1.0, 2.0), (both_vals, one_vals), COLORS, names
    ):
        jitter = rng.uniform(-0.085, 0.085, size=len(vals))
        ax.scatter(
            pos + jitter,
            vals,
            color=color,
            alpha=0.84,
            edgecolors="white",
            linewidths=0.8,
            s=48,
            zorder=4,
            clip_on=False,
            label=name,
        )
        med_val = float(np.median(vals))
        meds.append(med_val)
        ax.text(
            pos + 0.21,
            med_val,
            f"TV = {med_val:.2f}%",
            va="center",
            ha="left",
            fontsize=8.5,
            fontweight="bold",
            color=color,
            bbox={
                "boxstyle": "round,pad=0.24",
                "facecolor": "#F8FAFC",
                "edgecolor": color,
                "linewidth": 0.8,
            },
        )
    gap_val = meds[0] - meds[1]
    ax.text(
        0.98,
        0.95,
        f"Chênh lệch: {gap_val:+.2f} đpt",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=8.6,
        fontweight="bold",
        color="#9A3412",
        bbox={
            "boxstyle": "round,pad=0.30",
            "facecolor": "#FFF7ED",
            "edgecolor": "#FDBA74",
            "linewidth": 0.9,
        },
    )
    ax.set_xticks([1.0, 2.0], ["Cả hai nguồn", "Chỉ một nguồn"])
    ax.set_xlim(0.45, 2.68)
    ax.margins(y=0.16)
    ax.set_ylim(bottom=0)
    style_axes(
        ax,
        f"Phân bố biên độ từng mã tại sàn chênh nhất ({label})",
        "Mỗi điểm là trung vị một mã cổ phiếu; "
        "hộp biểu diễn Q1–Q3 và trung vị",
        f"Nhóm phân ngành tại sàn {label}",
        "Trung vị biên độ theo mã (%)",
    )
    style_legend(ax, loc="upper left")
    return fig


def catalog_figures(
    baseline: pd.DataFrame, sensitivity: pd.DataFrame | None, labels: dict[str, str]
) -> list[Figure]:
    """Draw the catalog medians, overlapping selections and sensitivity.

    Tham so:
        baseline: Catalog comparison by market.
        sensitivity: Before and after review scenario, if labels are available.
        labels: Display labels by market code.
    Tra ve:
        Figures for the submitted comparison.
    Ngoai le:
        KeyError: If a required comparison column is missing.
    """
    market_labels = baseline["market"].map(lambda market: labels.get(market, market))
    positions = list(range(len(market_labels)))
    figures = []
    definitions = [
        (baseline, ["mendeley_pct", "hf_pct"],
         ["Mendeley Data", "Hugging Face"], "Biên độ trong phiên điển hình (%)",
         "Biên độ theo danh mục phân ngành"),
        (baseline.assign(chi_mendeley=baseline.so_ma_mendeley - baseline.so_ma_chung,
                         chi_hf=baseline.so_ma_hf - baseline.so_ma_chung),
         ["chi_mendeley", "so_ma_chung", "chi_hf"],
         ["Chỉ Mendeley Data", "Cả hai", "Chỉ Hugging Face"], "Số mã cổ phiếu",
         "Mức độ đồng thuận giữa hai danh mục"),
    ]
    if sensitivity is not None:
        definitions.append(
            (sensitivity, ["hf_pct_truoc", "hf_pct_sau"],
             ["Toàn bộ mã được chọn", "Tạm để riêng nhóm ưu tiên rà"],
             "Biên độ trong phiên điển hình (%)",
             "Độ nhạy của kết quả theo danh mục đăng trên Hugging Face")
        )
    for table, columns, legend, ylabel, title in definitions:
        fig = Figure(figsize=(9, 4.7), layout="constrained")
        ax = fig.subplots()
        width = 0.72 / len(columns)
        for idx, (column, name) in enumerate(zip(columns, legend)):
            offset = (idx - (len(columns) - 1) / 2) * width
            bars = ax.bar([x + offset for x in positions], table[column], width, label=name)
            ax.bar_label(bars, labels=[
                f"{value:.2f}".replace(".", ",") if pd.notna(value) and ylabel.endswith("(%)")
                else str(value) if pd.notna(value) else ""
                for value in table[column]
            ], padding=3)
        ax.set_xticks(positions, market_labels)
        peak = table[columns].max().max()
        ax.set(xlabel="Sàn giao dịch", ylabel=ylabel, title=title)
        ax.set_ylim(0, peak * 1.18 if peak > 0 else 1)
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.19), ncols=len(columns))
        figures.append(fig)
    return figures
