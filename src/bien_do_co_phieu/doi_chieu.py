"""Doi chieu hai danh muc tren cung mot bang trung vi theo ma."""

from typing import NamedTuple

import pandas as pd

from .do_nhay import RangeSensitivity
from .lop_co_so import ProjectError, order_markets, validate_columns
from .thong_ke import RangeAnalyzer


class CatalogTables(NamedTuple):
    """Giu ba bang cua mot lan doi chieu, khong gan vao doi tuong tinh.

    Tham so:
        baseline: So sanh hai danh muc.
        review: Ma bat dong khi co nhan nganh.
        sensitivity: Ket qua truoc va sau khi tach ma uu tien.
    Tra ve:
        Bo ba bang theo dung thu tu ban giao.
    Ngoai le:
        Khong co.
    """

    baseline: pd.DataFrame
    review: pd.DataFrame | None
    sensitivity: pd.DataFrame | None


class ReportChecks:
    """Xac dinh thanh vien, do chenh va ma uu tien cua hai danh muc.

    Tham so:
        analyzer: Bo tinh trung vi dung chung.
    Tra ve:
        Doi tuong doi chieu khong luu du lieu cua lan tinh truoc.
    Ngoai le:
        ProjectError: Bo tinh khong hop le.
    """

    SOURCES = {"mendeley": "chi_mendeley", "hf": "chi_hugging_face"}

    def __init__(self, analyzer: RangeAnalyzer) -> None:
        """Nhan bo tinh hai cap.

        Tham so:
            analyzer: Bo tinh co thu tu san, nguong va nhan uu tien.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: Sai kieu bo tinh.
        """
        if not isinstance(analyzer, RangeAnalyzer):
            raise ProjectError("ReportChecks: invalid analyzer")
        self.analyzer = analyzer
        self.priority = analyzer.priority

    @staticmethod
    def labels(clean: pd.DataFrame) -> pd.DataFrame | None:
        """Giu mot cap nhan nganh duy nhat cho moi ma.

        Tham so:
            clean: Bang phien co ca hai cot nhan hoac khong co cot nao.
        Tra ve:
            Bang nhan theo ma hoac None neu khong co hai cot bo sung.
        Ngoai le:
            ProjectError: Thieu mot cot, nhan rong hoac mau thuan.
        """
        if not {"industry", "sector"}.intersection(clean):
            return None
        columns = ["ticker", "industry", "sector"]
        validate_columns(clean, columns, "Catalog labels")
        metadata = clean[columns].drop_duplicates()
        if metadata.isna().any().any() or any(
            metadata[col].astype(str).str.strip().eq("").any() for col in columns
        ):
            raise ProjectError("Catalog labels: missing label values")
        if metadata["ticker"].duplicated().any():
            raise ProjectError("Catalog: conflicting source labels for a ticker")
        return metadata

    def stocks(self, clean: pd.DataFrame) -> pd.DataFrame:
        """Tinh mot dong cho moi ma va kiem tra tinh duy nhat tren toan ky.

        Tham so:
            clean: Bang phien co market, ticker, subgroup va range_pct.
        Tra ve:
            Market, ticker, subgroup, range_pct (trung vi), so_phien va nhan neu co.
        Ngoai le:
            ProjectError: Ma thuoc nhieu san, nhieu nhom hoac co nhan mau thuan.
        """
        medians = self.analyzer.per_ticker(clean, ["market", "subgroup"])
        if not medians["subgroup"].isin(["ca_hai", *self.SOURCES.values()]).all():
            raise ProjectError("Unknown source subgroup")
        if medians["ticker"].duplicated().any():
            raise ProjectError("Conflicting source subgroups or markets for a ticker")
        stocks = medians.rename(columns={"median_pct": "range_pct"})[
            ["market", "ticker", "subgroup", "range_pct", "so_phien"]
        ].sort_values(["market", "ticker"]).reset_index(drop=True)
        metadata = self.labels(clean)
        if metadata is not None:
            stocks = stocks.merge(metadata, on="ticker", validate="one_to_one")
        return stocks

    @classmethod
    def members(cls, frame: pd.DataFrame, source: str) -> pd.DataFrame:
        """Chon phan chung va phan rieng cua mot danh muc.

        Tham so:
            frame: Bang ma hoac bang phien.
            source: Ten danh muc trong SOURCES.
        Tra ve:
            Cac dong thuoc danh muc.
        Ngoai le:
            ProjectError: Ten danh muc sai.
        """
        if source not in cls.SOURCES:
            raise ProjectError("Unknown catalog")
        return frame.loc[frame["subgroup"].isin(["ca_hai", cls.SOURCES[source]])]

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
        for name in cls.SOURCES:
            selected = cls.members(stocks, name)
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

    def compare_catalogs(
        self, clean: pd.DataFrame, markets: list[str] | None = None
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
        stocks = self.stocks(clean)
        ordered = order_markets(stocks["market"], markets or self.analyzer.markets)
        return self.compare_tickers(stocks, pd.Index(ordered, name="market"))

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

    def answer(self, data: pd.DataFrame | CatalogTables) -> dict[str, object]:
        """Rut chi so tu cac bang da tinh hoac tu bang phien cua API.

        Tham so:
            data: Ba bang doi chieu hoac bang phien sach.
        Tra ve:
            Chi so co the ghi vao JSON.
        Ngoai le:
            ProjectError: Du lieu hoac cap bang khong day du.
        """
        tables = data if isinstance(data, CatalogTables) else self.tables(data)
        if tables.review is None and tables.sensitivity is None:
            return self.summary(tables.baseline)
        if tables.review is None or tables.sensitivity is None:
            raise ProjectError("Incomplete catalog tables")
        return self.result(*tables)

    def tables(
        self, clean: pd.DataFrame, *, stocks: pd.DataFrame | None = None
    ) -> CatalogTables:
        """Lap ba bang doi chieu tren cung mau ma.

        Tham so:
            clean: Bang phien.
            stocks: Bang cua stocks(clean) da tinh cho chinh dau vao nay.
        Tra ve:
            Baseline, danh sach ra soat va bang truoc/sau. Hai bang sau can nhan.
        Ngoai le:
            ProjectError: Nhan, nhom hoac san mau thuan.
        """
        if stocks is None:
            stocks = self.stocks(clean)
        ordered = order_markets(stocks["market"], self.analyzer.markets)
        markets = pd.Index(ordered, name="market")
        baseline = self.compare_tickers(stocks, markets)
        if "industry" not in stocks:
            return CatalogTables(baseline, None, None)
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
        selected = stocks.loc[~stocks["ticker"].isin(review.loc[review["uu_tien_ra"], "ticker"])]
        after = self.compare_tickers(selected, markets)
        sensitivity = baseline.merge(
            after, on="market", suffixes=("_truoc", "_sau"), validate="one_to_one"
        )
        return CatalogTables(baseline, review, sensitivity)

    def weighting_sensitivity(
        self, clean: pd.DataFrame, thresholds: list[int] | None = None, *,
        stocks: pd.DataFrame | None = None, baseline: pd.DataFrame | None = None,
    ) -> pd.DataFrame:
        """So sanh hai danh muc theo trong so deu, gop phien va nguong so phien.

        Tham so:
            clean: DataFrame phien giao dich.
            thresholds: Nguong so phien, mac dinh tu YAML.
            stocks: Bang cap ma dung chung.
            baseline: Bang so sanh goc cua cung dau vao.

        Tra ve:
            Ket qua, co mau va cac ma bi loai theo nguong tren tung san.

        Ngoai le:
            ProjectError: Du lieu hoac nhom con khong hop le.
        """
        if stocks is None:
            stocks = self.stocks(clean)
        if baseline is None:
            ordered = order_markets(stocks["market"], self.analyzer.markets)
            baseline = self.compare_tickers(stocks, pd.Index(ordered, name="market"))
        markets = pd.Index(baseline["market"], name="market")
        pooled = baseline.set_index("market").copy()
        for name in self.SOURCES:
            subset = self.members(clean, name)
            pooled[f"{name}_pct"] = subset.groupby("market")["range_pct"].median()
        pooled["chenh_nguon_dpt"] = pooled["mendeley_pct"] - pooled["hf_pct"]
        blocks = [
            baseline.assign(kich_ban="theo_ma", nguong_phien=0, ma_bi_loai=""),
            pooled.reset_index().assign(kich_ban="gop_phien", nguong_phien=0, ma_bi_loai=""),
        ]
        cutoffs = self.analyzer.thresholds if thresholds is None else thresholds
        for cutoff in cutoffs:
            eligible = stocks["so_phien"].ge(cutoff)
            excluded = (
                stocks.loc[~eligible].sort_values("ticker")
                .groupby("market")["ticker"].agg(", ".join)
            )
            comparison = self.compare_tickers(stocks.loc[eligible], markets)
            blocks.append(comparison.assign(
                kich_ban="nguong_phien", nguong_phien=cutoff,
                ma_bi_loai=[excluded.get(market, "") for market in comparison["market"]],
            ))
        return pd.concat(blocks, ignore_index=True)

    def quarterly_catalogs(self, clean: pd.DataFrame) -> pd.DataFrame:
        """Chuyen tiep cach goi cu sang RangeSensitivity.

        Tham so:
            clean: Bang phien.
        Tra ve:
            Bang theo quy.
        Ngoai le:
            ProjectError: Ngay hoac nhan sai.
        """
        return RangeSensitivity(self.analyzer, self).quarterly_catalogs(clean)

    def leave_one_out_catalogs(self, clean: pd.DataFrame) -> pd.DataFrame:
        """Chuyen tiep cach goi cu sang RangeSensitivity.

        Tham so:
            clean: Bang phien.
        Tra ve:
            Bang bo tung ma.
        Ngoai le:
            ProjectError: Nhan sai.
        """
        stocks = self.stocks(clean)
        baseline = self.tables(clean, stocks=stocks).baseline
        return RangeSensitivity(self.analyzer, self).leave_one_out_catalogs(stocks, baseline)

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
            summary[f"hf_pct_sau_ra_{row.market.lower()}"] = (
                row.hf_pct_sau if pd.notna(row.hf_pct_sau) else "khong_du_du_lieu"
            )
        return summary
