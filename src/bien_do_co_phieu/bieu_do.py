"""Render descriptive, quarterly, and ML regression charts to PNG."""
from pathlib import Path

from matplotlib.figure import Figure
import numpy as np
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import ProjectError
from .phan_tich import FINANCE_GROUPS, MARKET_GROUP, RangeAnalyzer
from .phan_tich_hoc_may import ExplanatoryModeler

GROUP_LABELS = ["Cả hai nguồn", "Chỉ một nguồn"]
COLORS = ["#007A78", "#B35A24"]
MARKET_COLORS = {"HOSE": "#0072B2", "HNX": "#E69F00", "UPCOM": "#D55E00"}


class ChartRenderer:
    """Create PNG charts from RangeAnalyzer and ExplanatoryModeler."""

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

    def range_figure(self, levels: pd.DataFrame) -> Figure:
        """Plot group medians by market with y-axis starting at zero.

        Tham so:
            levels: Summary table from `RangeAnalyzer.group_levels`.
        Tra ve:
            Matplotlib Figure comparing both groups across markets.
        Ngoai le:
            None.
        """
        medians = levels.pivot(
            index="market", columns="group", values="median_pct"
        )
        fig = Figure(figsize=(8, 4.6), layout="constrained")
        ax = fig.subplots()
        positions = np.arange(len(medians))
        for index, group in enumerate(FINANCE_GROUPS):
            values = medians.reindex(columns=FINANCE_GROUPS)[group]
            bars = ax.bar(
                positions + (index - 0.5) * 0.36,
                values,
                width=0.36,
                color=COLORS[index],
                label=GROUP_LABELS[index],
            )
            ax.bar_label(bars, fmt="%.3f", padding=3, fontsize=8)
        ax.set_xticks(positions, self.market_labels(medians.index))
        ax.set(
            xlabel="Thị trường",
            ylabel="Biên độ điển hình (%)",
            title=(
                "Biên độ trong phiên theo thị trường "
                "và nhóm phân ngành"
            ),
        )
        ax.set_ylim(bottom=0)
        ax.margins(y=0.24)
        ax.legend(loc="upper left")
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
        fig = Figure(figsize=(8, 4.8), layout="constrained")
        ax = fig.subplots()
        markets = pd.Index(gaps["market"].drop_duplicates())
        positions = np.arange(len(markets))
        scenarios = gaps.groupby(["kich_ban", "nguong_phien"], sort=False)
        width = 0.76 / scenarios.ngroups
        labels = {"theo_ma": "Đều theo mã", "gop_phien": "Gộp phiên"}
        for i, ((scenario, cutoff), rows) in enumerate(scenarios):
            label = labels.get(scenario, f"≥ {cutoff} phiên/mã")
            values = rows.set_index("market")["chenh_dpt"].reindex(markets)
            x = positions + (i - (scenarios.ngroups - 1) / 2) * width
            bars = ax.bar(x, values, width=width, label=label)
            ax.bar_label(bars, fmt="%+.3f", padding=3, fontsize=7)
        ax.axhline(0, color="#444444", linewidth=0.8)
        ax.set_xticks(positions, self.market_labels(markets))
        ax.set(
            xlabel="Thị trường, chỉ vẽ cột khi đủ hai nhóm",
            ylabel="Cả hai − Chỉ một (điểm phần trăm)",
            title=(
                "Độ nhạy theo cách tổng hợp "
                "và số phiên tối thiểu"
            ),
        )
        ax.margins(y=0.2)
        ax.legend()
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

        fig = Figure(figsize=(8, 4.8), layout="constrained")
        ax = fig.subplots()
        bp = ax.boxplot(
            [both_vals, one_vals],
            positions=[1.0, 2.0],
            widths=0.28,
            patch_artist=True,
            showfliers=False,
            medianprops={"color": "#111111", "linewidth": 2.0},
        )
        for patch, color in zip(bp["boxes"], COLORS):
            patch.set_facecolor(color)
            patch.set_alpha(0.30)

        rng = np.random.default_rng(self.analyzer.seed)
        names = (
            f"Cả hai nguồn (n={len(both_vals)})",
            f"Chỉ một nguồn (n={len(one_vals)})",
        )
        for pos, vals, color, name in zip(
            (1.0, 2.0), (both_vals, one_vals), COLORS, names
        ):
            jitter = rng.uniform(-0.09, 0.09, size=len(vals))
            ax.scatter(
                pos + jitter,
                vals,
                color=color,
                alpha=0.78,
                edgecolors="white",
                linewidths=0.6,
                s=42,
                zorder=3,
                label=name,
            )
            med_val = float(np.median(vals))
            ax.text(
                pos + 0.24,
                med_val,
                f"TV={med_val:.2f}%",
                va="center",
                ha="left",
                fontsize=8.5,
                fontweight="bold",
            )
        ax.set_xticks([1.0, 2.0], ["Cả hai nguồn", "Chỉ một nguồn"])
        ax.set_xlim(0.45, 2.65)
        ax.set_ylim(bottom=0)
        ax.margins(y=0.15)
        ax.set(
            xlabel=f"Nhóm phân ngành tại sàn {label}",
            ylabel="Trung vị biên độ theo mã (%)",
            title=(
                f"Phân bố biên độ từng mã tại sàn "
                f"chênh nhất ({label})"
            ),
        )
        ax.legend(loc="upper left")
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
        fig = Figure(figsize=(8.4, 4.6), layout="constrained")
        ax = fig.subplots()
        quarters = sorted(qtr["quarter"].unique())
        positions = np.arange(len(quarters))
        q_map = {q: idx for idx, q in enumerate(quarters)}
        markets = self.analyzer.markets
        labels = self.analyzer.market_labels
        for market in markets:
            sub = qtr[qtr["market"] == market].dropna(subset=["chenh_dpt"])
            if sub.empty:
                continue
            xs = [q_map[str(q)] for q in sub["quarter"]]
            ys = sub["chenh_dpt"].to_numpy(dtype=float)
            ax.plot(
                xs,
                ys,
                marker="o",
                linewidth=2.0,
                color=MARKET_COLORS.get(market, "#555555"),
                label=labels.get(market, market),
            )
        ax.axhline(0, color="#444444", linewidth=0.9, linestyle="--")
        ax.set_xticks(positions, quarters)
        ax.set(
            xlabel="Quý giao dịch",
            ylabel="Cả hai − Chỉ một (điểm phần trăm)",
            title=(
                "Diễn biến chênh lệch biên độ theo quý "
                "(07/2021–12/2022)"
            ),
        )
        ax.margins(y=0.18)
        ax.legend()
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
        fig = Figure(figsize=(8.4, 4.8), layout="constrained")
        ax = fig.subplots()
        positions = np.arange(len(reg))
        width = 0.25
        alpha_val = self.analyzer.settings.get("ridge_alpha", 1.0)
        specs = (
            (
                "chenh_ols_khong_kiem_soat_dpt",
                "#007A78",
                "OLS chưa kiểm soát",
            ),
            ("chenh_ols_co_kiem_soat_dpt", "#B35A24", "OLS có kiểm soát"),
            (
                "chenh_ridge_co_kiem_soat_dpt",
                "#0072B2",
                f"Ridge (alpha={alpha_val})",
            ),
        )
        for idx, (col, color, label) in enumerate(specs):
            values = reg[col].to_numpy(dtype=float)
            bars = ax.bar(
                positions + (idx - 1) * width,
                values,
                width=width,
                color=color,
                label=label,
            )
            ax.bar_label(bars, fmt="%+.2f", padding=3, fontsize=7.5)
        ax.axhline(0, color="#444444", linewidth=0.9)
        ax.set_xticks(positions, reg["nhan_san"].tolist())
        ax.set(
            xlabel="Thị trường",
            ylabel="Cả hai − Chỉ một (điểm phần trăm)",
            title=(
                "Chênh lệch ước lượng trước và sau khi "
                "kiểm soát biến nhiễu"
            ),
        )
        ax.margins(y=0.22)
        ax.legend()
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
