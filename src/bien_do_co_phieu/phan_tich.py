"""Two-level Pandas and NumPy analysis for stock intraday ranges."""
from abc import ABC, abstractmethod
from typing import Any

import numpy as np
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import ProjectError

SUMMARY_COLS = ["trung_vi_pct", "q1_pct", "q3_pct", "so_ma", "so_phien"]


class AnalysisSpec:
    """Dac ta tham so cho mot luot tong hop du lieu."""

    def __init__(
        self, group_cols: list[str], min_sessions: int = 1
    ) -> None:
        if not group_cols or not isinstance(group_cols, list):
            raise ProjectError("Danh sach cot phan nhom khong duoc rong.")
        if int(min_sessions) < 1:
            raise ProjectError("Nguong so phien phai lon hon hoac bang 1.")
        self.group_cols = tuple(str(c) for c in group_cols)
        self.min_sessions = int(min_sessions)

    def __repr__(self) -> str:
        cls = type(self).__name__
        return (
            f"{cls}(group_cols={list(self.group_cols)!r}, "
            f"min_sessions={self.min_sessions!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, AnalysisSpec):
            return NotImplemented
        return (
            self.group_cols == other.group_cols
            and self.min_sessions == other.min_sessions
        )

    def __hash__(self) -> int:
        return hash((self.group_cols, self.min_sessions))


class RangeMetric(ABC):
    """Lop co so truu tuong cho chien luoc thong ke bien do gia."""

    @property
    @abstractmethod
    def metric_name(self) -> str:
        """Ten dinh danh cua phuong phap thong ke."""

    @abstractmethod
    def summarize_series(
        self, values: np.ndarray
    ) -> tuple[float, float, float]:
        """Tinh (moc_duoi, gia_tri_dien_hinh, moc_tren) tu mang NumPy."""

    def extract_valid(self, values: np.ndarray) -> np.ndarray:
        """Loc mang NumPy giu lai cac gia tri huu han."""
        arr = np.asarray(values, dtype=np.float64)
        arr = arr[np.isfinite(arr)]
        if arr.size == 0:
            raise ProjectError("Khong co gia tri huu han de thong ke.")
        return arr

    @staticmethod
    def compute_spread(val_a: float, val_b: float) -> float:
        """Tinh chenh lech tuyet doi theo diem phan tram."""
        if not (np.isfinite(val_a) and np.isfinite(val_b)):
            raise ProjectError("Gia tri tinh chenh lech khong hop le.")
        return float(np.abs(float(val_a) - float(val_b)))


class MedianIqrMetric(RangeMetric):
    """Thong ke bang Q1, trung vi va Q3 (chong nhieu ngoai lai)."""

    @property
    def metric_name(self) -> str:
        return "median_iqr"

    def summarize_series(
        self, values: np.ndarray
    ) -> tuple[float, float, float]:
        arr = self.extract_valid(values)
        return (
            float(np.quantile(arr, 0.25)),
            float(np.median(arr)),
            float(np.quantile(arr, 0.75)),
        )


class MeanStdMetric(RangeMetric):
    """Thong ke doi chung bang trung binh va do lech chuan."""

    @property
    def metric_name(self) -> str:
        return "mean_std"

    def summarize_series(
        self, values: np.ndarray
    ) -> tuple[float, float, float]:
        arr = self.extract_valid(values)
        mean = float(np.mean(arr))
        std = float(np.std(arr))
        return (mean - std, mean, mean + std)


class MarketSummary:
    """Doi tuong chua bang ket qua tong hop va ho tro truy xuat."""

    def __init__(self, table: pd.DataFrame) -> None:
        if table.empty or "trung_vi_pct" not in table.columns:
            raise ProjectError("Bang MarketSummary khong hop le hoac rong.")
        self.table = table.reset_index(drop=True).copy()

    def __len__(self) -> int:
        return len(self.table)

    def __getitem__(self, index: int | slice) -> Any:
        if isinstance(index, slice):
            return MarketSummary(self.table.iloc[index])
        if isinstance(index, int):
            if index < 0:
                index += len(self.table)
            if index < 0 or index >= len(self.table):
                raise IndexError("Chi so MarketSummary vuot qua gioi han.")
            return self.table.iloc[index].to_dict()
        raise TypeError("Chi so phai la int hoac slice.")

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, MarketSummary):
            return NotImplemented
        max_self = float(np.max(self.table["trung_vi_pct"].to_numpy()))
        max_other = float(np.max(other.table["trung_vi_pct"].to_numpy()))
        return max_self < max_other

    def __repr__(self) -> str:
        return f"{type(self).__name__}(rows={len(self)})"

    def to_dataframe(self) -> pd.DataFrame:
        """Tra ve ban sao DataFrame cua ket qua."""
        return self.table.copy()


