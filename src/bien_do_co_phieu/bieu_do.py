"""Render descriptive charts for intraday stock range comparisons."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import ProjectError
from .phan_tich import (
    ExplanatoryModeler,
    RangeAnalyzer,
    StatisticalInferenceAnalyzer,
)


class ChartRenderer:
    """Create publication-ready PNG figures from RangeAnalyzer outputs."""

    CHART_FILES = (
        "h1_muc_bien_do_theo_san.png",
        "h2_do_nhay_trong_so_nguong.png",
        "h3_phan_bo_theo_ma.png",
        "h4_chenh_lech_theo_quy.png",
        "h5_kiem_dinh_va_kiem_soat.png",
    )
    COLOR_BOTH = "#1f4e78"
    COLOR_ONE = "#d95f02"
    MARKET_COLORS = ("#1b9e77", "#7570b3", "#e7298a", "#66a61e")

    def __init__(
        self,
        analyzer: RangeAnalyzer,
        config: dict | None = None,
        dpi: int = 150,
    ) -> None:
        """Initialize the renderer via composition with RangeAnalyzer.

        Tham so:
            analyzer: RangeAnalyzer instance providing summary tables.
            config: Optional config dict; defaults to `analyzer.config`.
            dpi: Output PNG resolution, must be at least 150.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If analyzer type or dpi value is invalid.
        """
        if not isinstance(analyzer, RangeAnalyzer):
            raise ProjectError(
                "ChartRenderer: analyzer must be a RangeAnalyzer"
            )
        if isinstance(dpi, bool) or not isinstance(dpi, int) or dpi < 150:
            raise ProjectError("ChartRenderer: dpi must be an int >= 150")
        self.analyzer = analyzer
        self.inference = StatisticalInferenceAnalyzer(analyzer)
        self.modeler = ExplanatoryModeler(analyzer)
        self.config = config if config is not None else analyzer.config
        self._dpi = dpi

    @classmethod
    def from_config_path(
        cls, config_path: str | Path = "cau_hinh.yaml", dpi: int = 150
    ) -> "ChartRenderer":
        """Create a ChartRenderer directly from a YAML config file.

        Tham so:
            config_path: Relative path to the YAML configuration file.
            dpi: Output PNG resolution, must be at least 150.
        Tra ve:
            Initialized ChartRenderer instance.
        Ngoai le:
            ProjectError: If configuration or dpi is invalid.
        """
        cfg = load_config(config_path)
        return cls(RangeAnalyzer(cfg), config=cfg, dpi=dpi)

    @property
    def chart_names(self) -> tuple[str, ...]:
        """Return the ordered tuple of output PNG filenames.

        Tham so:
            None.
        Tra ve:
            Tuple of four chart filenames.
        Ngoai le:
            None.
        """
        return self.CHART_FILES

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

    @staticmethod
    def format_gap_label(value: float) -> str:
        """Format a signed percentage-point gap for chart annotations.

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

    def __repr__(self) -> str:
        """Return an unambiguous string representation of the renderer."""
        return (
            f"{type(self).__name__}(dpi={self.dpi}, "
            f"charts={len(self)})"
        )

    def __len__(self) -> int:
        """Return the number of charts produced by render_all."""
        return len(self.CHART_FILES)

    def save_figure(self, fig: plt.Figure, out_path: Path) -> Path:
        """Save a Matplotlib figure safely and always close it.

        Tham so:
            fig: Matplotlib Figure object to save.
            out_path: Destination PNG file path.
        Tra ve:
            Path to the written PNG file.
        Ngoai le:
            ProjectError: If saving the figure fails.
        """
        try:
            fig.tight_layout()
            fig.savefig(out_path, dpi=self.dpi)
        except OSError as exc:
            raise ProjectError(
                f"{out_path}: failed to save chart ({exc})"
            ) from exc
        finally:
            plt.close(fig)
        return out_path

    def plot_market_levels(
        self, df: pd.DataFrame, out_dir: Path
    ) -> Path:
        """Plot two-level median range with Q1-Q3 intervals by market.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            out_dir: Destination directory for the PNG chart.
        Tra ve:
            Path to the generated `h1_muc_bien_do_theo_san.png` file.
        Ngoai le:
            ProjectError: If data validation or file saving fails.
        """
        summary = self.analyzer.summarize(df, ["market", "group"])
        markets = self.analyzer.ordered_markets(summary["market"].unique())
        labels = [
            self.analyzer.market_labels.get(m, m) for m in markets
        ]
        x = np.arange(len(markets), dtype=float)
        width = 0.36
        fig, ax = plt.subplots(figsize=(9.0, 5.2))
        max_top = 0.0
        specs = (
            (
                self.analyzer.GROUP_BOTH,
                -width / 2,
                self.COLOR_BOTH,
                "Ca hai danh muc tai chinh",
            ),
            (
                self.analyzer.GROUP_ONE,
                width / 2,
                self.COLOR_ONE,
                "Chi mot danh muc tai chinh",
            ),
        )
        for group_key, offset, color, legend_label in specs:
            sub = summary[summary["group"] == group_key].set_index("market")
            meds = [
                float(sub.loc[m, "trung_vi"]) if m in sub.index else 0.0
                for m in markets
            ]
            q1s = [
                float(sub.loc[m, "q1"]) if m in sub.index else 0.0
                for m in markets
            ]
            q3s = [
                float(sub.loc[m, "q3"]) if m in sub.index else 0.0
                for m in markets
            ]
            counts = [
                int(sub.loc[m, "so_ma"]) if m in sub.index else 0
                for m in markets
            ]
            yerr = np.array(
                [
                    [max(0.0, m_val - q1) for m_val, q1 in zip(meds, q1s)],
                    [max(0.0, q3 - m_val) for m_val, q3 in zip(meds, q3s)],
                ]
            )
            if q3s:
                max_top = max(max_top, max(q3s))
            bars = ax.bar(
                x + offset,
                meds,
                width=width,
                color=color,
                alpha=0.9,
                label=legend_label,
                yerr=yerr,
                capsize=4,
            )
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
        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.set_ylim(0.0, max(1.0, max_top * 1.28))
        ax.set_xlabel("San giao dich")
        ax.set_ylabel("Trung vi bien do gia theo ma (%)")
        ax.set_title("Bien do gia trong phien theo san va nhom phan nganh")
        ax.legend(loc="upper right")
        ax.grid(axis="y", linestyle=":", alpha=0.5)
        return self.save_figure(fig, out_dir / self.CHART_FILES[0])

    def plot_sensitivity(
        self, df: pd.DataFrame, out_dir: Path
    ) -> Path:
        """Plot signed group gaps across weighting and session filters.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            out_dir: Destination directory for the PNG chart.
        Tra ve:
            Path to the generated `h2_do_nhay_trong_so_nguong.png`.
        Ngoai le:
            ProjectError: If data validation or file saving fails.
        """
        sens = self.analyzer.sensitivity_comparison(df)
        methods = list(dict.fromkeys(sens["phuong_phap"].tolist()))
        method_labels = {
            "bang_nhau": "Bang nhau (2 cap)",
            "gop_phien": "Gop phien",
        }
        for k in self.analyzer.thresholds:
            method_labels[f"nguong_{k}_phien"] = f">= {k} phien"
        markets = self.analyzer.ordered_markets(sens["market"].unique())
        x = np.arange(len(methods), dtype=float)
        width = min(0.25, 0.72 / max(1, len(markets)))
        fig, ax = plt.subplots(figsize=(9.6, 5.2))
        offsets = np.linspace(
            -width * (len(markets) - 1) / 2,
            width * (len(markets) - 1) / 2,
            len(markets),
        )
        for idx, (market, offset) in enumerate(zip(markets, offsets)):
            sub = sens[sens["market"] == market].set_index("phuong_phap")
            vals = [
                float(sub.loc[m, "chenh_dpt"])
                if m in sub.index and pd.notna(sub.loc[m, "chenh_dpt"])
                else np.nan
                for m in methods
            ]
            label = self.analyzer.market_labels.get(market, market)
            color = self.MARKET_COLORS[idx % len(self.MARKET_COLORS)]
            bars = ax.bar(
                x + offset,
                np.nan_to_num(vals, nan=0.0),
                width=width,
                color=color,
                alpha=0.9,
                label=label,
            )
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
        ax.axhline(
            0.0,
            color="#333333",
            linewidth=1.0,
            linestyle="--",
            label="Moc 0 dpt",
        )
        ax.set_xticks(x)
        ax.set_xticklabels([method_labels.get(m, m) for m in methods])
        ax.set_xlabel("Phuong phap tong hop va nguong so phien")
        ax.set_ylabel("Chenh lech (diem phan tram, Ca hai - Chi mot)")
        ax.set_title("Do nhay chenh lech bien do theo cach tinh va nguong")
        ax.legend(loc="best")
        ax.grid(axis="y", linestyle=":", alpha=0.5)
        return self.save_figure(fig, out_dir / self.CHART_FILES[1])

    def plot_ticker_distribution(
        self, df: pd.DataFrame, out_dir: Path
    ) -> Path:
        """Plot ticker-level range distribution on the largest-gap market.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            out_dir: Destination directory for the PNG chart.
        Tra ve:
            Path to the generated `h3_phan_bo_theo_ma.png` file.
        Ngoai le:
            ProjectError: If data validation or file saving fails.
        """
        target = self.analyzer.largest_gap_market(df)
        target_label = self.analyzer.market_labels.get(target, target)
        sub = df[df["market"] == target]
        per_ticker = self.analyzer.ticker_medians(sub, extra_cols=["group"])
        both_vals = per_ticker.loc[
            per_ticker["group"] == self.analyzer.GROUP_BOTH, "trung_vi_ma"
        ].to_numpy(dtype=float)
        one_vals = per_ticker.loc[
            per_ticker["group"] == self.analyzer.GROUP_ONE, "trung_vi_ma"
        ].to_numpy(dtype=float)
        rng = np.random.default_rng(int(self.config["seed"]))
        fig, ax = plt.subplots(figsize=(8.4, 5.2))
        bp = ax.boxplot(
            [both_vals, one_vals],
            positions=[1.0, 2.0],
            widths=0.42,
            patch_artist=True,
            showfliers=False,
            medianprops={"color": "#111111", "linewidth": 2.0},
        )
        colors = (self.COLOR_BOTH, self.COLOR_ONE)
        names = (
            f"Ca hai danh muc (n={len(both_vals)})",
            f"Chi mot danh muc (n={len(one_vals)})",
        )
        for patch, color in zip(bp["boxes"], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.35)
        for pos, vals, color, lbl in zip(
            (1.0, 2.0), (both_vals, one_vals), colors, names
        ):
            jitter = rng.uniform(-0.12, 0.12, size=len(vals))
            ax.scatter(
                pos + jitter,
                vals,
                color=color,
                alpha=0.85,
                s=34,
                zorder=3,
                label=lbl,
            )
            med_val = float(np.median(vals))
            ax.text(
                pos + 0.24,
                med_val,
                f"TV={med_val:.2f}%",
                va="center",
                ha="left",
                fontsize=9,
                fontweight="bold",
            )
        all_vals = np.concatenate([both_vals, one_vals])
        ax.set_xticks([1.0, 2.0])
        ax.set_xticklabels(["Ca hai danh muc", "Chi mot danh muc"])
        ax.set_xlim(0.45, 2.75)
        ax.set_ylim(0.0, max(1.0, float(np.max(all_vals)) * 1.18))
        ax.set_xlabel(f"Nhom phan nganh tai san {target_label}")
        ax.set_ylabel("Trung vi bien do theo tung ma (%)")
        ax.set_title(
            f"Phan bo bien do tung ma tai san chenh lon nhat ({target_label})"
        )
        ax.legend(loc="upper right")
        ax.grid(axis="y", linestyle=":", alpha=0.5)
        return self.save_figure(fig, out_dir / self.CHART_FILES[2])

    def plot_quarterly_gaps(
        self, df: pd.DataFrame, out_dir: Path
    ) -> Path:
        """Plot quarterly signed group gaps across stock markets.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            out_dir: Destination directory for the PNG chart.
        Tra ve:
            Path to the generated `h4_chenh_lech_theo_quy.png` file.
        Ngoai le:
            ProjectError: If data validation or file saving fails.
        """
        qtr = self.analyzer.quarterly_summary(df)
        quarters = sorted(qtr["quarter"].unique())
        x = np.arange(len(quarters), dtype=float)
        fig, ax = plt.subplots(figsize=(9.2, 5.2))
        markets = self.analyzer.ordered_markets(qtr["market"].unique())
        for idx, market in enumerate(markets):
            sub = qtr[qtr["market"] == market].set_index("quarter")
            y = [
                float(sub.loc[q, "chenh_dpt"])
                if q in sub.index and pd.notna(sub.loc[q, "chenh_dpt"])
                else np.nan
                for q in quarters
            ]
            label = self.analyzer.market_labels.get(market, market)
            color = self.MARKET_COLORS[idx % len(self.MARKET_COLORS)]
            ax.plot(
                x,
                y,
                marker="o",
                linewidth=2.0,
                color=color,
                label=label,
            )
        ax.axhline(
            0.0,
            color="#333333",
            linewidth=1.0,
            linestyle="--",
            label="Moc 0 dpt",
        )
        ax.set_xticks(x)
        ax.set_xticklabels(quarters)
        ax.set_xlabel("Quy giao dich")
        ax.set_ylabel("Chenh lech (diem phan tram, Ca hai - Chi mot)")
        ax.set_title("Dien bien chenh lech bien do theo quy va san")
        ax.legend(loc="best")
        ax.grid(True, linestyle=":", alpha=0.5)
        return self.save_figure(fig, out_dir / self.CHART_FILES[3])

    def plot_inference_and_adjusted_gaps(
        self, df: pd.DataFrame, out_dir: Path
    ) -> Path:
        """Plot Holm-adjusted tests, bootstrap CIs, and OLS/Ridge gaps.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            out_dir: Destination directory for the PNG chart.
        Tra ve:
            Path to `h5_kiem_dinh_va_kiem_soat.png`.
        Ngoai le:
            ProjectError: If inference, modeling, or saving fails.
        """
        inf = self.inference.market_inference(df)
        reg = self.modeler.controlled_gap_regression(df)
        fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(11.8, 5.2))

        y_pos = np.arange(len(inf), dtype=float)
        gaps = inf["chenh_dpt"].to_numpy(dtype=float)
        lows = np.maximum(0.0, gaps - inf["ci_thap_95"].to_numpy(dtype=float))
        highs = np.maximum(0.0, inf["ci_cao_95"].to_numpy(dtype=float) - gaps)
        ax_l.errorbar(
            gaps,
            y_pos,
            xerr=[lows, highs],
            fmt="o",
            color=self.COLOR_BOTH,
            ecolor="#4f81bd",
            elinewidth=2.0,
            capsize=5,
            label="Chenh trung vi va KTC 95%",
        )
        ax_l.axvline(
            0.0,
            color="#333333",
            linewidth=1.0,
            linestyle="--",
            label="Moc 0 dpt",
        )
        for yi, (_, row) in zip(y_pos, inf.iterrows()):
            p_holm = float(row["p_holm"])
            delta = float(row["cliffs_delta"])
            ax_l.text(
                float(row["ci_cao_95"]) + 0.12,
                yi,
                f"p_H={p_holm:.3f}, d={delta:+.2f}",
                va="center",
                ha="left",
                fontsize=8.2,
            )
        min_x = float(np.min(inf["ci_thap_95"]))
        max_x = float(np.max(inf["ci_cao_95"]))
        span = max(1.0, max_x - min_x)
        ax_l.set_xlim(min_x - 0.12 * span, max_x + 0.62 * span)
        ax_l.set_yticks(y_pos)
        ax_l.set_yticklabels(inf["nhan_san"].tolist())
        ax_l.invert_yaxis()
        ax_l.set_xlabel("Chenh lech (diem phan tram, Ca hai - Chi mot)")
        ax_l.set_title("Kiem dinh Mann-Whitney U (Holm) va KTC Bootstrap 95%")
        ax_l.legend(loc="lower left", fontsize=8.2)
        ax_l.grid(axis="x", linestyle=":", alpha=0.5)

        x = np.arange(len(reg), dtype=float)
        width = 0.26
        ols_raw = reg["chenh_ols_khong_kiem_soat_dpt"].to_numpy(dtype=float)
        ols_adj = reg["chenh_ols_co_kiem_soat_dpt"].to_numpy(dtype=float)
        ridge_adj = reg["chenh_ridge_co_kiem_soat_dpt"].to_numpy(dtype=float)
        specs = (
            (-width, ols_raw, self.COLOR_BOTH, "OLS khong kiem soat"),
            (0.0, ols_adj, self.COLOR_ONE, "OLS co kiem soat"),
            (width, ridge_adj, "#7570b3", "Ridge (phu, alpha=1)"),
        )
        for offset, vals, color, label in specs:
            bars = ax_r.bar(
                x + offset,
                vals,
                width=width,
                color=color,
                alpha=0.9,
                label=label,
            )
            for bar in bars:
                val = float(bar.get_height())
                va = "bottom" if val >= 0 else "top"
                pad = 0.05 if val >= 0 else -0.05
                ax_r.text(
                    bar.get_x() + bar.get_width() / 2,
                    val + pad,
                    f"{val:+.2f}",
                    ha="center",
                    va=va,
                    fontsize=7.6,
                )
        ax_r.axhline(
            0.0,
            color="#333333",
            linewidth=1.0,
            linestyle="--",
            label="Moc 0 dpt",
        )
        ax_r.set_xticks(x)
        ax_r.set_xticklabels(reg["nhan_san"].tolist())
        ax_r.set_xlabel("San giao dich")
        ax_r.set_ylabel("Chenh lech (diem phan tram)")
        ax_r.set_title("So sanh OLS khong/co kiem soat va Ridge")
        ax_r.legend(loc="best", fontsize=8.0)
        ax_r.grid(axis="y", linestyle=":", alpha=0.5)
        return self.save_figure(fig, out_dir / self.CHART_FILES[4])

    def render_all(
        self, df: pd.DataFrame, thu_muc_ra: str | Path
    ) -> list[Path]:
        """Validate data and export all five PNG charts into `thu_muc_ra`.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            thu_muc_ra: Directory path where PNG charts are written.
        Tra ve:
            List of Paths to the five generated PNG files.
        Ngoai le:
            ProjectError: If input data is invalid or output fails.
        """
        valid = self.analyzer.validate_frame(
            df, self.analyzer.REQUIRED_CLEAN_COLS, "ve_bieu_do"
        )
        out_dir = Path(thu_muc_ra)
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ProjectError(
                f"{out_dir}: cannot create output directory ({exc})"
            ) from exc
        return [
            self.plot_market_levels(valid, out_dir),
            self.plot_sensitivity(valid, out_dir),
            self.plot_ticker_distribution(valid, out_dir),
            self.plot_quarterly_gaps(valid, out_dir),
            self.plot_inference_and_adjusted_gaps(valid, out_dir),
        ]


def ve_bieu_do(
    df: pd.DataFrame, thu_muc_ra: str | Path
) -> list[Path]:
    """Ve cac bieu do ket qua va luu duoi dang tep PNG.

    Tham so:
        df: bang du lieu da lam sach.
        thu_muc_ra: duong dan thu muc luu cac bieu do PNG.
    Tra ve:
        Danh sach duong dan den cac tep PNG da xuat.
    Ngoai le:
        ProjectError: khi du lieu khong hop le hoac khong ghi duoc tep.
    """
    return ChartRenderer.from_config_path().render_all(df, thu_muc_ra)
