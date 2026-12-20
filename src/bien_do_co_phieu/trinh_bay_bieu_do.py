"""Cac ham dinh dang truc, chu giai va dung khung bieu do Matplotlib."""

import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from .lop_co_so import order_markets

COLORS = ["#0F766E", "#C2592B"]
QUARTER_STYLES = {
    "HOSE": ("#0F766E", "o", "-", 2.5),
    "HNX": ("#2563EB", "s", "--", 1.9),
    "UPCOM": ("#C2592B", "^", "-", 2.2),
}
HF_SUBGROUP_STYLES = (
    ("dong_thuan", "Đồng thuận", "#0F766E"),
    ("bds_chi_hf", "BĐS\n(chỉ HF)", "#2563EB"),
    ("khac_chi_hf", "Ngành khác\n(chỉ HF)", "#C2592B"),
)


def format_vi_number(value: float, fmt: str = "+.2f") -> str:
    """Dinh dang so thuc theo dau phay thap phan tieng Viet.

    Tham so:
        value: Gia tri so thuc can dinh dang.
        fmt: Chuoi quy cach dinh dang Python (vi du `'+.2f'`, `'.3f'`).

    Tra ve:
        Chuoi so da thay dau cham thanh dau phay, hoac chuoi rong neu NaN.

    Ngoai le:
        Khong co (None).
    """
    if not np.isfinite(value):
        return ""
    return f"{float(value):{fmt}}".replace(".", ",")


def style_axes(
    ax: Axes,
    title: str,
    subtitle: str,
    xlabel: str,
    ylabel: str,
) -> None:
    """Ap dung dinh dang chuan cho truc toa do Matplotlib Axes.

    Tham so:
        ax: Doi tuong Matplotlib Axes can dinh dang.
        title: Tieu de chinh can trai in dam cua bieu do.
        subtitle: Tieu de phu dien giai ngan ben duoi tieu de chinh.
        xlabel: Nhan truc hoanh.
        ylabel: Nhan truc tung.

    Tra ve:
        Khong co (None).

    Ngoai le:
        Khong co (None).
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
    """Ve hop chu giai (legend) co vien nhat tren truc toa do.

    Tham so:
        ax: Doi tuong Matplotlib Axes can gan legend.
        loc: Chuoi chi dinh vi tri dat legend trong Matplotlib.
        ncol: So cot trong hop legend.

    Tra ve:
        Khong co (None).

    Ngoai le:
        Khong co (None).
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
    """Tao chuoi tieu de phu tu du lieu cho bieu do bien do theo san.

    Tham so:
        medians: Bang pivot trung vi hai nhom danh chi muc theo san.
        market_labels: Dict anh xa tu ma san noi bo sang nhan hien thi.

    Tra ve:
        Chuoi tieu de phu neu ten san co chenh lech tuyet doi lon nhat.

    Ngoai le:
        Khong co (None).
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
    """Ghi chu gia tri chenh lech co dau phia tren moi cap cot theo san.

    Tham so:
        ax: Doi tuong Matplotlib Axes can ghi chu.
        positions: Mang vi tri truc hoanh tuong ung thu tu cac san.
        medians: Bang pivot trung vi hai nhom danh chi muc theo san.

    Tra ve:
        Khong co (None).

    Ngoai le:
        Khong co (None).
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


def catalog_figures(
    baseline: pd.DataFrame, sensitivity: pd.DataFrame | None, labels: dict[str, str]
) -> list[tuple[str, Figure]]:
    """Ve bieu do trung vi danh muc, muc do dong thuan va do nhay ra soat.

    Tham so:
        baseline: Bang so sanh hai danh muc theo tung san giao dich.
        sensitivity: Bang kich ban truoc va sau khi tach nhom ra soat (neu co).
        labels: Dict nhan hien thi theo ma san.

    Tra ve:
        Danh sach cap `(ten_tep_png, Matplotlib Figure)` cho phan so sanh danh muc.

    Ngoai le:
        KeyError: Khi thieu cot so sanh bat buoc trong DataFrame.
    """
    market_labels = baseline["market"].map(lambda market: labels.get(market, market))
    positions = list(range(len(market_labels)))
    figures: list[tuple[str, Figure]] = []
    definitions = [
        ("h1_so_sanh_danh_muc.png", baseline, ["mendeley_pct", "hf_pct"],
         ["Mendeley Data", "Hugging Face"], "Biên độ trong phiên điển hình (%)",
         "Biên độ theo danh mục phân ngành"),
        ("h2_giao_va_bat_dong.png",
         baseline.assign(chi_mendeley=baseline.so_ma_mendeley - baseline.so_ma_chung,
                         chi_hf=baseline.so_ma_hf - baseline.so_ma_chung),
         ["chi_mendeley", "so_ma_chung", "chi_hf"],
         ["Chỉ Mendeley Data", "Cả hai", "Chỉ Hugging Face"], "Số mã cổ phiếu",
         "Mức độ đồng thuận giữa hai danh mục"),
    ]
    if sensitivity is not None:
        definitions.append(
            ("h3_do_nhay_danh_muc.png", sensitivity, ["hf_pct_truoc", "hf_pct_sau"],
             ["Toàn bộ mã được chọn", "Tạm để riêng nhóm ưu tiên rà"],
             "Biên độ trong phiên điển hình (%)",
             "Độ nhạy của kết quả theo danh mục đăng trên Hugging Face")
        )
    for fname, table, columns, legend, ylabel, title in definitions:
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
        figures.append((fname, fig))
    return figures