class StockRangeAnalyzer:
    """Dieu phoi phan tich hai tang tren du lieu da lam sach."""

    def __init__(
        self,
        metric: RangeMetric | None = None,
        config: dict[str, Any] | None = None,
    ) -> None:
        """Khoi tao bo phan tich voi chien luoc thong ke va cau hinh.

        Tham so:
            metric: Doi tuong ke thua RangeMetric (mac dinh MedianIqrMetric).
            config: Tu dien cau hinh (mac dinh doc tu load_config).

        Tra ve:
            Khong tra ve gia tri.

        Ngoai le:
            ProjectError: Neu metric khong ke thua RangeMetric.
        """
        chosen = MedianIqrMetric() if metric is None else metric
        if not isinstance(chosen, RangeMetric):
            raise ProjectError("Metric phai ke thua RangeMetric.")
        self.metric = chosen
        self.config = load_config() if config is None else config

    @property
    def market_labels(self) -> dict[str, str]:
        """Tra ve anh xa nhan thi truong tu cau_hinh.yaml."""
        return dict(self.config["phan_tich"]["nhan_thi_truong"])

    @staticmethod
    def validate_inputs(df: pd.DataFrame, group_cols: list[str]) -> None:
        """Kiem tra DataFrame sach va danh sach cot phan nhom."""
        if not isinstance(df, pd.DataFrame) or df.empty:
            raise ProjectError("DataFrame dau vao rong.")
        if not group_cols or not isinstance(group_cols, list):
            raise ProjectError("Danh sach cot phan nhom khong duoc rong.")
        required = {"ticker", "range_pct", *group_cols}
        missing = [c for c in required if c not in df.columns]
        if missing:
            raise ProjectError(f"Thieu cot bat buoc: {missing}.")

    def ticker_level(
        self, df: pd.DataFrame, spec: AnalysisSpec
    ) -> pd.DataFrame:
        """Tong hop tang 1: tinh dai dien tung ma va loc theo nguong."""
        cols = list(dict.fromkeys(["ticker", "range_pct", *spec.group_cols]))
        valid = df.loc[df["range_pct"].notna(), cols]
        if valid.empty:
            raise ProjectError("Khong co gia tri range_pct hop le.")
        rows: list[dict[str, Any]] = []
        grp_keys = ["ticker", *spec.group_cols]
        for keys, sub in valid.groupby(grp_keys, sort=True):
            count = int(np.int64(len(sub)))
            if count < spec.min_sessions:
                continue
            key_t = keys if isinstance(keys, tuple) else (keys,)
            _, med, _ = self.metric.summarize_series(
                sub["range_pct"].to_numpy()
            )
            rec: dict[str, Any] = {"ticker": key_t[0]}
            for col, val in zip(spec.group_cols, key_t[1:]):
                rec[col] = val
            rec["ticker_val"] = med
            rec["so_phien"] = count
            rows.append(rec)
        if not rows:
            raise ProjectError("Khong co ma nao dat nguong phien.")
        return pd.DataFrame(rows)

    def summarize(
        self,
        df: pd.DataFrame,
        group_cols: list[str],
        min_sessions: int = 1,
    ) -> pd.DataFrame:
        """Tong hop hai tang tren du lieu sach bang Pandas va NumPy.

        Tham so:
            df: Bang phien giao dich da lam sach.
            group_cols: Danh sach cot phan nhom.
            min_sessions: So phien toi thieu cua moi ma.

        Tra ve:
            DataFrame gom cac cot nhom va SUMMARY_COLS.

        Ngoai le:
            ProjectError: Neu dau vao khong hop le hoac rong sau loc.
        """
        self.validate_inputs(df, group_cols)
        spec = AnalysisSpec(group_cols=group_cols, min_sessions=min_sessions)
        t_df = self.ticker_level(df, spec)
        rows: list[dict[str, Any]] = []
        for keys, sub in t_df.groupby(list(spec.group_cols), sort=True):
            key_t = keys if isinstance(keys, tuple) else (keys,)
            q1, med, q3 = self.metric.summarize_series(
                sub["ticker_val"].to_numpy()
            )
            rec = dict(zip(spec.group_cols, key_t))
            rec["trung_vi_pct"] = med
            rec["q1_pct"] = q1
            rec["q3_pct"] = q3
            rec["so_ma"] = int(np.int64(sub["ticker"].nunique()))
            rec["so_phien"] = int(np.sum(sub["so_phien"].to_numpy(np.int64)))
            rows.append(rec)
        return pd.DataFrame(rows)[[*spec.group_cols, *SUMMARY_COLS]]

    def __call__(
        self,
        df: pd.DataFrame,
        group_cols: list[str],
        min_sessions: int = 1,
    ) -> MarketSummary:
        return MarketSummary(self.summarize(df, group_cols, min_sessions))

    def answer_question(self, df: pd.DataFrame) -> dict[str, object]:
        """Tra loi cau hoi nghien cuu ve chenh lech bien do theo san.

        Tham so:
            df: Bang phien giao dich da lam sach.

        Tra ve:
            Tu dien tom tat cac chi so theo san va nhom tai chinh.

        Ngoai le:
            ProjectError: Neu thieu san hoac nhom de so sanh.
        """
        table = self.summarize(df, ["market", "group"])
        pivot = table.pivot(
            index="market", columns="group", values="trung_vi_pct"
        )
        for col in ("ca_hai", "chi_mot"):
            if col not in pivot.columns:
                raise ProjectError(f"Thieu nhom '{col}' de so sanh.")
        spreads: dict[str, float] = {}
        for mkt in self.config["phan_tich"]["thi_truong"]:
            if mkt not in pivot.index:
                raise ProjectError(f"Thieu du lieu cho san '{mkt}'.")
            spreads[mkt] = self.metric.compute_spread(
                float(pivot.loc[mkt, "ca_hai"]),
                float(pivot.loc[mkt, "chi_mot"]),
            )
        top = max(spreads, key=lambda k: spreads[k])
        return {
            "thi_truong_chenh_lon_nhat": top,
            "thi_truong_hien_thi_phan_bo": self.market_labels.get(top, top),
            "trung_vi_ca_hai_lon_nhat_pct": round(
                float(pivot.loc[top, "ca_hai"]), 4
            ),
            "trung_vi_chi_mot_lon_nhat_pct": round(
                float(pivot.loc[top, "chi_mot"]), 4
            ),
            "chenh_lon_nhat_dpt": round(spreads[top], 4),
            "so_ma": int(np.int64(df["ticker"].nunique())),
            "chenh_hose_dpt": round(spreads["HOSE"], 4),
            "chenh_hnx_dpt": round(spreads["HNX"], 4),
            "chenh_upcom_dpt": round(spreads["UPCOM"], 4),
        }

    def __repr__(self) -> str:
        return f"{type(self).__name__}(metric={self.metric.metric_name!r})"


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tong hop trung vi hai tang theo cac cot phan nhom.

    Tham so:
        df: DataFrame phien giao dich da lam sach.
        theo: Danh sach ten cot can gom nhom (vi du ["market", "group"]).

    Tra ve:
        DataFrame gom cac cot theo, trung_vi_pct, q1_pct, q3_pct,
        so_ma, so_phien.

    Ngoai le:
        ProjectError: Neu du lieu hoac danh sach cot khong hop le.
    """
    return StockRangeAnalyzer().summarize(df, theo)


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tra loi cau hoi nghien cuu ve chenh lech bien do theo san.

    Tham so:
        df: DataFrame phien giao dich da lam sach.

    Tra ve:
        Tu dien chua san chenh lon nhat, cac gia tri trung vi va do
        chenh lech theo tung san giao dich.

    Ngoai le:
        ProjectError: Neu thieu nhom hoac san de so sanh.
    """
    return StockRangeAnalyzer().answer_question(df)


