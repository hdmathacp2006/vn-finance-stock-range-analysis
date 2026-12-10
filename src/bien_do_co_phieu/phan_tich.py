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

    @staticmethod
    def summarize_tickers(tickers: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        """Tinh thong ke theo nhom, moi ma co trong so nhu nhau.

        Tham so:
            tickers: bang thong ke tung ma do per_ticker tao ra.
            by: cac cot phan nhom can giu trong ket qua.
        Tra ve:
            Trung vi, Q1, Q3, so ma va so phien cua tung nhom.
        Ngoai le:
            Khong co neu bang dau vao do per_ticker tao ra.
        """
        groups = tickers.groupby(by, as_index=False, observed=True)
        return groups.agg(
            so_ma=("ticker", "size"),
            so_phien=("so_phien", "sum"),
            median_pct=("median_pct", "median"),
            q1_pct=("median_pct", lambda values: values.quantile(0.25)),
            q3_pct=("median_pct", lambda values: values.quantile(0.75)),
        )

    def summarize(self, df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        """Tong hop phien theo hai cap: tinh theo ma, sau do tinh theo nhom.

        Tham so:
            df: bang phien giao dich da lam sach.
            by: cac cot phan nhom co trong df, moi cot chi xuat hien mot lan.
        Tra ve:
            Trung vi, cac tu phan vi va co mau cua tung nhom.
        Ngoai le:
            ProjectError: khi cot, khoa nhom hoac bien do khong hop le.
        """
        return self.summarize_tickers(self.per_ticker(df, by), by)

    def group_levels(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tong hop hai nhom co phieu tren tung san.

        Tham so:
            df: bang phien da lam sach, co nhan san va nhom.
        Tra ve:
            Bang thong ke theo san va nhom tai chinh.
        Ngoai le:
            ProjectError: khi du lieu hoac nhan nhom khong hop le.
        """
        levels = self.summarize(df, MARKET_GROUP)
        if not levels["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("Analysis input: invalid group label")
        return levels

    @staticmethod
    def differences(levels: pd.DataFrame) -> pd.DataFrame:
        """Lay trung vi nhom ca hai danh muc tru trung vi nhom chi mot danh muc.

        Tham so:
            levels: bang chua cot san, nhom va median_pct.
        Tra ve:
            Trung vi cua hai nhom va hieu cua chung, tinh bang diem phan tram.
            Neu san thieu mot nhom, chenh lech cua san do khong xac dinh.
        Ngoai le:
            Khong co neu moi cap san va nhom chi co mot dong.
        """
        wide = levels.pivot(
            index="market", columns="group", values="median_pct",
        ).reindex(columns=FINANCE_GROUPS)
        wide.columns.name = None
        wide["chenh_dpt"] = wide["ca_hai"] - wide["chi_mot"]
        return wide.reset_index()


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tong hop bien do dien hinh, moi ma dong gop nhu nhau.

    Tham so:
        df: bang phien giao dich da lam sach.
        theo: cac cot dung de phan nhom ket qua.
    Tra ve:
        Moi dong la mot nhom, gom median_pct, q1_pct, q3_pct, so ma va so phien.
    Ngoai le:
        ProjectError: khi du lieu hoac cau hinh khong hop le.
    """
    return RangeAnalyzer(load_config()).summarize(df, theo)
