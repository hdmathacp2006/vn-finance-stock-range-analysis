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
        missing = df[required].isna().any()
        if missing.any():
            cols = missing.index[missing].tolist()
            raise ProjectError(f"Analysis input: missing values in {cols}")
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
        # Bo qua nhat ky trong df.attrs de tranh sao chep du lieu lon khi gom nhom.
        sessions = pd.DataFrame(df, copy=False)
        self.validate_ranges(sessions, keys)
        return sessions.groupby(keys, as_index=False, observed=True).agg(
            median_pct=("range_pct", "median"),
            so_phien=("range_pct", "size"),
        )

    @staticmethod
    def summarize_tickers(
        tickers: pd.DataFrame, by: list[str],
    ) -> pd.DataFrame:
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

    def answer(self, df: pd.DataFrame) -> dict[str, object]:
        """Tinh chenh lech co dau va tim cac san co do lech tuyet doi lon nhat.

        Tham so:
            df: bang phien da lam sach, co nhan san va nhom tai chinh hop le.
        Tra ve:
            Tu dien co the ghi ra JSON, gom ca cac san dong hang.
        Ngoai le:
            ProjectError: khi khong san nao du hai nhom hoac du lieu khong hop le.
        """
        gaps = self.differences(self.group_levels(df))
        valid = gaps.dropna(subset=["chenh_dpt"])
        if valid.empty:
            raise ProjectError("Analysis input: no market has both groups")
        gaps_by_market = valid.set_index("market")["chenh_dpt"]
        largest = gaps_by_market.abs().max()
        tied = np.isclose(gaps_by_market.abs(), largest, rtol=0, atol=1e-12)
        labels = self.settings["nhan_thi_truong"]
        answers = {
            f"chenh_dpt_{market.lower()}": float(gap)
            for market, gap in gaps_by_market.items()
        }
        answers["san_chenh_lon_nhat"] = ", ".join(
            labels.get(market, market) for market in gaps_by_market[tied].index
        )
        answers["do_lon_chenh_dpt"] = float(largest)
        return answers

    def sensitivity(self, df: pd.DataFrame) -> pd.DataFrame:
        """So sanh ket qua khi tinh theo ma, gop phien va doi nguong so phien.

        Tham so:
            df: bang phien giao dich da lam sach.
        Tra ve:
            Chenh lech tung san khi tinh theo ma, gop phien va ap tung nguong.
        Ngoai le:
            ProjectError: khi bien do phien hoac nhan phan loai khong hop le.
        """
        sessions = pd.DataFrame(df, copy=False)
        tickers = self.per_ticker(sessions, MARKET_GROUP)
        if not tickers["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("Analysis input: invalid group label")
        base = self.differences(self.summarize_tickers(tickers, MARKET_GROUP))
        groups = sessions.groupby(MARKET_GROUP, observed=True, as_index=False)
        pooled = groups.agg(
            median_pct=("range_pct", "median"),
        )
        scenarios = [
            base.assign(kich_ban="theo_ma", nguong_phien=0),
            self.differences(pooled).assign(
                kich_ban="gop_phien", nguong_phien=0,
            ),
        ]
        for cutoff in self.settings["nguong_phien"]:
            eligible = tickers.loc[tickers["so_phien"].ge(cutoff)]
            levels = self.summarize_tickers(eligible, MARKET_GROUP)
            gaps = self.differences(levels).set_index("market")
            gaps = gaps.reindex(base["market"]).reset_index()
            scenarios.append(
                gaps.assign(kich_ban="nguong_phien", nguong_phien=cutoff)
            )
        return pd.concat(scenarios, ignore_index=True)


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


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tra loi cau hoi nghien cuu tu trung vi tinh qua hai cap.

    Tham so:
        df: bang phien giao dich da lam sach.
    Tra ve:
        Chenh lech tung san, gia tri tuyet doi lon nhat va cac san tuong ung.
    Ngoai le:
        ProjectError: khi du lieu khong du de so sanh.
    """
    return RangeAnalyzer(load_config()).answer(df)
