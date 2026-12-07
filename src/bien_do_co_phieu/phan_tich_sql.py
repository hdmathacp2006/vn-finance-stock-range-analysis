"""SQL and NumPy two-level stock range analysis engine."""
from abc import ABC, abstractmethod
import re
import sqlite3
from typing import Any

import numpy as np
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import ProjectError

IDENTIFIER_RE = re.compile(r"^[a-z][a-z0-9_]*$")
TICKER_RE = re.compile(r"^[A-Z0-9]{1,10}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SUMMARY_COLS = ["trung_vi_pct", "q1_pct", "q3_pct", "so_ma", "so_phien"]


def compute_box_stats(values: np.ndarray) -> tuple[float, float, float]:
    """Tinh Q1, trung vi va Q3 cho mang so thuc.

    Tham so:
        values: Mang NumPy 1 chieu.

    Tra ve:
        Bo ba (q1, median, q3) theo don vi phan tram.

    Ngoai le:
        ProjectError: Neu mang dau vao rong hoac toan NaN.
    """
    arr = np.asarray(values, dtype=np.float64)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        raise ProjectError("Khong co gia tri hop le de tinh trung vi.")
    return (
        float(np.quantile(arr, 0.25)),
        float(np.median(arr)),
        float(np.quantile(arr, 0.75)),
    )


def summarize_ticker_rows(
    df: pd.DataFrame, group_cols: list[str], has_count_col: bool = False
) -> pd.DataFrame:
    """Tinh trung vi va so phien cho tung ma co phieu.

    Tham so:
        df: Bang phien giao dich da loc.
        group_cols: Danh sach cot phan nhom.
        has_count_col: True neu da co san cot so_phien tu SQL.

    Tra ve:
        DataFrame gom ticker, group_cols, ticker_median, so_phien.

    Ngoai le:
        ProjectError: Neu bang rong.
    """
    if df.empty:
        raise ProjectError("Khong co ma nao dat nguong phien.")
    rows: list[dict[str, Any]] = []
    for keys, sub in df.groupby(["ticker", *group_cols], sort=True):
        key_t = keys if isinstance(keys, tuple) else (keys,)
        _, med, _ = compute_box_stats(sub["range_pct"].to_numpy())
        rec: dict[str, Any] = {"ticker": key_t[0]}
        for col, val in zip(group_cols, key_t[1:]):
            rec[col] = val
        rec["ticker_median"] = med
        count = sub["so_phien"].iloc[0] if has_count_col else len(sub)
        rec["so_phien"] = int(np.int64(count))
        rows.append(rec)
    return pd.DataFrame(rows)


def summarize_group_rows(
    ticker_df: pd.DataFrame, group_cols: list[str]
) -> pd.DataFrame:
    """Tong hop Q1, trung vi, Q3 tren ket qua tung ma.

    Tham so:
        ticker_df: Bang trung vi theo ma tu tang 1.
        group_cols: Danh sach cot phan nhom.

    Tra ve:
        DataFrame co cac cot group_cols va SUMMARY_COLS.

    Ngoai le:
        ProjectError: Neu bang tang 1 rong.
    """
    if ticker_df.empty:
        raise ProjectError("Bang trung vi theo ma dang rong.")
    rows: list[dict[str, Any]] = []
    for keys, sub in ticker_df.groupby(group_cols, sort=True):
        key_t = keys if isinstance(keys, tuple) else (keys,)
        q1, med, q3 = compute_box_stats(sub["ticker_median"].to_numpy())
        rec = dict(zip(group_cols, key_t))
        rec["trung_vi_pct"] = med
        rec["q1_pct"] = q1
        rec["q3_pct"] = q3
        rec["so_ma"] = int(np.int64(sub["ticker"].nunique()))
        rec["so_phien"] = int(np.sum(sub["so_phien"].to_numpy(np.int64)))
        rows.append(rec)
    return pd.DataFrame(rows)[[*group_cols, *SUMMARY_COLS]]


class QuerySpec:
    """Dac ta mot truy van SQL co tham so va ten dinh danh an toan."""

    def __init__(
        self, name: str, sql: str, params: tuple[Any, ...] = ()
    ) -> None:
        if not name or not sql.strip():
            raise ProjectError("Ten truy van va SQL khong duoc rong.")
        self.name = str(name)
        self.sql = sql
        self.params = tuple(params)

    @staticmethod
    def validate_identifier(name: str) -> str:
        """Kiem tra ten cot bang Regex chong SQL injection."""
        if not isinstance(name, str) or not IDENTIFIER_RE.match(name):
            raise ProjectError(f"Ten cot SQL khong hop le: {name!r}.")
        return name

    def __repr__(self) -> str:
        cls = type(self).__name__
        return (
            f"{cls}(name={self.name!r}, sql={self.sql!r}, "
            f"params={self.params!r})"
        )

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, QuerySpec):
            return NotImplemented
        return (
            self.name == other.name
            and self.sql == other.sql
            and self.params == other.params
        )

    def __hash__(self) -> int:
        return hash((self.name, self.sql, self.params))


