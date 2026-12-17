"""Two-level range analysis, sensitivity, quarterly, and LOO checks."""
import pandas as pd

from .cau_hinh import load_config
from .doi_chieu import ReportChecks as ReportChecks
from .phan_tich_hoc_may import ExplanatoryModeler as ExplanatoryModeler
from .thong_ke import FINANCE_GROUPS as FINANCE_GROUPS
from .thong_ke import MARKET_GROUP as MARKET_GROUP
from .thong_ke import RangeAnalyzer as RangeAnalyzer


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tong hop so lieu theo cac cot duoc chi dinh.

    Tham so:
        df: bang du lieu da lam sach.
        theo: danh sach ten cot dung de nhom.
    Tra ve:
        Bang moi, moi dong la mot nhom, kem cac cot thong ke mo ta.
    Ngoai le:
        ProjectError: khi thieu cot trong `theo` hoac du lieu loi.
    """
    return RangeAnalyzer(load_config()).summarize(df, theo)


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tra loi cau hoi nghien cuu tu trung vi tinh qua hai cap.

    Tham so:
        df: bang du lieu da lam sach.
    Tra ve:
        Tu dien chi so tra loi cau hoi phan tich.
    Ngoai le:
        ProjectError: khi du lieu khong du de so sanh.
    """
    return ReportChecks(load_config()["doi_chieu"]).answer(df)
