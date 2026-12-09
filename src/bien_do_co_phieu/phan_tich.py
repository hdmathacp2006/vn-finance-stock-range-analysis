"""Facade module coordinating descriptive, statistical, ML, and SQL."""
import pandas as pd

from .phan_tich_hoc_may import ExplanatoryModeler, run_supervised_ml
from .phan_tich_khong_giam_sat import (
    UnsupervisedRangeAnalyzer,
    run_unsupervised_analysis,
)
from .phan_tich_mo_ta import DescriptiveRangeAnalyzer
from .phan_tich_sql import SqlRangeAnalyzer, run_sql_analysis
from .phan_tich_thong_ke import (
    StatisticalInferenceAnalyzer,
    run_statistical_inference,
)
from .phan_tich_tong_ket import (
    classification_metrics,
    descriptive_metrics,
    inference_metrics,
    regression_metrics,
    sql_metrics,
    unsupervised_metrics,
)

MARKET_GROUP = ["market", "group"]
FINANCE_GROUPS = ["ca_hai", "chi_mot"]

__all__ = [
    "DescriptiveRangeAnalyzer",
    "ExplanatoryModeler",
    "FINANCE_GROUPS",
    "MARKET_GROUP",
    "RangeAnalyzer",
    "SqlRangeAnalyzer",
    "StatisticalInferenceAnalyzer",
    "UnsupervisedRangeAnalyzer",
    "run_sql_analysis",
    "run_statistical_inference",
    "run_supervised_ml",
    "run_unsupervised_analysis",
    "tong_hop",
    "tra_loi_cau_hoi",
]


class RangeAnalyzer(DescriptiveRangeAnalyzer):
    """Facade for descriptive, inference, ML, PCA/cluster, and SQL."""

    def answer_question(self, df: pd.DataFrame) -> dict[str, object]:
        """Build JSON-ready summary metrics answering the question.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Flat dictionary of headline metrics and per-market gaps.
        Ngoai le:
            ProjectError: If required groups or markets are missing.
        """
        valid = self.validate_frame(
            df, self.REQUIRED_CLEAN_COLS, "tra_loi_cau_hoi"
        )
        result, top = descriptive_metrics(self, valid)
        top_market = str(top["market"])
        modeler = ExplanatoryModeler(self)
        result.update(inference_metrics(self, valid, top_market))
        result.update(regression_metrics(modeler, valid, top_market))
        result.update(classification_metrics(modeler, valid))
        result.update(unsupervised_metrics(self, valid))
        result.update(sql_metrics(self, valid, top_market))
        return result


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tong hop so lieu theo cac cot duoc chi dinh.

    Tham so:
        df: bang du lieu da lam sach.
        theo: danh sach ten cot dung de nhom.
    Tra ve:
        Bang moi, moi dong la mot nhom, kem cac cot thong ke mo ta.
    Ngoai le:
        ProjectError: khi thieu cot hoac du lieu khong hop le.
    """
    return RangeAnalyzer.from_config_path().summarize(df, theo)


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tra loi cau hoi phan tich bang cac chi so mo ta tong hop.

    Tham so:
        df: bang du lieu da lam sach.
    Tra ve:
        Tu dien chi so tra loi cau hoi phan tich.
    Ngoai le:
        ProjectError: khi thieu cot, rong hoac thieu nhom so sanh.
    """
    return RangeAnalyzer.from_config_path().answer_question(df)
