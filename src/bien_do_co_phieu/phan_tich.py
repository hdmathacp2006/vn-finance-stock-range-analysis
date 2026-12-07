"""Tong hop bien do trong ngay va so sanh hai nhom co phieu tai chinh."""
import numpy as np
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import ProjectError, validate_columns

MARKET_GROUP = ["market", "group"]
FINANCE_GROUPS = ["ca_hai", "chi_mot"]


class RangeAnalyzer:
    """Tinh thong ke mo ta tu du lieu giao dich da lam sach."""

    def __init__(self, config: dict) -> None:
        """Luu cau hinh ten san va nguong so phien.

        Tham so:
            config: cau hinh du an da kiem tra.
        Tra ve:
            Khong co.
        Ngoai le:
            Khong co.
        """
        self.settings = config["phan_tich"]

    @staticmethod
    def validate_ranges(df: pd.DataFrame, grouping: list[str]) -> None:
        """Kiem tra cot phan nhom va bien do cua tung phien.

        Tham so:
            df: bang phien giao dich da lam sach.
            grouping: cac cot xac dinh nhom.
        Tra ve:
            Khong co.
        Ngoai le:
            ProjectError: khi cot hoac gia tri khong hop le.
        """
        required = [*grouping, "range_pct"]
        validate_columns(df, required, "Analysis input")
        if df[required].isna().any().any():
            cols = df[required].columns[df[required].isna().any()]
            raise ProjectError(f"Analysis input: missing values in {list(cols)}")
        ranges = df["range_pct"]
        if (
            not pd.api.types.is_numeric_dtype(ranges)
            or pd.api.types.is_bool_dtype(ranges)
            or pd.api.types.is_complex_dtype(ranges)
            or not (np.isfinite(ranges) & ranges.ge(0)).all()
        ):
            raise ProjectError("Analysis input: invalid range_pct")

    def per_ticker(self, df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        """Tinh trung vi cac phien cua tung ma trong moi nhom.

        Tham so:
            df: bang phien giao dich da lam sach.
            by: cac cot phan nhom khong trung, tru ticker va range_pct.
        Tra ve:
            Moi dong ung voi mot ma trong mot nhom, gom trung vi va so phien.
        Ngoai le:
            ProjectError: khi cot, khoa nhom hoac bien do khong hop le.
        """
        reserved = {"ticker", "range_pct", "median_pct", "so_phien",
                    "so_ma", "q1_pct", "q3_pct"}
        if not by or len(set(by)) != len(by) or reserved.intersection(by):
            raise ProjectError("Analysis input: invalid grouping columns")
        keys = [*by, "ticker"]
        self.validate_ranges(df, keys)
        return df.groupby(keys, as_index=False, observed=True).agg(
            median_pct=("range_pct", "median"),
            so_phien=("range_pct", "size"),
        )
