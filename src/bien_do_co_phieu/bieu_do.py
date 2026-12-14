"""Render descriptive, quarterly, and ML regression charts to PNG."""
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from .cau_hinh import load_config
from .lop_co_so import ProjectError, order_markets
from .phan_tich import FINANCE_GROUPS, ExplanatoryModeler, RangeAnalyzer
from .trinh_bay_bieu_do import (
    COLORS,
    annotate_focal_series,
    annotate_range_gaps,
    distribution_figure,
    range_subtitle,
    style_axes,
    style_legend,
)

GROUP_LABELS = ["Cả hai nguồn", "Chỉ một nguồn"]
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

    style_axes = staticmethod(style_axes)
    style_legend = staticmethod(style_legend)
    annotate_range_gaps = staticmethod(annotate_range_gaps)
    annotate_focal_series = staticmethod(annotate_focal_series)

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
        subtitle = range_subtitle(medians, self.analyzer.market_labels)
        self.style_axes(
            ax,
            "Biên độ trong phiên theo thị trường và nhóm phân ngành",
            subtitle,
            "Thị trường",
            "Biên độ điển hình (%)",
        )
        ax.margins(y=0.30)
        ax.set_ylim(bottom=0)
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
            "Cả hai − Chỉ một (đpt): so sánh theo cách tổng hợp "
            "và ngưỡng số phiên",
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
        """Plot per-ticker medians on the largest-gap market.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Matplotlib Figure with boxplots and jittered ticker points.
        Ngoai le:
            ProjectError: If no market contains both comparison groups.
        """
        return distribution_figure(self.analyzer, df)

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
        valid_q = qtr.dropna(subset=["chenh_dpt"])
        focal = (
            str(valid_q.loc[valid_q["chenh_dpt"].abs().idxmax(), "market"])
            if not valid_q.empty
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
        focal_lbl = labels.get(focal, focal)
        q_subtitle = (
            f"Cả hai − Chỉ một (đpt) theo từng quý; "
            f"nhấn mạnh {focal_lbl}"
            if focal
            else "Cả hai − Chỉ một (đpt) theo từng quý"
        )
        self.style_axes(
            ax,
            "Diễn biến chênh lệch biên độ theo quý (07/2021–12/2022)",
            q_subtitle,
            "Quý giao dịch",
            "Cả hai − Chỉ một (điểm phần trăm)",
        )
        ax.margins(y=0.24)
        y_low, y_high = ax.get_ylim()
        if y_low < 0:
            ax.axhspan(y_low, 0, color="#F1F5F9", alpha=0.6, zorder=0)
            ax.set_ylim(y_low, y_high)
        if ax.get_legend_handles_labels()[0]:
            self.style_legend(ax, loc="upper left", ncol=3)
        return fig

    def regression_figure(self, reg: pd.DataFrame) -> Figure:
        """Plot OLS, controlled OLS, and Ridge gaps by market.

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
        cov_text = str(reg_ord["bien_kiem_soat"].iloc[0])
        if np.isfinite(r2_val) and np.isfinite(corr_val):
            subtitle = (
                f"Kiểm soát {cov_text} "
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
