"""Compare finance classifications and identify stock labels to review."""

from pathlib import Path

import pandas as pd

from .lop_co_so import ProjectError, validate_columns
from .thong_ke import RangeAnalyzer


class ReportChecks:
    """Build catalog comparisons from one median per ticker.

    Tham so:
        settings: Priority labels and output directory.
    Tra ve:
        ReportChecks instance.
    Ngoai le:
        ProjectError: If the output directory is invalid.
    """

    SOURCES = {"mendeley": "chi_mendeley", "hf": "chi_hugging_face"}

    def __init__(self, settings: dict) -> None:
        self.priority = settings["nhan_uu_tien"]
        self.folder = Path(settings["thu_muc"])
        if self.folder.parts[:1] != ("ket_qua",) or ".." in self.folder.parts:
            raise ProjectError("Invalid report output folder")

    @classmethod
    def stocks(cls, clean: pd.DataFrame) -> pd.DataFrame:
        """Summarize clean sessions and verify one classification per ticker.

        Tham so:
            clean: Clean trading sessions.
        Tra ve:
            One median and session count per ticker.
        Ngoai le:
            ProjectError: Invalid sessions or conflicting classifications.
        """
        keys = ["market", "ticker", "subgroup"]
        RangeAnalyzer.validate_ranges(clean, keys)
        if not clean["subgroup"].isin(["ca_hai", *cls.SOURCES.values()]).all():
            raise ProjectError("Unknown source subgroup")
        stocks = clean.groupby(keys, as_index=False).agg(
            range_pct=("range_pct", "median"), so_phien=("range_pct", "size")
        )
        if stocks.duplicated("ticker").any():
            raise ProjectError("Conflicting source subgroups or markets for a ticker")
        return stocks

    @classmethod
    def compare_tickers(cls, stocks: pd.DataFrame, markets: pd.Index) -> pd.DataFrame:
        """Compare source-specific selections using precomputed ticker medians.

        Tham so:
            stocks: One row per ticker.
            markets: Markets to retain even after exclusions.
        Tra ve:
            Counts, median ranges and signed gaps by market.
        Ngoai le:
            None.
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
    def compare_catalogs(cls, clean: pd.DataFrame) -> pd.DataFrame:
        """Compare the two overlapping finance selections.

        Tham so:
            clean: Validated sessions with one classification per ticker.
        Tra ve:
            Market comparisons with counts and signed differences.
        Ngoai le:
            ProjectError: Invalid sessions or conflicting classifications.
        """
        stocks = cls.stocks(clean)
        markets = pd.Index(sorted(stocks["market"].unique()), name="market")
        return cls.compare_tickers(stocks, markets)

    @staticmethod
    def summary(comparison: pd.DataFrame) -> dict[str, object]:
        """Convert market comparisons into scalar summary fields.

        Tham so:
            comparison: Market comparison table.
        Tra ve:
            Median ranges, counts and signed differences by market.
        Ngoai le:
            None.
        """
        summary: dict[str, object] = {}
        for row in comparison.to_dict("records"):
            market = row.pop("market").lower()
            for key, value in row.items():
                summary[f"{key}_{market}"] = value if pd.notna(value) else "khong_du_du_lieu"
        return summary

    def answer(self, clean: pd.DataFrame) -> dict[str, object]:
        """Answer the source comparison for the supplied sessions.

        Tham so:
            clean: Validated trading sessions.
        Tra ve:
            Market summaries.
        Ngoai le:
            ProjectError: Invalid sessions.
        """
        if not {"industry", "sector"}.issubset(clean):
            return self.summary(self.compare_catalogs(clean))
        return self.result(*self.tables(clean))

    def tables(self, clean: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Identify disagreements and recompute medians without priority tickers.

        Tham so:
            clean: Clean sessions retaining both source labels.
        Tra ve:
            Baseline, review candidates and sensitivity tables.
        Ngoai le:
            ProjectError: Missing or conflicting labels.
        """
        labels = ["ticker", "industry", "sector"]
        validate_columns(clean, labels, "Catalog labels")
        stocks = self.stocks(clean)
        metadata = clean[labels].drop_duplicates()
        if metadata["ticker"].duplicated().any():
            raise ProjectError("Conflicting source labels for a ticker")
        stocks = stocks.merge(metadata, on="ticker", validate="one_to_one")
        markets = pd.Index(sorted(stocks["market"].unique()), name="market")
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

    def write(self, clean: pd.DataFrame) -> dict[str, object]:
        """Write the three tables and return the key numbers for JSON.

        Tham so:
            clean: Clean sessions with both labels.
        Tra ve:
            Market summaries and review counts.
        Ngoai le:
            ProjectError: Invalid input.
            OSError: A table cannot be written.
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
        """Return descriptive numbers from the three report tables.

        Tham so:
            baseline: Catalog medians and counts.
            review: Tickers with disagreement and review priority.
            sensitivity: Results before and after excluding the review cohort.
        Tra ve:
            Scalar results suitable for JSON.
        Ngoai le:
            None.
        """
        summary = cls.summary(baseline)
        summary["so_ma_bat_dong"] = len(review)
        summary["so_ma_chi_hugging_face"] = int(review["subgroup"].eq(cls.SOURCES["hf"]).sum())
        summary["so_ma_uu_tien_ra"] = int(review["uu_tien_ra"].sum())
        for row in sensitivity.itertuples(index=False):
            if pd.notna(row.hf_pct_sau):
                summary[f"hf_pct_sau_ra_{row.market.lower()}"] = row.hf_pct_sau
        return summary