class AnalysisBackend(ABC):
    """Lop co so truu tuong cho bo may tong hop bien do hai tang."""

    @property
    @abstractmethod
    def backend_name(self) -> str:
        """Ten bo may phan tich."""

    @abstractmethod
    def ticker_medians(
        self,
        df: pd.DataFrame,
        group_cols: list[str],
        min_sessions: int,
        start_date: str,
        end_before: str,
    ) -> pd.DataFrame:
        """Tong hop tang 1 theo tung ma."""

    @abstractmethod
    def group_summary(
        self, ticker_df: pd.DataFrame, group_cols: list[str]
    ) -> pd.DataFrame:
        """Tong hop tang 2 tren ket qua cac ma."""

    def run_pipeline(
        self,
        df: pd.DataFrame,
        group_cols: list[str],
        min_sessions: int = 1,
        start_date: str = "1900-01-01",
        end_before: str = "2100-01-01",
    ) -> pd.DataFrame:
        """Chay quy trinh hai tang chuan tren backend hien tai.

        Tham so:
            df: Bang phien giao dich da lam sach.
            group_cols: Danh sach cot phan nhom.
            min_sessions: Nguong so phien toi thieu.
            start_date: Moc ngay bat dau loc.
            end_before: Moc ngay ket thuc loc.

        Tra ve:
            DataFrame ket qua tong hop theo nhom.

        Ngoai le:
            ProjectError: Neu tham so hoac du lieu khong hop le.
        """
        if min_sessions < 1:
            raise ProjectError("Nguong so phien phai lon hon hoac bang 1.")
        t_df = self.ticker_medians(
            df, group_cols, min_sessions, start_date, end_before
        )
        return self.group_summary(t_df, group_cols)

    @staticmethod
    def compute_spread(val_a: float, val_b: float) -> float:
        """Tinh chenh lech tuyet doi theo diem phan tram."""
        if not (np.isfinite(val_a) and np.isfinite(val_b)):
            raise ProjectError("Gia tri tinh chenh lech khong hop le.")
        return float(np.abs(float(val_a) - float(val_b)))


class SqliteBackend(AnalysisBackend):
    """Bo may phan tich dung SQLite in-memory va Regex/NumPy."""

    @property
    def backend_name(self) -> str:
        return "sqlite"

    @staticmethod
    def build_filter_query(
        group_cols: list[str],
        min_sessions: int,
        start_date: str,
        end_before: str,
    ) -> QuerySpec:
        """Tao QuerySpec loc IS NULL, ngay va HAVING COUNT(*) >= ?."""
        safe = [QuerySpec.validate_identifier(c) for c in group_cols]
        q_cols = [f'"{c}"' for c in safe]
        grp = ", ".join(['"ticker"', *q_cols])
        sel = ", ".join(f'p."{c}"' for c in safe)
        join_on = " AND ".join(f'p."{c}" = q."{c}"' for c in safe)
        order_by = ", ".join(['p."ticker"', *(f'p."{c}"' for c in safe)])
        sql = (
            f"WITH qualified AS ("
            f"  SELECT {grp}, COUNT(*) AS so_phien FROM prices "
            f"  WHERE range_pct IS NOT NULL AND date IS NOT NULL "
            f"    AND date >= ? AND date < ? "
            f"  GROUP BY {grp} HAVING COUNT(*) >= ?"
            f") "
            f'SELECT p."ticker", {sel}, p.range_pct, q.so_phien '
            f"FROM prices AS p INNER JOIN qualified AS q "
            f'  ON p."ticker" = q."ticker" AND {join_on} '
            f"WHERE p.range_pct IS NOT NULL AND p.date >= ? AND p.date < ? "
            f"ORDER BY {order_by}"
        )
        params = (start_date, end_before, min_sessions, start_date, end_before)
        return QuerySpec(name="qualified_ticker_rows", sql=sql, params=params)

    @staticmethod
    def validate_row_formats(df: pd.DataFrame) -> None:
        """Kiem tra dinh dang ticker va date bang Regex."""
        tickers = df["ticker"].dropna().astype(str)
        if not tickers.empty and not tickers.str.match(TICKER_RE).all():
            raise ProjectError("Phat hien ma co phieu sai dinh dang Regex.")
        dates = df["date"].dropna().astype(str).str.slice(0, 10)
        if not dates.empty and not dates.str.match(DATE_RE).all():
            raise ProjectError("Phat hien ngay giao dich sai dinh dang.")

    def ticker_medians(
        self,
        df: pd.DataFrame,
        group_cols: list[str],
        min_sessions: int,
        start_date: str,
        end_before: str,
    ) -> pd.DataFrame:
        """Loc bang SQLite va tinh trung vi tung ma bang NumPy."""
        self.validate_row_formats(df)
        work = df[["ticker", "date", "range_pct", *group_cols]].copy()
        work["date"] = work["date"].astype(str).str.slice(0, 10)
        spec = self.build_filter_query(
            group_cols, min_sessions, start_date, end_before
        )
        with sqlite3.connect(":memory:") as conn:
            work.to_sql("prices", conn, if_exists="replace", index=False)
            filtered = pd.read_sql_query(spec.sql, conn, params=spec.params)
        return summarize_ticker_rows(filtered, group_cols, has_count_col=True)

    def group_summary(
        self, ticker_df: pd.DataFrame, group_cols: list[str]
    ) -> pd.DataFrame:
        """Tong hop Q1, trung vi, Q3 tren ket qua tung ma."""
        return summarize_group_rows(ticker_df, group_cols)