def phan_tich_do_nhay(
    df: pd.DataFrame, nguong_list: list[int] | None = None
) -> pd.DataFrame:
    """Kiem tra do ben ket luan theo nguong so phien va phuong phap do.

    Tham so:
        df: DataFrame phien giao dich da lam sach.
        nguong_list: Danh sach nguong so phien; mac dinh doc tu cau hinh.

    Tra ve:
        Bang so sanh trung vi va chenh lech theo tung san va nguong.

    Ngoai le:
        ProjectError: Neu du lieu rong hoac khong co ma dat nguong.
    """
    StockRangeAnalyzer.validate_inputs(df, ["market", "group"])
    cfg = load_config()["phan_tich"]
    raw_list = (
        [1, *cfg["nguong_phien"]] if nguong_list is None else nguong_list
    )
    thresholds = sorted({int(k) for k in raw_list})
    analyzer = StockRangeAnalyzer()
    rows: list[dict[str, Any]] = []
    for k in thresholds:
        tbl = analyzer.summarize(df, ["market", "group"], min_sessions=k)
        piv = tbl.pivot(index="market", columns="group", values="trung_vi_pct")
        ma_map = tbl.groupby("market")["so_ma"].sum().to_dict()
        phien_map = tbl.groupby("market")["so_phien"].sum().to_dict()
        for mkt in piv.index:
            if "ca_hai" not in piv.columns or "chi_mot" not in piv.columns:
                continue
            v_both = piv.loc[mkt, "ca_hai"]
            v_one = piv.loc[mkt, "chi_mot"]
            if pd.isna(v_both) or pd.isna(v_one):
                continue
            rows.append(
                {
                    "nguong_phien": k,
                    "market": mkt,
                    "ca_hai_pct": float(v_both),
                    "chi_mot_pct": float(v_one),
                    "chenh_dpt": RangeMetric.compute_spread(v_both, v_one),
                    "so_ma": int(np.int64(ma_map[mkt])),
                    "so_phien": int(np.int64(phien_map[mkt])),
                }
            )
    if not rows:
        raise ProjectError("Khong du du lieu de phan tich do nhay.")
    return pd.DataFrame(rows)


def phan_tich_theo_quy(df: pd.DataFrame) -> pd.DataFrame:
    """Tong hop trung vi hai tang theo tung quy bang Pandas.

    Tham so:
        df: DataFrame phien giao dich da lam sach co cot date.

    Tra ve:
        Bang tong hop theo quarter, market, group.

    Ngoai le:
        ProjectError: Neu thieu cot date hoac ngay khong hop le.
    """
    StockRangeAnalyzer.validate_inputs(df, ["date", "market", "group"])
    work = df.copy()
    parsed = pd.to_datetime(work["date"], errors="coerce")
    work = work.loc[parsed.notna()].copy()
    if work.empty:
        raise ProjectError("Khong co ngay hop le de phan tich theo quy.")
    work["quarter"] = parsed.loc[work.index].dt.to_period("Q").astype(str)
    work["quarter"] = work["quarter"].str.replace("Q", "-Q", regex=False)
    return tong_hop(work, ["quarter", "market", "group"])
