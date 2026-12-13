"""Render descriptive, quarterly, and ML regression charts to PNG."""
from pathlib import Path

from matplotlib.axes import Axes
from matplotlib.figure import Figure
import numpy as np
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import ProjectError, order_markets
from .phan_tich import FINANCE_GROUPS, MARKET_GROUP, RangeAnalyzer
from .phan_tich_hoc_may import ExplanatoryModeler

GROUP_LABELS = ["Cả hai nguồn", "Chỉ một nguồn"]
COLORS = ["#0F766E", "#C2592B"]
SCENARIO_COLORS = ["#0F766E", "#D97706", "#2563EB", "#64748B", "#7C3AED"]
MARKET_COLORS = {"HOSE": "#2563EB", "HNX": "#D97706", "UPCOM": "#C2592B"}
REG_COLORS = ("#0F766E", "#C2592B", "#2563EB")


class ChartRenderer:
    """Create PNG charts from RangeAnalyzer and ExplanatoryModeler.

    Tham so:
        analyzer: Shared range analyzer.
        dpi: PNG resolution, at least 150.
    Tra ve:
        ChartRenderer instance.
    Ngoai le:
        ProjectError: Invalid analyzer or resolution.
    """

    CHART_FILES = (
        "h1_muc.png",
        "h2_do_nhay.png",
        "h3_phan_bo_ma.png",
        "h4_theo_quy.png",
        "h5_hoi_quy_kiem_soat.png",
    )

    def __init__(self, analyzer: RangeAnalyzer, dpi: int = 180) -> None:
        """Initialize renderer via composition with RangeAnalyzer.

        Tham so:
            analyzer: RangeAnalyzer providing stats and configuration.
            dpi: PNG export resolution in DPI (must be >= 150).
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `analyzer` or `dpi` is invalid.
        """
        if not isinstance(analyzer, RangeAnalyzer):
            raise ProjectError("ChartRenderer: invalid RangeAnalyzer")
        if isinstance(dpi, bool) or not isinstance(dpi, int) or dpi < 150:
            raise ProjectError("ChartRenderer: dpi must be an int >= 150")
        self.analyzer = analyzer
        self._dpi = dpi

    @classmethod
    def from_config_path(
        cls, config_path: str | Path = "cau_hinh.yaml", dpi: int = 180
    ) -> "ChartRenderer":
        """Create a ChartRenderer directly from a YAML config file.

        Tham so:
            config_path: Relative path to the YAML configuration file.
            dpi: PNG export resolution in DPI (must be >= 150).
        Tra ve:
            Initialized ChartRenderer instance.
        Ngoai le:
            ProjectError: If configuration or `dpi` is invalid.
        """
        return cls(RangeAnalyzer(load_config(config_path)), dpi=dpi)

    @property
    def dpi(self) -> int:
        """Return the configured PNG export resolution in DPI.

        Tham so:
            None.
        Tra ve:
            Integer resolution in dots per inch.
        Ngoai le:
            None.
        """
        return self._dpi

    def __repr__(self) -> str:
        """Return an unambiguous string representation."""
        return (
            f"{type(self).__name__}(dpi={self.dpi}, charts={len(self)})"
        )

    def __len__(self) -> int:
        """Return the maximum number of charts produced by render."""
        return len(self.CHART_FILES)

    def market_labels(self, markets: pd.Index | list[str]) -> list[str]:
        """Map internal market codes to display labels.

        Tham so:
            markets: Sequence or Index of internal market codes.
        Tra ve:
            Display labels in the same order as `markets`.
        Ngoai le:
            None.
        """
        labels = self.analyzer.market_labels
        return [labels.get(str(code), str(code)) for code in markets]

    @staticmethod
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

    @staticmethod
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

    @staticmethod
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

    @staticmethod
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

    def range_figure(self, levels: pd.DataFrame) -> Figure:
        """Plot group medians by market with y-axis starting at zero.

        Tham so:
            levels: Summary table from `RangeAnalyzer.group_levels`.
        Tra ve:
            Matplotlib Figure comparing both groups across markets.
        Ngoai le:
            None.
        """
        raw_medians = levels.pivot(
            index="market", columns="group", values="median_pct"
        ).reindex(columns=FINANCE_GROUPS)
        ordered = order_markets(raw_medians.index, self.analyzer.markets)
        medians = raw_medians.reindex(ordered)

        fig = Figure(
            figsize=(8.4, 4.9), layout="constrained", facecolor="#FFF"
        )
        ax = fig.subplots()
        positions = np.arange(len(medians))
        for index, group in enumerate(FINANCE_GROUPS):
            values = medians[group]
            bars = ax.bar(
                positions + (index - 0.5) * 0.36,
                values,
                width=0.36,
                color=COLORS[index],
                edgecolor="white",
                linewidth=0.8,
                label=GROUP_LABELS[index],
            )
            ax.bar_label(
                bars,
                fmt="%.2f%%",
                padding=3,
                fontsize=8.4,
                fontweight="bold",
                color="#1E293B",
            )
        self.annotate_range_gaps(ax, positions, medians)
        ax.set_xticks(positions, self.market_labels(medians.index))
        self.style_axes(
            ax,
            "Biên độ trong phiên theo thị trường và nhóm phân ngành",
            "Trung vị hai cấp (%): nhóm Cả hai nguồn luôn thấp hơn "
            "Chỉ một nguồn, mạnh nhất tại UPCoM",
            "Thị trường",
            "Biên độ điển hình (%)",
        )
        ax.set_ylim(bottom=0)
        ax.margins(y=0.30)
        self.style_legend(ax, loc="upper left")
        return fig

    def sensitivity_figure(self, gaps: pd.DataFrame) -> Figure:
        """Plot signed group gaps across weighting and cutoff scenarios.

        Tham so:
            gaps: Sensitivity table from `RangeAnalyzer.sensitivity`.
        Tra ve:
            Matplotlib Figure showing sensitivity across scenarios.
        Ngoai le:
            None.
        """
        fig = Figure(
            figsize=(8.6, 5.0), layout="constrained", facecolor="#FFF"
        )
        ax = fig.subplots()
        markets = pd.Index(
            order_markets(
                gaps["market"].drop_duplicates(), self.analyzer.markets
            )
        )
        positions = np.arange(len(markets))
        scenarios = gaps.groupby(["kich_ban", "nguong_phien"], sort=False)
        width = 0.76 / scenarios.ngroups
        labels = {"theo_ma": "Đều theo mã", "gop_phien": "Gộp phiên"}
        for i, ((scenario, cutoff), rows) in enumerate(scenarios):
            label = labels.get(scenario, f"≥ {cutoff} phiên/mã")
            values = rows.set_index("market")["chenh_dpt"].reindex(markets)
            x = positions + (i - (scenarios.ngroups - 1) / 2) * width
            color = SCENARIO_COLORS[i % len(SCENARIO_COLORS)]
            bars = ax.bar(
                x,
                values,
                width=width,
                color=color,
                edgecolor="white",
                linewidth=0.7,
                label=label,
            )
            ax.bar_label(
                bars, fmt="%+.2f", padding=3, fontsize=7.6, color="#1E293B"
            )
        ax.axhline(0, color="#334155", linewidth=1.0)
        ax.set_xticks(positions, self.market_labels(markets))
        self.style_axes(
            ax,
            "Độ nhạy chênh lệch theo cách tổng hợp và ngưỡng số phiên",
            "Cả hai − Chỉ một (đpt): giữ dấu âm ở mọi kịch bản; "
            "gộp phiên làm co mạnh chênh lệch UPCoM",
            "Thị trường (chỉ vẽ cột khi đủ cả hai nhóm)",
            "Cả hai − Chỉ một (điểm phần trăm)",
        )
        ax.margins(y=0.22)
        valid_gaps = gaps["chenh_dpt"].dropna()
        leg_loc = (
            "lower left"
            if not valid_gaps.empty and float(valid_gaps.max()) <= 0
            else "best"
        )
        self.style_legend(ax, loc=leg_loc)
        return fig

    def distribution_figure(self, df: pd.DataFrame) -> Figure:
        """Plot per-ticker median distribution on the largest-gap market.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Matplotlib Figure with boxplots and jittered ticker points.
        Ngoai le:
            ProjectError: If no market contains both comparison groups.
        """
        target = self.analyzer.largest_gap_market(df)
        label = self.analyzer.market_labels.get(target, target)
        tickers = self.analyzer.per_ticker(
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

        rng = np.random.default_rng(self.analyzer.seed)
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
        ax.set_ylim(bottom=0)
        ax.margins(y=0.16)
        self.style_axes(
            ax,
            f"Phân bố biên độ từng mã tại sàn chênh nhất ({label})",
            "Mỗi điểm là trung vị một mã cổ phiếu; "
            "nhóm Chỉ một nguồn phân tán rộng hơn rõ rệt",
            f"Nhóm phân ngành tại sàn {label}",
            "Trung vị biên độ theo mã (%)",
        )
        self.style_legend(ax, loc="upper left")
        return fig

    def quarterly_figure(self, qtr: pd.DataFrame) -> Figure:
        """Plot quarterly signed gaps across exchanges.

        Tham so:
            qtr: Quarterly summary table from `quarterly_summary`.
        Tra ve:
            Matplotlib Figure tracking quarterly signed gaps.
        Ngoai le:
            None.
        """
        fig = Figure(
            figsize=(8.6, 4.9), layout="constrained", facecolor="#FFF"
        )
        ax = fig.subplots()
        quarters = sorted(qtr["quarter"].unique())
        positions = np.arange(len(quarters))
        q_map = {q: idx for idx, q in enumerate(quarters)}
        markets = order_markets(
            qtr["market"].drop_duplicates(), self.analyzer.markets
        )
        labels = self.analyzer.market_labels
        focal = (
            "UPCOM"
            if "UPCOM" in markets
            else str(
                qtr.loc[qtr["chenh_dpt"].abs().idxmax(), "market"]
            )
            if not qtr["chenh_dpt"].dropna().empty
            else ""
        )
        for market in markets:
            sub = qtr[qtr["market"] == market].dropna(subset=["chenh_dpt"])
            if sub.empty:
                continue
            xs = [q_map[str(q)] for q in sub["quarter"]]
            ys = sub["chenh_dpt"].to_numpy(dtype=float)
            is_focal = market == focal
            ax.plot(
                xs,
                ys,
                marker="o",
                markersize=6.8 if is_focal else 5.8,
                markeredgecolor="white",
                markeredgewidth=0.9,
                linewidth=2.4 if is_focal else 1.8,
                color=MARKET_COLORS.get(market, "#555555"),
                label=labels.get(market, market),
                zorder=4 if is_focal else 3,
            )
            if is_focal:
                self.annotate_focal_series(ax, xs, ys)
        ax.axhline(0, color="#334155", linewidth=1.0, linestyle="--", zorder=2)
        ax.set_xticks(positions, quarters)
        self.style_axes(
            ax,
            "Diễn biến chênh lệch biên độ theo quý (07/2021–12/2022)",
            "Chênh lệch âm suốt 5 quý tại UPCoM trước khi đảo chiều "
            "trong quý 2022Q4",
            "Quý giao dịch",
            "Cả hai − Chỉ một (điểm phần trăm)",
        )
        ax.margins(y=0.24)
        y_low, y_high = ax.get_ylim()
        if y_low < 0:
            ax.axhspan(y_low, 0, color="#F1F5F9", alpha=0.6, zorder=0)
            ax.set_ylim(y_low, y_high)
        self.style_legend(ax, loc="upper left", ncol=3)
        return fig

    def regression_figure(self, reg: pd.DataFrame) -> Figure:
        """Plot unadjusted OLS, controlled OLS, and Ridge gaps by market.

        Tham so:
            reg: Regression table from `controlled_gap_regression`.
        Tra ve:
            Matplotlib Figure comparing covariate-adjusted market gaps.
        Ngoai le:
            None.
        """
        ordered = order_markets(reg["market"], self.analyzer.markets)
        reg_ord = (
            reg.set_index("market").reindex(ordered).reset_index()
        )
        fig = Figure(
            figsize=(8.6, 5.0), layout="constrained", facecolor="#FFF"
        )
        ax = fig.subplots()
        positions = np.arange(len(reg_ord))
        width = 0.25
        alpha_val = self.analyzer.settings.get("ridge_alpha", 1.0)
        specs = (
            (
                "chenh_ols_khong_kiem_soat_dpt",
                REG_COLORS[0],
                "OLS chưa kiểm soát",
            ),
            (
                "chenh_ols_co_kiem_soat_dpt",
                REG_COLORS[1],
                "OLS có kiểm soát",
            ),
            (
                "chenh_ridge_co_kiem_soat_dpt",
                REG_COLORS[2],
                f"Ridge (alpha={alpha_val})",
            ),
        )
        for idx, (col, color, label) in enumerate(specs):
            values = reg_ord[col].to_numpy(dtype=float)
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
                bars,
                fmt="%+.2f",
                padding=3,
                fontsize=8.1,
                fontweight="bold",
                color="#1E293B",
            )
        ax.axhline(0, color="#334155", linewidth=1.0)
        ax.set_xticks(positions, reg_ord["nhan_san"].tolist())
        r2_val = float(reg_ord["r2_cv_ridge"].iloc[0])
        corr_val = float(reg_ord["tuong_quan_gia_bien_do"].iloc[0])
        if np.isfinite(r2_val) and np.isfinite(corr_val):
            subtitle = (
                f"Kiểm soát log_so_phien, log_volume, log_close "
                f"(R² CV Ridge = {r2_val:.3f} · "
                f"r giá–biên độ = {corr_val:+.3f})"
            )
        else:
            subtitle = (
                "So sánh chênh lệch ước lượng trước và sau khi "
                "kiểm soát biến nhiễu"
            )
        self.style_axes(
            ax,
            "Chênh lệch ước lượng trước và sau khi kiểm soát biến nhiễu",
            subtitle,
            "Thị trường",
            "Cả hai − Chỉ một (điểm phần trăm)",
        )
        ax.margins(y=0.22)
        all_vals = reg_ord[
            [
                "chenh_ols_khong_kiem_soat_dpt",
                "chenh_ols_co_kiem_soat_dpt",
                "chenh_ridge_co_kiem_soat_dpt",
            ]
        ].to_numpy(dtype=float)
        leg_loc = (
            "lower left"
            if np.isfinite(all_vals).all() and float(all_vals.max()) <= 0
            else "best"
        )
        self.style_legend(ax, loc=leg_loc)
        return fig

    def save(self, fig: Figure, output: Path, filename: str) -> Path:
        """Save a Matplotlib figure as a PNG file into `output`.

        Tham so:
            fig: Matplotlib Figure instance to save.
            output: Destination directory Path.
            filename: Output PNG filename.
        Tra ve:
            Path to the written PNG file.
        Ngoai le:
            ProjectError: If the path is a symlink or cannot be written.
        """
        path = output / filename
        try:
            output.mkdir(parents=True, exist_ok=True)
            if path.is_symlink():
                raise ProjectError(f"{path}: image path is a symbolic link")
            fig.savefig(path, dpi=self._dpi)
        except OSError as exc:
            raise ProjectError(f"{path}: cannot save chart ({exc})") from exc
        return path

    def render(self, df: pd.DataFrame, output: Path) -> list[Path]:
        """Validate data and save charts into `output`.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            output: Destination directory Path.
        Tra ve:
            List of Paths to the generated PNG chart files.
        Ngoai le:
            ProjectError: If validation fails or writing images fails.
        """
        levels = self.analyzer.group_levels(df)
        gaps = self.analyzer.sensitivity(df)
        has_date = "date" in df.columns
        qtr = self.analyzer.quarterly_summary(df) if has_date else None
        reg = (
            ExplanatoryModeler(self.analyzer).controlled_gap_regression(df)
            if has_date
            else None
        )
        paths = [
            self.save(self.range_figure(levels), output, self.CHART_FILES[0]),
            self.save(
                self.sensitivity_figure(gaps), output, self.CHART_FILES[1]
            ),
        ]
        if has_date and qtr is not None and reg is not None:
            paths.extend(
                [
                    self.save(
                        self.distribution_figure(df),
                        output,
                        self.CHART_FILES[2],
                    ),
                    self.save(
                        self.quarterly_figure(qtr), output, self.CHART_FILES[3]
                    ),
                    self.save(
                        self.regression_figure(reg),
                        output,
                        self.CHART_FILES[4],
                    ),
                ]
            )
        return paths


def ve_bieu_do(df: pd.DataFrame, thu_muc_ra: str | Path) -> list[Path]:
    """Luu cac bieu do phan tich vao thu_muc_ra.

    Tham so:
        df: bang phien giao dich da lam sach.
        thu_muc_ra: thu muc luu cac anh bieu do.
    Tra ve:
        Danh sach duong dan den cac anh PNG.
    Ngoai le:
        ProjectError: khi du lieu hoac thu muc dich khong hop le.
    """
    return ChartRenderer(RangeAnalyzer(load_config())).render(
        df, Path(thu_muc_ra)
    )
