"""Cac ham dinh dang truc, chu giai va dung khung bieu do Matplotlib."""

import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

COLORS = ["#0F766E", "#C2592B"]
REG_COLORS = ("#94A3B8", "#0F766E", "#C2592B")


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
) -> list[Figure]:
    """Ve bieu do trung vi danh muc, muc do dong thuan va do nhay ra soat.

    Tham so:
        baseline: Bang so sanh hai danh muc theo tung san giao dich.
        sensitivity: Bang kich ban truoc va sau khi tach nhom ra soat (neu co).
        labels: Dict nhan hien thi theo ma san.

    Tra ve:
        Danh sach Matplotlib Figure cho phan so sanh danh muc.

    Ngoai le:
        KeyError: Khi thieu cot so sanh bat buoc trong DataFrame.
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


def review_regression_figure(reg: pd.DataFrame, ridge_alpha: float) -> Figure:
    """Ve chenh lech nhom uu tien ra soat qua OLS va Ridge theo tung san.

    Tham so:
        reg: Bang hoi quy tra ve tu `controlled_review_regression`.
        ridge_alpha: Tham so phat L2 regularization cua mo hinh Ridge.

    Tra ve:
        Matplotlib Figure so sanh OLS va Ridge qua cac san.

    Ngoai le:
        KeyError: Khi thieu cot ket qua hoi quy bat buoc.
    """
    fig = Figure(figsize=(8.8, 5.0), layout="constrained", facecolor="#FFF")
    ax = fig.subplots()
    positions = np.arange(len(reg))
    width = 0.25
    specs = (
        ("chenh_ols_khong_kiem_soat_dpt", REG_COLORS[0], "OLS chưa kiểm soát"),
        ("chenh_ols_co_kiem_soat_dpt", REG_COLORS[1], "OLS có kiểm soát"),
        (
            "chenh_ridge_co_kiem_soat_dpt",
            REG_COLORS[2],
            f"Ridge (alpha={ridge_alpha})",
        ),
    )
    for idx, (col, color, label) in enumerate(specs):
        values = reg[col].to_numpy(dtype=float)
        bars = ax.bar(
            positions + (idx - 1) * width,
            values,
            width=width,
            color=color,
            edgecolor="white",
            linewidth=0.7,
            label=label,
        )
        ax.bar_label(
            bars, fmt="%+.2f", padding=3, fontsize=8.0, color="#1E293B"
        )
    ax.axhline(0, color="#334155", linewidth=1.0)
    ax.set_xticks(positions, reg["nhan_san"].tolist())
    r2_val = float(reg["r2_cv_ridge"].iloc[0])
    corr_val = float(reg["tuong_quan_gia_bien_do"].iloc[0])
    cov_text = str(reg["bien_kiem_soat"].iloc[0])
    subtitle = (
        f"Kiểm soát {cov_text} "
        f"(R² CV Ridge = {r2_val:.3f} · r giá–biên độ = {corr_val:+.3f})"
        if np.isfinite(r2_val) and np.isfinite(corr_val)
        else "Chênh lệch nhóm ưu tiên rà soát trước và sau kiểm soát biến nhiễu"
    )
    style_axes(
        ax,
        "Chênh lệch nhóm ưu tiên rà soát (OLS và Ridge kiểm soát biến nhiễu)",
        subtitle,
        "Sàn giao dịch",
        "Ưu tiên rà − Phần còn lại HF (điểm phần trăm)",
    )
    ax.margins(y=0.22)
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.19),
        ncols=3,
        frameon=True,
        facecolor="#FFFFFF",
        edgecolor="#E2E8F0",
        fontsize=8.5,
    )
    return fig