def quarterly_catalog_figure(
    quarterly: pd.DataFrame, labels: dict[str, str], market_order: list[str]
) -> Figure:
    """Ve dien bien chenh lech hai danh muc qua cac quy giao dich.

    Tham so:
        quarterly: Bang `b14_hai_danh_muc_theo_quy.csv` tu `ReportChecks`.
        labels: Dict anh xa ma san sang nhan hien thi.
        market_order: Thu tu san chuan trong cau hinh.

    Tra ve:
        Matplotlib Figure bieu do duong 3 san qua 6 quy (`h4`).

    Ngoai le:
        KeyError: Khi thieu cot `quarter`, `market` hoac `chenh_nguon_dpt`.
    """
    fig = Figure(figsize=(9.6, 5.2), layout="constrained", facecolor="#FFF")
    ax = fig.subplots()
    quarters = sorted(quarterly["quarter"].astype(str).unique())
    positions = np.arange(len(quarters))
    markets = order_markets(quarterly["market"].drop_duplicates(), market_order)
    fallback_palette = ("#0F766E", "#2563EB", "#C2592B", "#64748B")
    series_map: dict[str, pd.Series] = {}
    for idx, mkt in enumerate(markets):
        sub = quarterly[quarterly["market"] == mkt].set_index("quarter")
        vals = sub["chenh_nguon_dpt"].reindex(quarters).astype(float)
        series_map[mkt] = vals
        color, marker, ls, lw = QUARTER_STYLES.get(
            mkt, (fallback_palette[idx % len(fallback_palette)], "o", "-", 2.0)
        )
        ax.plot(
            positions, vals, color=color, marker=marker, linestyle=ls,
            linewidth=lw, markersize=6.5, label=labels.get(mkt, mkt),
        )
    for q_idx, quarter in enumerate(quarters):
        points = sorted(
            [
                (float(s.loc[quarter]), mkt)
                for mkt, s in series_map.items()
                if np.isfinite(s.loc[quarter])
            ]
        )
        if len(points) == 2:
            if abs(points[1][0] - points[0][0]) < 0.28:
                label_pos = [(0, -13), (0, 9)]
            else:
                label_pos = [(0, 9), (0, 9)]
        elif len(points) >= 3:
            gap_lo = points[1][0] - points[0][0]
            gap_hi = points[2][0] - points[1][0]
            if gap_hi < 0.15 and gap_lo < 0.25:
                mid_pos = (-22, 2)
            elif gap_hi < gap_lo:
                mid_pos = (0, -13)
            else:
                mid_pos = (0, 9)
            label_pos = [(0, -13), mid_pos, (0, 9)]
        else:
            label_pos = [(0, 9)]
        for (val, mkt), (dx, dy) in zip(points, label_pos):
            color = QUARTER_STYLES.get(mkt, ("#1E293B",))[0]
            ax.annotate(
                format_vi_number(val, "+.2f"),
                (q_idx, val), xytext=(dx, dy), textcoords="offset points",
                ha="right" if dx < 0 else "center",
                va="center" if abs(dy) <= 4 else "bottom" if dy > 0 else "top",
                fontsize=8.0, fontweight="bold", color=color,
            )
    ax.axhline(0, color="#334155", linewidth=1.0, linestyle="--")
    ax.set_xticks(positions, quarters)
    span = f"{quarters[0]}–{quarters[-1]}" if len(quarters) > 1 else quarters[0]
    subtitle = (
        f"Hiệu Mendeley − Hugging Face (đpt) theo từng quý "
        f"({len(quarters)} quý: {span})"
    )
    style_axes(
        ax,
        "Diễn biến chênh lệch hai danh mục qua từng quý",
        subtitle,
        "Quý giao dịch",
        "Mendeley − Hugging Face (điểm phần trăm, đpt)",
    )
    ax.margins(y=0.22, x=0.06)
    ax.legend(
        loc="upper center", bbox_to_anchor=(0.5, -0.17), ncols=max(1, len(markets)),
        frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", fontsize=8.8,
    )
    return fig


