"""Ve bien do theo san va ket qua phan tich do nhay ra anh PNG."""
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from .cau_hinh import load_config
from .lop_co_so import ProjectError
from .phan_tich import FINANCE_GROUPS, RangeAnalyzer

GROUP_LABELS = ["Cả hai nguồn", "Chỉ một nguồn"]
COLORS = ["#007A78", "#B35A24"]


class ChartRenderer:
    """Ve bieu do tu cac bang thong ke cua RangeAnalyzer."""

    def __init__(self, analyzer: RangeAnalyzer) -> None:
        """Dung cung doi tuong phan tich va cau hinh voi phan lap bang.

        Tham so:
            analyzer: doi tuong cung cap so lieu thong ke va cau hinh.
        Tra ve:
            Khong co.
        Ngoai le:
            Khong co.
        """
        self.analyzer = analyzer

    def market_labels(self, markets: pd.Index) -> list[str]:
        """Doi ma san noi bo thanh ten hien thi.

        Tham so:
            markets: chi muc cac san theo thu tu hien thi.
        Tra ve:
            Nhan hien thi theo dung thu tu dau vao.
        Ngoai le:
            Khong co.
        """
        labels = self.analyzer.settings["nhan_thi_truong"]
        return [labels.get(code, code) for code in markets]

    def range_figure(self, levels: pd.DataFrame) -> Figure:
        """Ve trung vi cua tung nhom theo san voi truc tung bat dau tu 0.

        Tham so:
            levels: bang do RangeAnalyzer.group_levels tra ve.
        Tra ve:
            Hinh Matplotlib so sanh hai nhom theo san.
        Ngoai le:
            Khong co neu bang thong ke nhom hop le.
        """
        medians = levels.pivot(
            index="market", columns="group", values="median_pct",
        )
        fig = Figure(figsize=(8, 4.6), layout="constrained")
        ax = fig.subplots()
        positions = np.arange(len(medians))
        for index, group in enumerate(FINANCE_GROUPS):
            values = medians.reindex(columns=FINANCE_GROUPS)[group]
            bars = ax.bar(
                positions + (index - 0.5) * 0.36, values, width=0.36,
                color=COLORS[index], label=GROUP_LABELS[index],
            )
            ax.bar_label(bars, fmt="%.3f", padding=3, fontsize=8)
        ax.set_xticks(positions, self.market_labels(medians.index))
        ax.set(
            xlabel="Thị trường", ylabel="Biên độ điển hình (%)",
            title="Biên độ trong phiên theo thị trường và nhóm phân ngành",
        )
        ax.set_ylim(bottom=0)
        ax.margins(y=0.24)
        ax.legend(loc="upper left")
        return fig


    def sensitivity_figure(self, gaps: pd.DataFrame) -> Figure:
        """Ve chenh lech co dau theo cach tinh va nguong so phien.

        Tham so:
            gaps: bang do RangeAnalyzer.sensitivity tra ve.
        Tra ve:
            Hinh Matplotlib the hien do nhay cua chenh lech.
        Ngoai le:
            Khong co neu bang do nhay hop le.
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
            title="Độ nhạy theo cách tổng hợp và số phiên tối thiểu",
        )
        ax.margins(y=0.2)
        ax.legend()
        return fig

    def save(self, fig: Figure, output: Path, filename: str) -> Path:
        """Luu mot hinh vao thu muc dich.

        Tham so:
            fig: hinh can luu.
            output: thu muc dich.
            filename: ten tep PNG.
        Tra ve:
            Duong dan den anh da luu.
        Ngoai le:
            ProjectError: khi khong tao duoc thu muc hoac khong ghi duoc anh.
        """
        path = output / filename
        try:
            output.mkdir(parents=True, exist_ok=True)
            if path.is_symlink():
                raise ProjectError(f"{path}: image path is a symbolic link")
            fig.savefig(path, dpi=180)
        except OSError as exc:
            raise ProjectError(f"{path}: cannot save chart ({exc})") from exc
        return path

    def render(self, df: pd.DataFrame, output: Path) -> list[Path]:
        """Kiem tra du lieu va luu hai bieu do so sanh.

        Tham so:
            df: bang phien giao dich da lam sach.
            output: thu muc luu cac anh PNG.
        Tra ve:
            Danh sach duong dan den cac anh PNG da ve.
        Ngoai le:
            ProjectError: khi du lieu khong hop le hoac khong luu duoc hinh.
        """
        levels = self.analyzer.group_levels(df)
        gaps = self.analyzer.sensitivity(df)
        return [
            self.save(self.range_figure(levels), output, "h1_muc.png"),
            self.save(
                self.sensitivity_figure(gaps), output, "h2_do_nhay.png",
            ),
        ]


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
