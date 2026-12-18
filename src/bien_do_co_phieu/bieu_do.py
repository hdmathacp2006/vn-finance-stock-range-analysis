"""Ve va xuat cac bieu do mo ta so sanh danh muc ra dinh dang PNG."""
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from .cau_hinh import load_config
from .lop_co_so import ProjectError, order_markets
from .phan_tich import (
    FINANCE_GROUPS,
    HfSubgroupAnalyzer,
    RangeAnalyzer,
    ReportChecks,
)
from .trinh_bay_bieu_do import (
    COLORS,
    annotate_range_gaps,
    catalog_figures,
    hf_subgroup_figure,
    quarterly_catalog_figure,
    range_subtitle,
    style_axes,
    style_legend,
)

GROUP_LABELS = ["Cả hai nguồn", "Chỉ một nguồn"]
SCENARIO_COLORS = ["#0F766E", "#D97706", "#2563EB", "#64748B", "#7C3AED"]


class ChartRenderer:
    """Tao cac bieu do PNG tu doi tuong RangeAnalyzer.

    Tham so:
        analyzer: Doi tuong RangeAnalyzer dung chung.
        dpi: Do phan giai anh PNG (toi thieu 150).

    Tra ve:
        Thuc the ChartRenderer da khoi tao.

    Ngoai le:
        ProjectError: Khi analyzer hoac gia tri dpi khong hop le.
    """

    CHART_FILES = (
        "h1_so_sanh_danh_muc.png",
        "h2_giao_va_bat_dong.png",
        "h3_do_nhay_danh_muc.png",
        "h4_chenh_lech_theo_quy.png",
        "h5_phan_ra_nhom_con_hf.png",
    )

    def __init__(self, analyzer: RangeAnalyzer, dpi: int = 180) -> None:
        """Khoi tao bo ve bieu do qua thanh phan (composition) voi RangeAnalyzer.

        Tham so:
            analyzer: RangeAnalyzer cung cap thong ke va cau hinh.
            dpi: Do phan giai xuat PNG theo don vi DPI (phai >= 150).

        Tra ve:
            Khong co (None).

        Ngoai le:
            ProjectError: Khi `analyzer` hoac `dpi` khong hop le.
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
        """Tao ChartRenderer truc tiep tu tep cau hinh YAML.

        Tham so:
            config_path: Duong dan tuong doi den tep cau hinh YAML.
            dpi: Do phan giai xuat PNG theo don vi DPI (phai >= 150).

        Tra ve:
            Thuc the ChartRenderer da khoi tao.

        Ngoai le:
            ProjectError: Khi cau hinh hoac `dpi` khong hop le.
        """
        return cls(RangeAnalyzer(load_config(config_path)), dpi=dpi)

    @property
    def dpi(self) -> int:
        """Tra ve do phan giai xuat PNG da cau hinh theo don vi DPI.

        Tham so:
            Khong co (None).

        Tra ve:
            So nguyen bieu thi do phan giai (dots per inch).

        Ngoai le:
            Khong co (None).
        """
        return self._dpi

    def __repr__(self) -> str:
        """Tra ve chuoi bieu dien ro rang cua doi tuong ChartRenderer.

        Tham so:
            Khong co.

        Tra ve:
            Chuoi mo ta DPI va so hinh.

        Ngoai le:
            Khong co.
        """
        return (
            f"{type(self).__name__}(dpi={self.dpi}, charts={len(self)})"
        )

    def __len__(self) -> int:
        """Tra ve so luong bieu do toi da duoc tao boi ham render.

        Tham so:
            Khong co.

        Tra ve:
            So tep PNG toi da.

        Ngoai le:
            Khong co.
        """
        return len(self.CHART_FILES)

    def market_labels(self, markets: pd.Index | list[str]) -> list[str]:
        """Anh xa ma san noi bo sang nhan hien thi tren bieu do.

        Tham so:
            markets: Day hoac Index chua cac ma san giao dich noi bo.

        Tra ve:
            Danh sach nhan hien thi theo dung thu tu cua `markets`.

        Ngoai le:
            Khong co (None).
        """
        labels = self.analyzer.market_labels
        return [labels.get(str(code), str(code)) for code in markets]

    style_axes = staticmethod(style_axes)
    style_legend = staticmethod(style_legend)
    annotate_range_gaps = staticmethod(annotate_range_gaps)

    def range_figure(self, levels: pd.DataFrame) -> Figure:
        """Ve trung vi cac nhom theo san voi truc tung bat dau tu 0.

        Tham so:
            levels: Bang tong hop tu `RangeAnalyzer.group_levels`.

        Tra ve:
            Matplotlib Figure so sanh hai nhom tren tung san giao dich.

        Ngoai le:
            Khong co (None).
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
            range_subtitle(medians, self.analyzer.market_labels),
            "Thị trường",
            "Biên độ điển hình (%)",
        )
        ax.margins(y=0.30)
        ax.set_ylim(bottom=0)
        self.style_legend(ax, loc="upper left")
        return fig

    def sensitivity_figure(self, gaps: pd.DataFrame) -> Figure:
        """Ve chenh lech co dau cua hai nhom qua cac kich ban trong so va nguong phien.

        Tham so:
            gaps: Bang do nhay tu `RangeAnalyzer.sensitivity`.

        Tra ve:
            Matplotlib Figure bieu dien do nhay qua tung kich ban.

        Ngoai le:
            Khong co (None).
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
            "Cả hai − Chỉ một (đpt): so sánh theo cách tổng hợp và ngưỡng số phiên",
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
        """Luu mot bieu do Matplotlib Figure thanh tep PNG trong thu muc `output`.

        Tham so:
            fig: Doi tuong Matplotlib Figure can luu.
            output: Path thu muc dich de luu anh.
            filename: Ten tep anh PNG dau ra.

        Tra ve:
            Path den tep PNG da ghi thanh cong.

        Ngoai le:
            ProjectError: Khi duong dan la symlink hoac khong the ghi tep.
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

    def quarterly_catalog_figure(self, quarterly: pd.DataFrame) -> Figure:
        """Ve bieu do dien bien chenh lech hai danh muc qua cac quy.

        Tham so:
            quarterly: Bang `b14_hai_danh_muc_theo_quy.csv` tu `ReportChecks`.

        Tra ve:
            Matplotlib Figure bieu do duong theo quy va san.

        Ngoai le:
            KeyError: Khi thieu cot bat buoc trong `quarterly`.
        """
        return quarterly_catalog_figure(
            quarterly, self.analyzer.market_labels, self.analyzer.markets
        )

    def hf_subgroup_figure(
        self, tickers: pd.DataFrame, summary: pd.DataFrame
    ) -> Figure:
        """Ve bieu do phan ra 3 nhom con trong danh muc Hugging Face.

        Tham so:
            tickers: Bang cap ma tu `HfSubgroupAnalyzer.ticker_subgroups`.
            summary: Bang tong hop tu `HfSubgroupAnalyzer.summarize_subgroups`.

        Tra ve:
            Matplotlib Figure gom cac panel theo san.

        Ngoai le:
            KeyError: Khi thieu cot bat buoc trong `tickers` hoac `summary`.
        """
        return hf_subgroup_figure(
            tickers, summary, self.analyzer.market_labels,
            self.analyzer.markets, self.analyzer.seed,
        )

    def render(
        self,
        df: pd.DataFrame,
        output: Path,
        quarterly: pd.DataFrame | None = None,
        hf_subgroups: pd.DataFrame | None = None,
    ) -> list[Path]:
        """Kiem tra du lieu va xuat toan bo bieu do PNG vao thu muc `output`.

        Tham so:
            df: DataFrame phien giao dich da lam sach.
            output: Path thu muc dich luu anh.
            quarterly: Bang theo quy tinh san de tranh tinh lai (tuy chon).
            hf_subgroups: Bang phan ra nhom con HF tinh san (tuy chon).

        Tra ve:
            Danh sach Path den cac tep PNG da tao.

        Ngoai le:
            ProjectError: Khi kiem tra du lieu hoac ghi anh that bai.
        """
        if "subgroup" not in df:
            levels = self.analyzer.group_levels(df)
            gaps = self.analyzer.sensitivity(df)
            return [
                self.save(self.range_figure(levels), output, "h1_muc.png"),
                self.save(
                    self.sensitivity_figure(gaps), output, "h2_do_nhay.png"
                ),
            ]
        doi_chieu = self.analyzer.config.get("doi_chieu")
        if not isinstance(doi_chieu, dict):
            raise ProjectError("ChartRenderer: missing 'doi_chieu' config")
        checks = ReportChecks(doi_chieu)
        has_labels = {"industry", "sector"}.issubset(df)
        if {"industry", "sector"}.intersection(df) and not has_labels:
            raise ProjectError("Can dong thoi hai cot industry va sector.")
        if has_labels:
            baseline, _, sensitivity = checks.tables(df)
        else:
            baseline = checks.compare_catalogs(df)
            sensitivity = None
        named_figures = catalog_figures(
            baseline, sensitivity, self.analyzer.market_labels
        )
        q_df = (
            quarterly if quarterly is not None
            else checks.quarterly_catalogs(df) if "date" in df else None
        )
        if q_df is not None and not q_df.empty:
            named_figures.append(
                ("h4_chenh_lech_theo_quy.png", self.quarterly_catalog_figure(q_df))
            )
        if has_labels and df["subgroup"].isin(["ca_hai", "chi_hugging_face"]).any():
            sub_analyzer = HfSubgroupAnalyzer(self.analyzer)
            tickers = sub_analyzer.ticker_subgroups(df)
            summary_tbl = (
                hf_subgroups if hf_subgroups is not None and not hf_subgroups.empty
                else sub_analyzer.summarize_subgroups(df, tickers=tickers)
            )
            named_figures.append(
                ("h5_phan_ra_nhom_con_hf.png", self.hf_subgroup_figure(tickers, summary_tbl))
            )
        return [
            self.save(fig, output, name)
            for name, fig in named_figures
        ]


def ve_bieu_do(
    df: pd.DataFrame,
    thu_muc_ra: str | Path,
    quarterly: pd.DataFrame | None = None,
    hf_subgroups: pd.DataFrame | None = None,
) -> list[Path]:
    """Luu cac bieu do phan tich vao thu_muc_ra.

    Tham so:
        df: bang phien giao dich da lam sach.
        thu_muc_ra: thu muc luu cac anh bieu do.
        quarterly: bang theo quy tinh san truyen vao neu co (tuy chon).
        hf_subgroups: bang phan ra nhom con HF tinh san (tuy chon).

    Tra ve:
        Danh sach duong dan den cac anh PNG.

    Ngoai le:
        ProjectError: khi du lieu hoac thu muc dich khong hop le.
    """
    return ChartRenderer(RangeAnalyzer(load_config())).render(
        df, Path(thu_muc_ra), quarterly=quarterly, hf_subgroups=hf_subgroups
    )
