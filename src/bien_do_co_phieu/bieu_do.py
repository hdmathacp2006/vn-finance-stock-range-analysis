"""Render descriptive catalog comparison charts to PNG."""
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from .cau_hinh import load_config
from .lop_co_so import ProjectError, order_markets
from .phan_tich import FINANCE_GROUPS, RangeAnalyzer, ReportChecks
from .trinh_bay_bieu_do import (
    catalog_figures,
    COLORS,
    annotate_focal_series,
    annotate_range_gaps,
    style_axes,
    style_legend,
)

GROUP_LABELS = ["Cả hai nguồn", "Chỉ một nguồn"]
SCENARIO_COLORS = ["#0F766E", "#D97706", "#2563EB", "#64748B", "#7C3AED"]


class ChartRenderer:
    """Create PNG charts from RangeAnalyzer.

    Tham so:
        analyzer: Shared range analyzer.
        dpi: PNG resolution, at least 150.
    Tra ve:
        ChartRenderer instance.
    Ngoai le:
        ProjectError: Invalid analyzer or resolution.
    """

    CHART_FILES = (
        "h1_so_sanh_danh_muc.png",
        "h2_giao_va_bat_dong.png",
        "h3_do_nhay_danh_muc.png",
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
        if "subgroup" not in df:
            levels = self.analyzer.group_levels(df)
            gaps = self.analyzer.sensitivity(df)
            return [
                self.save(self.range_figure(levels), output, "h1_muc.png"),
                self.save(self.sensitivity_figure(gaps), output, "h2_do_nhay.png"),
            ]
        checks = ReportChecks(self.analyzer.config["doi_chieu"])
        if {"industry", "sector"}.issubset(df):
            baseline, _, sensitivity = checks.tables(df)
        else:
            baseline = checks.compare_catalogs(df)
            sensitivity = None
        figures = catalog_figures(baseline, sensitivity, self.analyzer.market_labels)
        return [self.save(fig, output, name) for fig, name in zip(figures, self.CHART_FILES)]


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
