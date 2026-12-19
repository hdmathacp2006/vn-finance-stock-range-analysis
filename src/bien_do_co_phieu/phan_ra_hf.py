"""Phan ra ba nhom con trong danh muc Hugging Face theo san va muc do dong thuan."""

import numpy as np
import pandas as pd

from .doi_chieu import ReportChecks
from .lop_co_so import ProjectError, order_markets, validate_columns
from .thong_ke import RangeAnalyzer

HF_GROUP_ORDER = ("dong_thuan", "bds_chi_hf", "khac_chi_hf")
HF_GROUP_LABELS = {
    "dong_thuan": "Đồng thuận (cả hai)",
    "bds_chi_hf": "BĐS (chỉ HF)",
    "khac_chi_hf": "Ngành khác (chỉ HF)",
}


class HfSubgroupAnalyzer:
    """Phan tich 3 nhom con ben trong danh muc Hugging Face theo san giao dich.

    Tham so:
        analyzer: Doi tuong RangeAnalyzer dung chung cau hinh, seed va thu tu san.

    Tra ve:
        Thuc the HfSubgroupAnalyzer da khoi tao.

    Ngoai le:
        ProjectError: Khi analyzer hoac danh sach nhan uu tien khong hop le.
    """

    def __init__(
        self, analyzer: RangeAnalyzer, checks: ReportChecks | None = None
    ) -> None:
        """Khoi tao bo phan ra nhom con HF qua thanh phan (composition) voi RangeAnalyzer.

        Tham so:
            analyzer: RangeAnalyzer cung cap cau hinh thi truong va nhan uu tien.
            checks: Bo doi chieu cua cung lan phan tich.

        Tra ve:
            Khong tra ve gia tri (None).

        Ngoai le:
            ProjectError: Khi analyzer khong hop le hoac thieu `doi_chieu.nhan_uu_tien`.
        """
        if not isinstance(analyzer, RangeAnalyzer):
            raise ProjectError("HfSubgroupAnalyzer: invalid analyzer")
        self.analyzer = analyzer
        self.checks = checks if checks is not None else ReportChecks(analyzer)
        self.priority = self.checks.priority
        if not self.priority:
            raise ProjectError("HfSubgroupAnalyzer: missing doi_chieu.nhan_uu_tien")

    @property
    def priority_labels(self) -> tuple[str, ...]:
        """Tra ve danh sach nhan bat dong san uu tien ra soat.

        Tham so:
            Khong co (None).

        Tra ve:
            Tuple chuoi ten nganh uu tien ra soat.

        Ngoai le:
            Khong co (None).
        """
        return self.priority

    def __repr__(self) -> str:
        """Tra ve chuoi bieu dien ro rang cua doi tuong HfSubgroupAnalyzer.

        Tham so:
            Khong co (None).

        Tra ve:
            Chuoi mo ta so nhan uu tien va so thi truong cau hinh.

        Ngoai le:
            Khong co (None).
        """
        return (
            f"{type(self).__name__}(priority={len(self.priority)}, "
            f"markets={len(self.analyzer.markets)})"
        )

    def ticker_subgroups(
        self, df: pd.DataFrame, stocks: pd.DataFrame | None = None
    ) -> pd.DataFrame:
        """Gop du lieu cap ma cho danh muc HF va gan nhan 3 nhom con.

        Tham so:
            df: DataFrame phien giao dich da lam sach co industry va sector.
            stocks: Bang trung vi da gan nhan cua cung dau vao.

        Tra ve:
            DataFrame moi dong mot ma HF gom `nhom_hf`, `median_pct`, `so_phien` va `med_close`.

        Ngoai le:
            ProjectError: Khi thieu cot, trung nhan nganh hoac khong co ma HF nao.
        """
        if stocks is None:
            stocks = self.checks.stocks(df)
        validate_columns(stocks, ["industry", "sector"], "HF subgroup")
        hf = self.checks.members(stocks, "hf")
        if hf.empty:
            raise ProjectError("HfSubgroupAnalyzer: no Hugging Face tickers")
        out = hf[["market", "subgroup", "ticker", "industry", "range_pct", "so_phien"]]
        out = out.rename(columns={"range_pct": "median_pct"})
        out.insert(4, "nhom_hf", np.select(
            [out["subgroup"].eq("ca_hai").to_numpy(dtype=bool),
             out["industry"].isin(self.priority_labels).to_numpy(dtype=bool)],
            ["dong_thuan", "bds_chi_hf"], default="khac_chi_hf",
        ))
        out["med_close"] = out["ticker"].map(self.close_medians(df))
        return out.sort_values(["market", "nhom_hf", "ticker"]).reset_index(drop=True)

    @staticmethod
    def close_medians(df: pd.DataFrame) -> pd.Series:
        """Tinh rieng trung vi gia dong cua theo ma tu cot `close`.

        Tham so:
            df: DataFrame phien giao dich da lam sach.

        Tra ve:
            Series theo ma; rong khi khong co cot `close`, de gia tri khuyet
            duoc giu nguyen neu ma khong co gia huu han nao.

        Ngoai le:
            Khong co (None).
        """
        if "close" not in df:
            return pd.Series(dtype=float)
        close = pd.to_numeric(df["close"], errors="coerce")
        return close.where(np.isfinite(close)).groupby(df["ticker"]).median()

    def summarize_subgroups(
        self, df: pd.DataFrame, tickers: pd.DataFrame | None = None
    ) -> pd.DataFrame:
        """Tong hop trung vi, tu phan vi Q1/Q3 va ty trong 3 nhom con HF theo san.

        Tham so:
            df: DataFrame phien giao dich da lam sach.
            tickers: Bang cap ma da tinh san tu `ticker_subgroups` (tuy chon).

        Tra ve:
            DataFrame `b10_phan_ra_nhom_con_hf.csv` theo tung san va nhom con HF.

        Ngoai le:
            ProjectError: Khi du lieu khong hop le hoac khong co ma HF nao.
        """
        tkr_df = tickers if tickers is not None else self.ticker_subgroups(df)
        markets = order_markets(tkr_df["market"], self.analyzer.markets)
        labels = self.analyzer.market_labels
        rows: list[dict[str, object]] = []
        for mkt in markets:
            sub_m = tkr_df[tkr_df["market"] == mkt]
            total_hf = len(sub_m)
            dt_rows = sub_m[sub_m["nhom_hf"] == "dong_thuan"]
            dt_med = float(dt_rows["median_pct"].median()) if not dt_rows.empty else np.nan
            for grp in HF_GROUP_ORDER:
                part = sub_m[sub_m["nhom_hf"] == grp]
                if part.empty:
                    continue
                vals = part["median_pct"].to_numpy(dtype=float)
                med = float(np.median(vals))
                q1, q3 = float(np.percentile(vals, 25)), float(np.percentile(vals, 75))
                closes = part["med_close"].dropna()
                rows.append({
                    "market": mkt, "nhan_san": labels.get(mkt, mkt),
                    "nhom_hf": grp, "nhan_nhom": HF_GROUP_LABELS[grp],
                    "so_ma": int(len(part)), "ty_trong_hf_pct": 100.0 * len(part) / total_hf,
                    "median_pct": med, "q1_pct": q1, "q3_pct": q3, "iqr_pct": q3 - q1,
                    "chenh_voi_dong_thuan_dpt": med - dt_med if np.isfinite(dt_med) else np.nan,
                    "so_phien_min": int(part["so_phien"].min()),
                    "so_phien_median": float(part["so_phien"].median()),
                    "trung_vi_gia_dong_cua": float(closes.median()) if not closes.empty else np.nan,
                })
        return pd.DataFrame(rows)

    def summary_metrics(
        self, df: pd.DataFrame, table: pd.DataFrame | None = None
    ) -> dict[str, object]:
        """Rut trich chi so phan ra nhom con HF de ghi vao `tom_tat.json`.

        Tham so:
            df: DataFrame phien giao dich da lam sach.
            table: Bang tong hop tinh san tu `summarize_subgroups` (tuy chon).

        Tra ve:
            Dict chua trung vi va chenh lech so voi nhom dong thuan theo tung san.

        Ngoai le:
            ProjectError: Khi khong the tong hop bang nhom con HF.
        """
        tbl = table if table is not None else self.summarize_subgroups(df)
        metrics: dict[str, object] = {}
        for row in tbl.itertuples(index=False):
            mkt, grp = str(row.market).lower(), str(row.nhom_hf)
            metrics[f"hf_{grp}_pct_{mkt}"] = round(float(row.median_pct), 4)
            if grp != "dong_thuan":
                gap = float(row.chenh_voi_dong_thuan_dpt)
                metrics[f"hf_chenh_{grp}_dpt_{mkt}"] = (
                    round(gap, 4) if np.isfinite(gap) else "khong_du_du_lieu"
                )
        return metrics

    @staticmethod
    def quarterly_summary_metrics(quarterly: pd.DataFrame) -> dict[str, object]:
        """Dem so quy so sanh duoc va so quy co hieu am theo tung san tu bang B14.

        Tham so:
            quarterly: DataFrame `b14_hai_danh_muc_theo_quy.csv` tu `ReportChecks`.

        Tra ve:
            Dict gom `so_quy_so_sanh_<san>` va `so_quy_am_<san>`.

        Ngoai le:
            KeyError: Khi thieu cot `market` hoac `chenh_nguon_dpt`.
        """
        metrics: dict[str, object] = {}
        for mkt, sub in quarterly.groupby("market", sort=False):
            valid = pd.to_numeric(sub["chenh_nguon_dpt"], errors="coerce").dropna()
            key = str(mkt).lower()
            metrics[f"so_quy_so_sanh_{key}"] = int(len(valid))
            metrics[f"so_quy_am_{key}"] = int((valid < 0).sum())
        return metrics
