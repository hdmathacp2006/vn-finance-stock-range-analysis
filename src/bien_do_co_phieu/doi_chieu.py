"""Doi chieu phan nganh tai chinh va lap danh sach ma can ra soat."""

from pathlib import Path

import pandas as pd

from .lop_co_so import ProjectError, order_markets, validate_columns
from .thong_ke import RangeAnalyzer


class ReportChecks:
    """So sanh cac danh muc tren trung vi rieng tung ticker.

    Tham so:
        settings: Nhan uu tien, thu tu san va thu muc xuat CSV.

    Tra ve:
        Doi tuong ReportChecks.

    Ngoai le:
        ProjectError: Thu muc xuat nam ngoai ket_qua.
    """

    SOURCES = {"mendeley": "chi_mendeley", "hf": "chi_hugging_face"}

    def __init__(self, settings: dict) -> None:
        """Luu nhan uu tien, thu tu san va kiem thu muc dau ra.

        Tham so:
            settings: Dict tham so cua lop.

        Tra ve:
            None.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        self.priority = settings["nhan_uu_tien"]
        self.markets = settings.get("thi_truong", ["HOSE", "HNX", "UPCOM"])
        self.folder = Path(settings["thu_muc"])
        if self.folder.parts[:1] != ("ket_qua",) or ".." in self.folder.parts:
            raise ProjectError("Invalid report output folder")

    @classmethod
    def stocks(cls, clean: pd.DataFrame) -> pd.DataFrame:
        """Tong hop moi ma mot trung vi, so phien va kiem tra nhan nhom, san nhat quan.

        Tham so:
            clean: DataFrame phien giao dich da lam sach.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Bien do am, khong huu han hoac nhan ma mau thuan.
        """
        keys = ["market", "ticker", "subgroup"]
        RangeAnalyzer.validate_ranges(clean, keys)
        if not clean["subgroup"].isin(["ca_hai", *cls.SOURCES.values()]).all():
            raise ProjectError("Unknown source subgroup")
        sessions = pd.DataFrame(clean, copy=False)
        stocks = sessions.groupby(keys, as_index=False).agg(
            range_pct=("range_pct", "median"), so_phien=("range_pct", "size")
        )
        if stocks.duplicated("ticker").any():
            raise ProjectError("Conflicting source subgroups or markets for a ticker")
        return stocks

    @classmethod
    def compare_tickers(cls, stocks: pd.DataFrame, markets: pd.Index) -> pd.DataFrame:
        """So sanh hai danh muc co giao tren trung vi tung ma; giu san thieu mau.

        Tham so:
            stocks: DataFrame mot dong moi ticker.
            markets: Danh sach ma san can giu trong ket qua.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        result = pd.DataFrame(index=markets)
        for name, label in cls.SOURCES.items():
            selected = stocks.loc[stocks["subgroup"].isin(["ca_hai", label])]
            ranges = selected.groupby("market")["range_pct"]
            result[f"so_ma_{name}"] = ranges.size().reindex(markets, fill_value=0)
            result[f"{name}_pct"] = ranges.median()
        counts = stocks.groupby("market").size()
        result["so_ma_hop"] = counts.reindex(markets, fill_value=0)
        result["so_ma_chung"] = (
            result["so_ma_mendeley"] + result["so_ma_hf"] - result["so_ma_hop"]
        )
        result["chenh_nguon_dpt"] = result["mendeley_pct"] - result["hf_pct"]
        return result.reset_index()

    @classmethod
    def compare_catalogs(
        cls, clean: pd.DataFrame, markets: list[str] | None = None
    ) -> pd.DataFrame:
        """Tinh trung vi, co mau va chenh lech hai danh muc tren tung san.

        Tham so:
            clean: DataFrame phien giao dich da lam sach.
            markets: Danh sach ma san can giu trong ket qua.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Thieu cot, sai nhom con hoac mot ma thuoc nhieu san.
        """
        stocks = cls.stocks(clean)
        ordered = order_markets(stocks["market"], markets or ["HOSE", "HNX", "UPCOM"])
        return cls.compare_tickers(stocks, pd.Index(ordered, name="market"))

    @staticmethod
    def summary(comparison: pd.DataFrame) -> dict[str, object]:
        """Chuyen bang so sanh thanh dict chi so theo san; khong thay NA bang 0.

        Tham so:
            comparison: Bang doi chieu danh muc.

        Tra ve:
            dict[str, object].

        Ngoai le:
            Khong co ngoai le rieng.
        """
        summary: dict[str, object] = {}
        for row in comparison.to_dict("records"):
            market = row.pop("market").lower()
            for key, value in row.items():
                summary[f"{key}_{market}"] = value if pd.notna(value) else "khong_du_du_lieu"
        return summary

    def answer(self, clean: pd.DataFrame) -> dict[str, object]:
        """Tra loi cau hoi so sanh hai danh muc tren cac phien da kiem tra.

        Tham so:
            clean: DataFrame phien giao dich da lam sach.

        Tra ve:
            dict[str, object].

        Ngoai le:
            ProjectError: Thieu cot hoac khong the doi chieu nhom va san.
        """
        if not {"industry", "sector"}.intersection(clean):
            return self.summary(self.compare_catalogs(clean, self.markets))
        return self.result(*self.tables(clean))

    @staticmethod
    def validate_labels(clean: pd.DataFrame) -> None:
        """Kiem tra hai nhan nganh day du truoc khi doi chieu va ra soat.

        Tham so:
            clean: DataFrame phien giao dich da lam sach.

        Tra ve:
            None.

        Ngoai le:
            ProjectError: Thieu cot, nhan rong hoac nhan mau thuan.
        """
        labels = ["ticker", "industry", "sector"]
        validate_columns(clean, labels, "Catalog labels")
        if clean[labels].isna().any().any() or any(
            clean[col].astype(str).str.strip().eq("").any() for col in labels
        ):
            raise ProjectError("Catalog labels: missing label values")
        if clean[labels].drop_duplicates()["ticker"].duplicated().any():
            raise ProjectError("Conflicting source labels for a ticker")

    def tables(self, clean: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Lap bang goc, ma bat dong va do nhay sau khi de rieng ma uu tien.

        Tham so:
            clean: DataFrame phien giao dich da lam sach.

        Tra ve:
            Tuple ba DataFrame.

        Ngoai le:
            ProjectError: Thieu nhan nganh hoac mot ma co nhieu nhan.
        """
        labels = ["ticker", "industry", "sector"]
        self.validate_labels(clean)
        stocks = self.stocks(clean)
        metadata = clean[labels].drop_duplicates()
        if metadata["ticker"].duplicated().any():
            raise ProjectError("Conflicting source labels for a ticker")
        stocks = stocks.merge(metadata, on="ticker", validate="one_to_one")
        markets = pd.Index(order_markets(stocks["market"], self.markets), name="market")
        review = stocks.loc[stocks["subgroup"].ne("ca_hai")].copy()
        review["uu_tien_ra"] = (
            review["subgroup"].eq(self.SOURCES["hf"]) & review["industry"].isin(self.priority)
        )
        review["ly_do"] = review["uu_tien_ra"].map(
            {True: "bat_dong_nhan_bat_dong_san", False: "bat_dong_nhan_tai_chinh"}
        )
        review = review.sort_values(
            ["uu_tien_ra", "market", "ticker"], ascending=[False, True, True]
        )
        baseline = self.compare_tickers(stocks, markets)
        selected = stocks.loc[~stocks["ticker"].isin(review.loc[review["uu_tien_ra"], "ticker"])]
        after = self.compare_tickers(selected, markets)
        sensitivity = baseline.merge(
            after, on="market", suffixes=("_truoc", "_sau"), validate="one_to_one"
        )
        return baseline, review, sensitivity

    def weighting_sensitivity(self, clean: pd.DataFrame, thresholds: list[int]) -> pd.DataFrame:
        """So sanh hai danh muc theo trong so deu, gop phien va nguong so phien.

        Tham so:
            clean: DataFrame phien giao dich.
            thresholds: Nguong so phien toi thieu cho tung ma.

        Tra ve:
            DataFrame ket qua va co mau cua moi kich ban theo san.

        Ngoai le:
            ProjectError: Du lieu hoac nhom con khong hop le.
        """
        stocks = self.stocks(clean)
        markets = pd.Index(order_markets(stocks["market"], self.markets), name="market")
        base = self.compare_tickers(stocks, markets)
        pooled = base.set_index("market").copy()
        for name, label in self.SOURCES.items():
            subset = clean.loc[clean["subgroup"].isin(["ca_hai", label])]
            pooled[f"{name}_pct"] = subset.groupby("market")["range_pct"].median()
        pooled["chenh_nguon_dpt"] = pooled["mendeley_pct"] - pooled["hf_pct"]
        blocks = [base.assign(kich_ban="theo_ma", nguong_phien=0),
                  pooled.reset_index().assign(kich_ban="gop_phien", nguong_phien=0)]
        for cutoff in thresholds:
            eligible = stocks.loc[stocks["so_phien"].ge(cutoff)]
            blocks.append(self.compare_tickers(eligible, markets).assign(
                kich_ban="nguong_phien", nguong_phien=cutoff
            ))
        return pd.concat(blocks, ignore_index=True)

    def quarterly_catalogs(self, clean: pd.DataFrame) -> pd.DataFrame:
        """Tinh chenh lech truc tiep hai danh muc theo tung quy.

        Tham so:
            clean: DataFrame phien giao dich co cot date.

        Tra ve:
            DataFrame trung vi hai cap va co mau theo quy, san.

        Ngoai le:
            ProjectError: Ngay, phien hoac nhan khong hop le.
        """
        self.stocks(clean)
        validate_columns(clean, ["date"], "Catalog quarterly")
        dates = pd.to_datetime(clean["date"], format="ISO8601", errors="coerce")
        if dates.isna().any():
            raise ProjectError("Catalog quarterly: invalid date")
        ordered = pd.Index(order_markets(clean["market"], self.markets), name="market")
        blocks = []
        for quarter, part in clean.assign(quarter=dates.dt.to_period("Q").astype(str)).groupby(
            "quarter", sort=True
        ):
            blocks.append(self.compare_tickers(self.stocks(part), ordered).assign(quarter=quarter))
        return pd.concat(blocks, ignore_index=True)

    def leave_one_out_catalogs(self, clean: pd.DataFrame) -> pd.DataFrame:
        """Tinh lai chenh lech hai danh muc sau khi bo lan luot tung ma tren moi san.

        Tham so:
            clean: DataFrame phien giao dich da lam sach.

        Tra ve:
            DataFrame chenh lech goc, chenh lech moi va muc thay doi theo ma.

        Ngoai le:
            ProjectError: Nhan hoac bien do khong hop le.
        """
        stocks = self.stocks(clean)
        rows = []
        for market in order_markets(stocks["market"], self.markets):
            part = stocks.loc[stocks["market"].eq(market)]
            index = pd.Index([market], name="market")
            base = self.compare_tickers(part, index).iloc[0]["chenh_nguon_dpt"]
            for row in part.itertuples(index=False):
                remaining = part.loc[part["ticker"].ne(row.ticker)]
                after = self.compare_tickers(remaining, index).iloc[0]
                new = after["chenh_nguon_dpt"]
                comparable = pd.notna(base) and pd.notna(new)
                rows.append({"market": market, "ticker": row.ticker, "subgroup": row.subgroup,
                             "chenh_goc_dpt": base, "chenh_moi_dpt": new,
                             "thay_doi_dpt": new - base,
                             "so_ma_mendeley_sau": after["so_ma_mendeley"],
                             "so_ma_hf_sau": after["so_ma_hf"],
                             "giu_nguyen_dau": bool((base * new > 0) or (base == new == 0))
                             if comparable else pd.NA})
        return pd.DataFrame(rows)

    def write(self, clean: pd.DataFrame) -> dict[str, object]:
        """Ghi ba bang doi chieu va tra ve chi so tong hop cho JSON.

        Tham so:
            clean: DataFrame phien giao dich da lam sach.

        Tra ve:
            dict[str, object].

        Ngoai le:
            ProjectError: Khong the doi chieu hai danh muc tren mau da cho.
            OSError: Khong the truy cap tep hoac thu muc.
        """
        baseline, review, sensitivity = self.tables(clean)
        self.folder.mkdir(parents=True, exist_ok=True)
        baseline.to_csv(self.folder / "so_sanh_danh_muc.csv", index=False)
        review.to_csv(self.folder / "ma_can_ra_soat.csv", index=False)
        sensitivity.to_csv(self.folder / "do_nhay_danh_muc.csv", index=False)
        return self.result(baseline, review, sensitivity)

    @classmethod
    def result(
        cls, baseline: pd.DataFrame, review: pd.DataFrame, sensitivity: pd.DataFrame
    ) -> dict[str, object]:
        """Tong hop chi so mo ta tu ba bang doi chieu.

        Tham so:
            baseline: Bang so sanh truoc khi loai ma.
            review: Bang ma bat dong can ra soat.
            sensitivity: Bang so sanh truoc va sau.

        Tra ve:
            dict[str, object].

        Ngoai le:
            Khong co ngoai le rieng.
        """
        summary = cls.summary(baseline)
        summary["so_ma_bat_dong"] = len(review)
        summary["so_ma_chi_hugging_face"] = int(review["subgroup"].eq(cls.SOURCES["hf"]).sum())
        summary["so_ma_uu_tien_ra"] = int(review["uu_tien_ra"].sum())
        for row in sensitivity.itertuples(index=False):
            if pd.notna(row.hf_pct_sau):
                summary[f"hf_pct_sau_ra_{row.market.lower()}"] = row.hf_pct_sau
        return summary