def hf_subgroup_figure(
    tickers: pd.DataFrame,
    summary: pd.DataFrame,
    labels: dict[str, str],
    market_order: list[str],
    seed: int,
) -> Figure:
    """Ve phan ra 3 nhom con trong danh muc Hugging Face theo tung san.

    Tham so:
        tickers: Bang cap ma tu `HfSubgroupAnalyzer.ticker_subgroups`.
        summary: Bang tong hop tu `HfSubgroupAnalyzer.summarize_subgroups`.
        labels: Dict anh xa ma san sang nhan hien thi.
        market_order: Thu tu san chuan trong cau hinh.
        seed: Random seed de tao jitter diem ma co tinh tai lap.

    Tra ve:
        Matplotlib Figure gom cac panel theo san so sanh Q1-Q3, trung vi va tung ma (`h5`).

    Ngoai le:
        KeyError: Khi thieu cac cot bat buoc trong `tickers` hoac `summary`.
    """
    markets = order_markets(summary["market"].drop_duplicates(), market_order)
    fig = Figure(figsize=(11.8, 5.5), layout="constrained", facecolor="#FFF")
    raw_axes = fig.subplots(1, len(markets), sharey=True)
    axes = [raw_axes] if len(markets) == 1 else list(raw_axes)
    positions = np.arange(len(HF_SUBGROUP_STYLES))
    for m_idx, (ax, mkt) in enumerate(zip(axes, markets)):
        ax.set_facecolor("#FFFFFF")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#94A3B8")
        ax.spines["bottom"].set_color("#94A3B8")
        ax.set_axisbelow(True)
        ax.yaxis.grid(True, linestyle="--", linewidth=0.7, color="#CBD5E1", alpha=0.55)
        sub_sum = summary[summary["market"] == mkt].set_index("nhom_hf")
        if "dong_thuan" in sub_sum.index:
            ref_med = float(sub_sum.loc["dong_thuan", "median_pct"])
            ax.axhline(ref_med, color="#0F766E", linestyle=":", linewidth=1.2, alpha=0.75)
        x_labels: list[str] = []
        for pos, (grp, short_lbl, color) in enumerate(HF_SUBGROUP_STYLES):
            if grp not in sub_sum.index:
                x_labels.append(f"{short_lbl}\n(n=0)")
                continue
            row = sub_sum.loc[grp]
            n_tkr = int(row["so_ma"])
            med, q1, q3 = float(row["median_pct"]), float(row["q1_pct"]), float(row["q3_pct"])
            x_labels.append(f"{short_lbl}\n(n={n_tkr})")
            mask = (tickers["market"] == mkt) & (tickers["nhom_hf"] == grp)
            pts = tickers.loc[mask, "median_pct"].to_numpy(dtype=float)
            rng = np.random.default_rng(seed + m_idx * 10 + pos)
            jitter = rng.uniform(-0.14, 0.14, size=len(pts))
            ax.scatter(
                pos + jitter, pts, s=22, color=color,
                alpha=0.45, edgecolors="none", zorder=2,
            )
            ax.add_patch(Rectangle(
                (pos - 0.25, q1), 0.50, max(q3 - q1, 0.05),
                facecolor=color, alpha=0.20, edgecolor=color, linewidth=1.3, zorder=3,
            ))
            ax.hlines(med, pos - 0.25, pos + 0.25, colors=color, linewidth=2.8, zorder=4)
            badge = {
                "boxstyle": "round,pad=0.20",
                "facecolor": "#FFFFFF",
                "edgecolor": color,
                "alpha": 0.96,
                "linewidth": 0.9,
            }
            ax.text(
                pos, q3 + 0.35, f"{format_vi_number(med, '.2f')}%",
                ha="center", va="bottom", fontsize=8.4, fontweight="bold",
                color="#0F172A", bbox=badge, zorder=6,
            )
        ax.set_xticks(positions, x_labels)
        ax.tick_params(colors="#334155", labelsize=8.8)
        ax.set_title(labels.get(mkt, mkt), fontsize=11, fontweight="bold", color="#0F172A", pad=8)
        if m_idx == 0:
            ax.set_ylabel("Biên độ điển hình theo mã (%)", fontsize=9.5, color="#1E293B")
    top_val = float(tickers["median_pct"].max()) if not tickers.empty else 10.0
    axes[0].set_ylim(0, max(top_val * 1.15, 1.0))
    fig.supxlabel("Nhóm mã trong danh mục Hugging Face", fontsize=9.5, color="#1E293B")
    total_hf = int(summary["so_ma"].sum())
    fig.suptitle(
        f"Phân rã 3 nhóm con trong danh mục Hugging Face theo sàn ({total_hf} mã)\n"
        "Hộp Q1–Q3, vạch đậm trung vị, chấm từng mã (%) và đường chấm ngang mức Đồng thuận",
        fontsize=10.4, fontweight="bold", color="#0F172A",
    )
    return fig
