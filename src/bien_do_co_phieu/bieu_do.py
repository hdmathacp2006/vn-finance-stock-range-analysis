"""Render descriptive, inference, unsupervised, and DS100 charts."""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from .bieu_do_co_ban import plot_market_levels, plot_sensitivity
from .bieu_do_phan_bo import plot_quarterly_gaps, plot_ticker_distribution
from .bieu_do_khong_giam_sat import plot_pca_and_clusters
from .bieu_do_nang_cao import (
    plot_inference_and_adjusted_gaps,
    plot_log_price_transformation,
)
from .bieu_do_phong_cach import format_gap_label as format_signed_gap
from .cau_hinh import load_config
from .lop_co_so import ProjectError
from .phan_tich import (
    DescriptiveRangeAnalyzer,
    ExplanatoryModeler,
    RangeAnalyzer,
    StatisticalInferenceAnalyzer,
    UnsupervisedRangeAnalyzer,
)


class ChartRenderer:
    """Create publication-ready PNG figures from analyzer outputs."""

    CHART_FILES = (
        "h1_muc_bien_do_theo_san.png",
        "h2_do_nhay_trong_so_nguong.png",
        "h3_phan_bo_theo_ma.png",
        "h4_chenh_lech_theo_quy.png",
        "h5_kiem_dinh_va_kiem_soat.png",
        "h6_pca_va_phan_cum.png",
        "h7_bien_doi_log_gia_bien_do.png",
    )

    def __init__(
        self,
        analyzer: DescriptiveRangeAnalyzer,
        config: dict | None = None,
        dpi: int = 150,
    ) -> None:
        """Initialize the renderer via composition with analyzer.

        Tham so:
            analyzer: DescriptiveRangeAnalyzer providing summary tables.
            config: Optional config dict; defaults to `analyzer.config`.
            dpi: Output PNG resolution, must be at least 150.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If analyzer type or dpi value is invalid.
        """
        if not isinstance(analyzer, DescriptiveRangeAnalyzer):
            raise ProjectError(
                "ChartRenderer: analyzer must be a DescriptiveRangeAnalyzer"
            )
        if isinstance(dpi, bool) or not isinstance(dpi, int) or dpi < 150:
            raise ProjectError("ChartRenderer: dpi must be an int >= 150")
        self.analyzer = analyzer
        self.inference = StatisticalInferenceAnalyzer(analyzer)
        self.modeler = ExplanatoryModeler(analyzer)
        self.unsupervised = UnsupervisedRangeAnalyzer(analyzer)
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
            Tuple of seven chart filenames.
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
        """Format a signed percentage-point gap for annotations.

        Tham so:
            value: Signed gap in percentage points.
        Tra ve:
            Formatted label string, or 'N/A' when value is NaN.
        Ngoai le:
            None.
        """
        return format_signed_gap(value)

    def __repr__(self) -> str:
        """Return an unambiguous string representation."""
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
            if fig.get_layout_engine() is None:
                has_suptitle = any(
                    t.get_position()[1] > 0.90 for t in fig.texts
                )
                top_rect = 0.92 if has_suptitle else 0.99
                fig.tight_layout(rect=(0.0, 0.04, 1.0, top_rect))
            fig.savefig(out_path, dpi=self.dpi)
        except OSError as exc:
            raise ProjectError(
                f"{out_path}: failed to save chart ({exc})"
            ) from exc
        finally:
            plt.close(fig)
        return out_path

    @staticmethod
    def prepare_output_dir(thu_muc_ra: str | Path) -> Path:
        """Create the chart output directory.

        Tham so:
            thu_muc_ra: Directory path where PNG charts are written.
        Tra ve:
            The directory as a `Path`.
        Ngoai le:
            ProjectError: If the directory cannot be created.
        """
        out_dir = Path(thu_muc_ra)
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ProjectError(
                f"{out_dir}: cannot create output directory ({exc})"
            ) from exc
        return out_dir

    def render_descriptive(
        self, valid: pd.DataFrame, out_dir: Path
    ) -> list[Path]:
        """Export the four descriptive charts h1-h4.

        Tham so:
            valid: Validated cleaned session-level DataFrame.
            out_dir: Directory where PNG charts are written.
        Tra ve:
            List of Paths to the generated PNG files.
        Ngoai le:
            ProjectError: If a figure cannot be built or saved.
        """
        files, save = self.CHART_FILES, self.save_figure
        seed = int(self.config["seed"])
        return [
            plot_market_levels(
                self.analyzer, valid, out_dir / files[0], save
            ),
            plot_sensitivity(self.analyzer, valid, out_dir / files[1], save),
            plot_ticker_distribution(
                self.analyzer, valid, out_dir / files[2], save, seed
            ),
            plot_quarterly_gaps(
                self.analyzer, valid, out_dir / files[3], save
            ),
        ]

    def render_models(self, valid: pd.DataFrame, out_dir: Path) -> list[Path]:
        """Export the three model-based charts h5-h7.

        Tham so:
            valid: Validated cleaned session-level DataFrame.
            out_dir: Directory where PNG charts are written.
        Tra ve:
            List of Paths to the generated PNG files.
        Ngoai le:
            ProjectError: If a figure cannot be built or saved.
        """
        files, save = self.CHART_FILES, self.save_figure
        return [
            plot_inference_and_adjusted_gaps(
                self.analyzer, self.inference, self.modeler, valid,
                out_dir / files[4], save,
            ),
            plot_pca_and_clusters(
                self.analyzer, self.unsupervised, valid,
                out_dir / files[5], save,
            ),
            plot_log_price_transformation(
                self.analyzer, self.modeler, valid, out_dir / files[6], save
            ),
        ]

    def render_all(
        self, df: pd.DataFrame, thu_muc_ra: str | Path
    ) -> list[Path]:
        """Validate data and export seven PNG charts into `thu_muc_ra`.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            thu_muc_ra: Directory path where PNG charts are written.
        Tra ve:
            List of Paths to the seven generated PNG files.
        Ngoai le:
            ProjectError: If input data is invalid or output fails.
        """
        plt.switch_backend("Agg")
        valid = self.analyzer.validate_frame(
            df, self.analyzer.REQUIRED_CLEAN_COLS, "ve_bieu_do"
        )
        out_dir = self.prepare_output_dir(thu_muc_ra)
        return self.render_descriptive(valid, out_dir) + self.render_models(
            valid, out_dir
        )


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
