"""Thong ke mo ta bien do gia."""

from pathlib import Path

import numpy as np
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import ProjectError, order_markets, validate_columns

from .do_nhay import FINANCE_GROUPS as FINANCE_GROUPS
from .do_nhay import MARKET_GROUP as MARKET_GROUP
from .do_nhay import RangeSensitivity

RESERVED_COLS = frozenset(
    {
        "ticker",
        "range_pct",
        "median_pct",
        "so_phien",
        "so_ma",
        "q1_pct",
        "q3_pct",
    }
)


class RangeAnalyzer:
    """Tinh trung vi hai cap va chenh lech giua cac nhom co phieu.

    Tham so:
        config: Quy tac phan tich, nhan san, nguong phien va seed.

    Tra ve:
        Doi tuong RangeAnalyzer.

    Ngoai le:
        ProjectError: Thieu tham so phan tich hoac seed sai kieu.
    """

    def __init__(
        self, config: dict, priority: list[str] | None = None, seed: int | None = None
    ) -> None:
        """Luu cau hinh phan tich da kiem tra va seed.

        Tham so:
            config: Phan phan_tich hoac cau hinh day du cua ma goi cu.
            priority: Nhan nganh can ra soat.
            seed: Hat giong tu YAML.

        Tra ve:
            None.

        Ngoai le:
            ProjectError: Cau hinh thieu quy tac hoac sai kieu.
        """
        if not isinstance(config, dict):
            raise ProjectError("RangeAnalyzer: invalid config")
        settings = config.get("phan_tich", config)
        if not isinstance(settings, dict) or "thi_truong" not in settings:
            raise ProjectError("RangeAnalyzer: missing analysis settings")
        if priority is None:
            priority = config.get("doi_chieu", {}).get("nhan_uu_tien", [])
        raw_seed = config.get("seed") if seed is None else seed
        if isinstance(raw_seed, bool) or not isinstance(raw_seed, int):
            raise ProjectError("RangeAnalyzer: invalid seed")
        self.settings = settings
        self.priority = tuple(priority)
        self.seed = raw_seed

    @classmethod
    def from_config(cls, config: dict) -> "RangeAnalyzer":
        """Chi chuyen cac tham so tinh toan tu cau hinh da kiem tra.

        Tham so:
            config: Ket qua load_config().
        Tra ve:
            Bo tinh khong giu duong dan hay cau hinh nap tep.
        Ngoai le:
            ProjectError: Tham so phan tich khong hop le.
        """
        return cls(config["phan_tich"], config["doi_chieu"]["nhan_uu_tien"], config["seed"])

    @classmethod
    def from_config_path(
        cls, config_path: str | Path = "cau_hinh.yaml"
    ) -> "RangeAnalyzer":
        """Tao RangeAnalyzer tu tep YAML da kiem tra.

        Tham so:
            config_path: Duong dan tep YAML.

        Tra ve:
            'RangeAnalyzer'.

        Ngoai le:
            ProjectError: Khong doc duoc cau hinh YAML.
        """
        return cls.from_config(load_config(config_path))

    @property
    def markets(self) -> list[str]:
        """Tra ve ban sao danh sach ma san theo cau hinh.

        Tham so:
            Khong co.

        Tra ve:
            list[str].

        Ngoai le:
            Khong co ngoai le rieng.
        """
        return list(self.settings["thi_truong"])

    @property
    def thresholds(self) -> list[int]:
        """Tra ve ban sao danh sach nguong so phien.

        Tham so:
            Khong co.

        Tra ve:
            list[int].

        Ngoai le:
            Khong co ngoai le rieng.
        """
        return list(self.settings["nguong_phien"])

    @property
    def market_labels(self) -> dict[str, str]:
        """Tra ve ban sao anh xa nhan hien thi san.

        Tham so:
            Khong co.

        Tra ve:
            dict[str, str].

        Ngoai le:
            Khong co ngoai le rieng.
        """
        return dict(self.settings["nhan_thi_truong"])

    def __repr__(self) -> str:
        """Tra ve chuoi bieu dien doi tuong phuc vu debug.

        Tham so:
            Khong co.

        Tra ve:
            Chuoi.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        return (
            f"{type(self).__name__}(markets={self.markets!r}, "
            f"thresholds={self.thresholds!r})"
        )

    def __eq__(self, other: object) -> bool:
        """So sanh hai analyzer theo cau hinh va seed.

        Tham so:
            other: Doi tuong can so sanh.

        Tra ve:
            Boolean.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        if not isinstance(other, RangeAnalyzer):
            return NotImplemented
        return (
            self.settings == other.settings
            and self.seed == other.seed
            and self.priority == other.priority
        )

    @staticmethod
    def validate_ranges(df: pd.DataFrame, grouping: list[str]) -> None:
        """Kiem tra cot phan nhom, ma va range_pct huu han, khong am.

        Tham so:
            df: DataFrame dau vao.
            grouping: Cac cot phan nhom.

        Tra ve:
            None.

        Ngoai le:
            ProjectError: Thieu khoa nhom, bien do am hoac khong huu han.
        """
        required = [*grouping, "range_pct"]
        validate_columns(df, required, "Analysis input")
        missing = df[required].isna().any()
        if missing.any():
            cols = missing.index[missing].tolist()
            raise ProjectError(f"Analysis input: missing values in {cols}")
        blank_cols = [
            col
            for col in grouping
            if (
                pd.api.types.is_string_dtype(df[col])
                or df[col].dtype == object
            )
            and bool(df[col].astype(str).str.strip().eq("").any())
        ]
        if blank_cols:
            raise ProjectError(
                f"Analysis input: missing values in {blank_cols}"
            )
        ranges = df["range_pct"]
        if (
            not pd.api.types.is_numeric_dtype(ranges)
            or pd.api.types.is_bool_dtype(ranges)
            or pd.api.types.is_complex_dtype(ranges)
            or not (np.isfinite(ranges) & ranges.ge(0)).all()
        ):
            raise ProjectError("Analysis input: invalid range_pct")

    def per_ticker(self, df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        """Tinh trung vi phien va so phien cua tung ma (cap 1).

        Tham so:
            df: DataFrame dau vao.
            by: Cac cot tong hop.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Khoa nhom trung, bi cam hoac bien do sai.
        """
        if (
            not isinstance(by, list)
            or not by
            or any(not isinstance(col, str) or not col.strip() for col in by)
            or len(set(by)) != len(by)
            or RESERVED_COLS.intersection(by)
        ):
            raise ProjectError("Analysis input: invalid grouping columns")
        keys = [*by, "ticker"]
        # Khong sao chep metadata df.attrs khi tong hop groupby.
        sessions = pd.DataFrame(df, copy=False)
        self.validate_ranges(sessions, keys)
        return sessions.groupby(keys, as_index=False, observed=True).agg(
            median_pct=("range_pct", "median"),
            so_phien=("range_pct", "size"),
        )

    @staticmethod
    def summarize_tickers(
        tickers: pd.DataFrame, by: list[str]
    ) -> pd.DataFrame:
        """Tinh trung vi va hai tu phan vi tren cac trung vi theo ma (cap 2).

        Tham so:
            tickers: Bang trung vi va so phien theo ma.
            by: Cac cot tong hop.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            Khong co ngoai le rieng.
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
        """Tong hop thong ke hai cap theo cac cot phan nhom.

        Tham so:
            df: DataFrame dau vao.
            by: Cac cot tong hop.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Cot nhom hay range_pct khong hop le.
        """
        return self.summarize_tickers(self.per_ticker(df, by), by)

    def group_levels(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tong hop nhom Ca hai va Chi mot tren tung san.

        Tham so:
            df: DataFrame dau vao.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Nhan san, nhom hoac bien do khong nhat quan.
        """
        self.validate_classification(df)
        levels = self.summarize(df, MARKET_GROUP)
        if not levels["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("Analysis input: invalid group label")
        return levels

    @staticmethod
    def validate_classification(df: pd.DataFrame) -> None:
        """Kiem tra moi ma chi thuoc mot san va mot nhom phan nganh.

        Tham so:
            df: DataFrame phien giao dich sau lam sach.

        Tra ve:
            None.

        Ngoai le:
            ProjectError: Nhan nhom, san hoac nhom con mau thuan.
        """
        keys = ["ticker", "market", "group"]
        if "subgroup" in df:
            keys.append("subgroup")
        RangeAnalyzer.validate_ranges(df, keys)
        labels = df[keys].drop_duplicates()
        if labels["ticker"].duplicated().any():
            raise ProjectError("Analysis input: conflicting classifications for a ticker")
        if not labels["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("Analysis input: invalid group label")
        if "subgroup" in labels:
            expected = labels["subgroup"].map({"ca_hai": "ca_hai", "chi_mendeley": "chi_mot",
                                                "chi_hugging_face": "chi_mot"})
            if not expected.eq(labels["group"]).all():
                raise ProjectError("Analysis input: inconsistent group and subgroup")

    @staticmethod
    def differences(levels: pd.DataFrame) -> pd.DataFrame:
        """Tinh hieu co dau Ca hai tru Chi mot tren tung san.

        Tham so:
            levels: Bang trung vi theo san va nhom.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        wide = levels.pivot(
            index="market", columns="group", values="median_pct"
        ).reindex(columns=FINANCE_GROUPS)
        wide.columns.name = None
        wide["chenh_dpt"] = wide["ca_hai"] - wide["chi_mot"]
        return wide.reset_index()

    def answer(self, df: pd.DataFrame) -> dict[str, object]:
        """Tinh hieu nhom theo san va tim hieu tuyet doi lon nhat.

        Tham so:
            df: DataFrame dau vao.

        Tra ve:
            dict[str, object].

        Ngoai le:
            ProjectError: Thieu cot hoac khong the doi chieu nhom va san.
        """
        gaps = self.differences(self.group_levels(df))
        valid = gaps.dropna(subset=["chenh_dpt"])
        if valid.empty:
            raise ProjectError("Analysis input: no market has both groups")
        gaps_by_market = valid.set_index("market")["chenh_dpt"]
        largest = gaps_by_market.abs().max()
        tied = np.isclose(gaps_by_market.abs(), largest, rtol=0, atol=1e-12)
        labels = self.market_labels
        answers: dict[str, object] = {
            f"chenh_dpt_{market.lower()}": float(gap)
            for market, gap in gaps_by_market.items()
        }
        answers["san_chenh_lon_nhat"] = ", ".join(
            labels.get(market, market)
            for market in gaps_by_market[tied].index
        )
        answers["do_lon_chenh_dpt"] = float(largest)
        return answers

    def largest_gap_market(self, df: pd.DataFrame) -> str:
        """Tim san co tri tuyet doi chenh lech nhom lon nhat.

        Tham so:
            df: DataFrame dau vao.

        Tra ve:
            Chuoi.

        Ngoai le:
            ProjectError: Khong co san du hai nhom de so sanh.
        """
        gaps = self.differences(self.group_levels(df))
        valid = gaps.dropna(subset=["chenh_dpt"])
        if valid.empty:
            raise ProjectError("Analysis input: no market has both groups")
        ordered = order_markets(valid["market"], self.markets)
        valid_idx = valid.set_index("market").loc[ordered]
        return str(valid_idx["chenh_dpt"].abs().idxmax())

    def sensitivity(self, df: pd.DataFrame) -> pd.DataFrame:
        """So sanh hieu nhom theo trung vi hai cap, gop phien va nguong so phien.

        Tham so:
            df: DataFrame dau vao.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Thieu nhom, sai nhan hoac bien do khong huu han.
        """
        return RangeSensitivity(self).sensitivity(df)

    def quarterly_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tinh trung vi hai cap va chenh lech co dau theo tung quy.

        Tham so:
            df: DataFrame phien giao dich da lam sach co cot `date`.

        Tra ve:
            DataFrame gom trung vi hai nhom va chenh lech co dau theo quy.

        Ngoai le:
            ProjectError: Khi cot `date` hoac cac cot bat buoc khong hop le.
        """
        return RangeSensitivity(self).quarterly_summary(df)

    def leave_one_out(self, df: pd.DataFrame, market: str | None = None) -> pd.DataFrame:
        """Danh gia do on dinh cua chenh lech khi bo lan luot tung ma co phieu.

        Tham so:
            df: DataFrame phien giao dich da lam sach.
            market: Ma san muc tieu tuy chon; mac dinh lay san chenh lech lon nhat.

        Tra ve:
            DataFrame the hien chenh lech moi va muc thay doi khi bo tung ma.

        Ngoai le:
            ProjectError: Khi san muc tieu thieu mot trong hai nhom so sanh.
        """
        return RangeSensitivity(self).leave_one_out(df, market)
