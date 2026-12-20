"""Ve va xuat cac bieu do mo ta so sanh danh muc ra dinh dang PNG."""
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from .cau_hinh import DEFAULT_CHART_DPI, MIN_CHART_DPI, load_config
from .do_nhay import FINANCE_GROUPS
from .doi_chieu import ReportChecks
from .du_lieu_ve import ChartData, prepare_chart_data
from .lop_co_so import ProjectError, order_markets
from .phan_tich import AnalysisResult, RangeAnalyzer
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
    """Ve cac bieu do PNG tu cac bang da tinh, khong tinh lai so lieu.

    Tham so:
        market_labels: Anh xa ma san noi bo sang nhan hien thi.
        markets: Thu tu san tren truc hoanh.
        seed: Hat giong cho do lech ngau nhien cua cac diem tren hinh.
        dpi: Do phan giai anh PNG (toi thieu 150).

    Tra ve:
        Thuc the ChartRenderer da khoi tao.

    Ngoai le:
        ProjectError: Khi nhan san, thu tu san, seed hoac dpi khong hop le.
    """

    CHART_FILES = (
        "h1_so_sanh_danh_muc.png",
        "h2_giao_va_bat_dong.png",
        "h3_do_nhay_danh_muc.png",
        "h4_chenh_lech_theo_quy.png",
        "h5_phan_ra_nhom_con_hf.png",
    )

    def __init__(
        self,
        market_labels: Mapping[str, str],
        markets: Sequence[str],
        seed: int,
        dpi: int = DEFAULT_CHART_DPI,
    ) -> None:
        """Nhan nhan san, thu tu san, seed va DPI; khong giu bang du lieu.

        Tham so:
            market_labels: Anh xa ma san sang nhan hien thi.
            markets: Danh sach ma san theo thu tu ve.
            seed: Hat giong so nguyen (khong phai bool).
            dpi: Do phan giai xuat PNG theo don vi DPI (phai >= 150).

        Tra ve:
            Khong co (None).

        Ngoai le:
            ProjectError: Khi mot tham so khong hop le.
        """
        if not isinstance(market_labels, Mapping) or not all(
            isinstance(key, str) and isinstance(val, str)
            for key, val in market_labels.items()
        ):
            raise ProjectError("ChartRenderer: invalid market_labels")
        if isinstance(markets, str) or not markets or not all(
            isinstance(code, str) for code in markets
        ):
            raise ProjectError("ChartRenderer: invalid markets")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ProjectError("ChartRenderer: seed must be an int")
        if type(dpi) is not int or dpi < MIN_CHART_DPI:
            raise ProjectError(f"ChartRenderer: dpi must be an int >= {MIN_CHART_DPI}")
        self.labels = dict(market_labels)
        self.markets = list(markets)
        self.seed = seed
        self.dpi_value = dpi

    @classmethod
    def from_analyzer(
        cls, analyzer: RangeAnalyzer, dpi: int = DEFAULT_CHART_DPI
    ) -> "ChartRenderer":
        """Lay nhan san, thu tu san va seed tu RangeAnalyzer.

        Tham so:
            analyzer: RangeAnalyzer da kiem tra cau hinh.
            dpi: Do phan giai xuat PNG theo don vi DPI (phai >= 150).

        Tra ve:
            Thuc the ChartRenderer da khoi tao.

        Ngoai le:
            ProjectError: Khi `analyzer` hoac `dpi` khong hop le.
        """
        if not isinstance(analyzer, RangeAnalyzer):
            raise ProjectError("ChartRenderer: invalid RangeAnalyzer")
        return cls(analyzer.market_labels, analyzer.markets, analyzer.seed, dpi)

    @classmethod
    def from_config_path(
        cls, config_path: str | Path = "cau_hinh.yaml", dpi: int | None = None
    ) -> "ChartRenderer":
        """Tao ChartRenderer truc tiep tu tep cau hinh YAML.

        Tham so:
            config_path: Duong dan tuong doi den tep cau hinh YAML.
            dpi: Ghi de DPI trong cau hinh; None thi doc tu YAML.

        Tra ve:
            Thuc the ChartRenderer da khoi tao.

        Ngoai le:
            ProjectError: Khi cau hinh hoac `dpi` khong hop le.
        """
        config = load_config(config_path)
        analyzer = RangeAnalyzer.from_config(config)
        return cls.from_analyzer(analyzer, config["dpi_bieu_do"] if dpi is None else dpi)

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
        return self.dpi_value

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
        return [self.labels.get(str(code), str(code)) for code in markets]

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
        ordered = order_markets(raw_medians.index, self.markets)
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
            range_subtitle(medians, self.labels),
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
                gaps["market"].drop_duplicates(), self.markets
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
            fig.savefig(path, dpi=self.dpi_value)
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
            quarterly, self.labels, self.markets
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
            tickers, summary, self.labels,
            self.markets, self.seed,
        )

    def render(self, data: ChartData, output: Path) -> list[Path]:
        """Dung Figure tu cac bang da san sang va luu PNG vao `output`.

        Tham so:
            data: Cac bang da tinh tu `prepare_chart_data`.
            output: Path thu muc dich luu anh.

        Tra ve:
            Danh sach Path den cac tep PNG da tao.

        Ngoai le:
            ProjectError: Khi thieu bang can ve hoac ghi anh that bai.
        """
        if data.group_only:
            return [
                self.save(self.range_figure(data.levels), output, "h1_muc.png"),
                self.save(self.sensitivity_figure(data.gaps), output, "h2_do_nhay.png"),
            ]
        if data.baseline is None:
            raise ProjectError("ChartRenderer: missing baseline table")
        named_figures = catalog_figures(data.baseline, data.sensitivity, self.labels)
        if data.quarterly is not None and not data.quarterly.empty:
            named_figures.append(
                ("h4_chenh_lech_theo_quy.png", self.quarterly_catalog_figure(data.quarterly))
            )
        if data.hf_tickers is not None and data.subgroups is not None:
            named_figures.append(
                ("h5_phan_ra_nhom_con_hf.png",
                 self.hf_subgroup_figure(data.hf_tickers, data.subgroups))
            )
        return [self.save(fig, output, name) for name, fig in named_figures]

    def render_sessions(
        self,
        df: pd.DataFrame,
        output: Path,
        checks: ReportChecks,
        *,
        result: AnalysisResult | None = None,
        quarterly: pd.DataFrame | None = None,
        hf_subgroups: pd.DataFrame | None = None,
    ) -> list[Path]:
        """Chuyen tiep mong tu bang phien sang `prepare_chart_data` roi goi `render`.

        Tham so:
            df: DataFrame phien giao dich da lam sach.
            output: Path thu muc dich luu anh.
            checks: Bo doi chieu dung de tinh bang con thieu.
            result: Ket qua phan tich da co (tuy chon).
            quarterly: Bang theo quy tinh san (tuy chon).
            hf_subgroups: Bang phan ra nhom con HF tinh san (tuy chon).

        Tra ve:
            Danh sach Path den cac tep PNG da tao.

        Ngoai le:
            ProjectError: Khi kiem tra du lieu hoac ghi anh that bai.
        """
        data = prepare_chart_data(
            df, checks, result=result, quarterly=quarterly, hf_subgroups=hf_subgroups
        )
        return self.render(data, output)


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
    config = load_config()
    analyzer = RangeAnalyzer.from_config(config)
    return ChartRenderer.from_analyzer(analyzer, config["dpi_bieu_do"]).render_sessions(
        df, Path(thu_muc_ra), ReportChecks(analyzer)
    )