class PandasNumpyBackend(AnalysisBackend):
    """Bo may doi chieu dung Pandas groupby va NumPy vector hoa."""

    @property
    def backend_name(self) -> str:
        return "pandas_numpy"

    def ticker_medians(
        self,
        df: pd.DataFrame,
        group_cols: list[str],
        min_sessions: int,
        start_date: str,
        end_before: str,
    ) -> pd.DataFrame:
        """Tinh trung vi tung ma bang Pandas va NumPy."""
        dates = df["date"].astype(str).str.slice(0, 10)
        mask = (
            df["range_pct"].notna()
            & dates.ge(start_date)
            & dates.lt(end_before)
        )
        valid = df.loc[mask, ["ticker", *group_cols, "range_pct"]]
        counts = valid.groupby(["ticker", *group_cols])["range_pct"].transform(
            "size"
        )
        qualified = valid.loc[counts >= min_sessions]
        return summarize_ticker_rows(
            qualified, group_cols, has_count_col=False
        )

    def group_summary(
        self, ticker_df: pd.DataFrame, group_cols: list[str]
    ) -> pd.DataFrame:
        """Tong hop tang 2 bang NumPy tu ket qua tang 1."""
        return summarize_group_rows(ticker_df, group_cols)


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
    """Lop dieu phoi phan tich bien do co phieu theo quan he chua."""

    def __init__(
        self,
        backend: AnalysisBackend | None = None,
        config: dict[str, Any] | None = None,
    ) -> None:
        """Khoi tao bo phan tich voi backend va cau hinh.

        Tham so:
            backend: Bo may thuc thi (mac dinh SqliteBackend).
            config: Tu dien cau hinh (mac dinh doc tu load_config).

        Tra ve:
            Khong tra ve gia tri.

        Ngoai le:
            ProjectError: Neu backend khong ke thua AnalysisBackend.
        """
        chosen = SqliteBackend() if backend is None else backend
        if not isinstance(chosen, AnalysisBackend):
            raise ProjectError("Backend phai ke thua AnalysisBackend.")
        self.backend = chosen
        self.config = load_config() if config is None else config

    @property
    def market_labels(self) -> dict[str, str]:
        """Tra ve anh xa nhan thi truong tu cau_hinh.yaml."""
        return dict(self.config["phan_tich"]["nhan_thi_truong"])

    @staticmethod
    def validate_inputs(df: pd.DataFrame, group_cols: list[str]) -> None:
        """Kiem tra DataFrame va danh sach cot phan nhom."""
        if not isinstance(df, pd.DataFrame) or df.empty:
            raise ProjectError("DataFrame dau vao rong.")
        if not group_cols or not isinstance(group_cols, list):
            raise ProjectError("Danh sach cot phan nhom khong duoc rong.")
        required = {"ticker", "date", "range_pct", *group_cols}
        missing = [c for c in required if c not in df.columns]
        if missing:
            raise ProjectError(f"Thieu cot bat buoc: {missing}.")
        for col in group_cols:
            QuerySpec.validate_identifier(col)

    def summarize(
        self, df: pd.DataFrame, group_cols: list[str]
    ) -> pd.DataFrame:
        """Tong hop hai tang theo danh sach cot nhom.

        Tham so:
            df: Bang phien giao dich da lam sach.
            group_cols: Danh sach cot phan nhom.

        Tra ve:
            DataFrame ket qua tong hop.

        Ngoai le:
            ProjectError: Neu dau vao khong hop le.
        """
        self.validate_inputs(df, group_cols)
        cfg = self.config["phan_tich"]
        return self.backend.run_pipeline(
            df=df,
            group_cols=group_cols,
            min_sessions=1,
            start_date=str(cfg["tu_ngay"]),
            end_before=str(cfg["den_truoc"]),
        )

    def __call__(
        self, df: pd.DataFrame, group_cols: list[str]
    ) -> MarketSummary:
        return MarketSummary(self.summarize(df, group_cols))

    def answer_question(self, df: pd.DataFrame) -> dict[str, object]:
        """Tra loi cau hoi nghien cuu ve chenh lech theo san.

        Tham so:
            df: Bang phien giao dich da lam sach.

        Tra ve:
            Tu dien tom tat cac chi so theo san va nhom tai chinh.

        Ngoai le:
            ProjectError: Neu thieu san hoac khong du du lieu so sanh.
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
            spreads[mkt] = self.backend.compute_spread(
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
        return f"{type(self).__name__}(backend={self.backend.backend_name!r})"
