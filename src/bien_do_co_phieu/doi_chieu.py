"""Additional descriptive checks supporting sections 6 through 9 of the report."""

from pathlib import Path

import pandas as pd

from .lop_co_so import ProjectError


class ReportChecks:
    """Recompute the report's descriptive comparisons from the same clean rows.

    Tham so:
        settings: Market, quarter, excluded tickers and output directory.
    Tra ve:
        ReportChecks instance.
    Ngoai le:
        ProjectError: Invalid labels or output path.
    """

    def __init__(self, settings: dict) -> None:
        self.market = settings["san"]
        self.quarter = settings["quy"]
        if not self.market.isalnum() or not self.quarter.isalnum():
            raise ProjectError("Invalid market or quarter")
        self.excluded = settings["bo_dong_thoi"]
        self.folder = Path(settings["thu_muc"])
        if self.folder.parts[:1] != ("ket_qua",) or ".." in self.folder.parts:
            raise ProjectError("Invalid report output folder")

    @staticmethod
    def group_gap(groups: pd.Series) -> float:
        """Subtract the single-source value from the dual-source value.

        Tham so:
            groups: Values indexed by source group.
        Tra ve:
            Difference, or NaN if a group is missing.
        Ngoai le:
            None.
        """
        return groups.get("ca_hai", float("nan")) - groups.get("chi_mot", float("nan"))

    @staticmethod
    def compare_catalogs(clean: pd.DataFrame) -> pd.DataFrame:
        """Compare overlapping finance lists on the same eligible markets and dates.

        Tham so:
            clean: Validated sessions with one source subgroup per ticker.
        Tra ve:
            Counts, two median ranges and Mendeley minus Hugging Face in percentage points.
        Ngoai le:
            ProjectError: Missing columns, conflicting or unknown subgroup labels.
        """
        columns = ["market", "ticker", "subgroup", "range_pct"]
        if not set(columns).issubset(clean):
            raise ProjectError("Missing columns for catalog comparison")
        sources = {"mendeley": "chi_mendeley", "hf": "chi_hugging_face"}
        if not clean["subgroup"].isin(["ca_hai", *sources.values()]).all():
            raise ProjectError("Unknown source subgroup")
        stocks = clean.groupby(columns[:3], as_index=False)["range_pct"].median()
        if stocks.duplicated(["market", "ticker"]).any():
            raise ProjectError("Conflicting source subgroups for a ticker")
        result = stocks.groupby("market").size().rename("so_ma_hop").to_frame()
        for name, label in sources.items():
            selected = stocks.loc[stocks["subgroup"].isin(["ca_hai", label])]
            ranges = selected.groupby("market")["range_pct"]
            result[f"so_ma_{name}"] = ranges.size().reindex(result.index, fill_value=0)
            result[f"{name}_pct"] = ranges.median()
        result["so_ma_chung"] = result["so_ma_mendeley"] + result["so_ma_hf"] - result["so_ma_hop"]
        result["chenh_nguon_dpt"] = result["mendeley_pct"] - result["hf_pct"]
        return result.reset_index()

    def write(self, clean: pd.DataFrame, industries: dict) -> dict[str, float]:
        """Write audit tables from clean trading dates and the original industry labels.

        Tham so:
            clean: Validated sessions with ISO dates.
            industries: Mendeley labels keyed by normalized ticker.
        Tra ve:
            Signed catalog gaps by market where both lists have observations.
        Ngoai le:
            ProjectError: Invalid catalog labels or columns.
            OSError: A table cannot be written.
        """
        self.folder.mkdir(parents=True, exist_ok=True)
        comparison = self.compare_catalogs(clean)
        comparison.to_csv(self.folder / "so_sanh_danh_muc.csv", index=False)
        tickers = clean[["ticker", "subgroup"]].drop_duplicates()
        labels = tickers.assign(industry=tickers["ticker"].map(industries))
        counts = labels.groupby(["subgroup", "industry"], dropna=False).size()
        counts.rename("so_ma").reset_index().to_csv(
            self.folder / "phan_nhom_theo_nhan_mendeley.csv", index=False
        )
        sample = clean.loc[clean["market"] == self.market].copy()
        sample["quarter"] = pd.to_datetime(sample["date"]).dt.to_period("Q").astype(str)
        sample["zero"] = sample["range_pct"].eq(0)
        quarterly = sample.groupby(["quarter", "group", "ticker"], as_index=False).agg(
            median_pct=("range_pct", "median"),
            sessions=("ticker", "size"),
            zero_sessions=("zero", "sum"),
        )
        quarterly.loc[quarterly["quarter"] == self.quarter].to_csv(
            self.folder / f"{self.market.lower()}_{self.quarter.lower()}_theo_ma.csv",
            index=False,
        )
        n_periods = quarterly.groupby("ticker")["quarter"].transform("nunique")
        panel = quarterly.loc[n_periods == quarterly["quarter"].nunique()]
        panel.groupby(["quarter", "group"]).agg(
            tickers=("ticker", "size"), median_pct=("median_pct", "median")
        ).reset_index().to_csv(self.folder / "du_cac_quy.csv", index=False)
        per_stock = (
            sample.groupby(["group", "ticker"])
            .agg(
                sessions=("ticker", "size"),
                median_close=("close", "median"),
                median_pct=("range_pct", "median"),
            )
            .reset_index()
        )
        per_stock["excluded"] = per_stock["ticker"].isin(self.excluded)
        per_stock.to_csv(self.folder / "doi_chieu_theo_ma.csv", index=False)
        kept = per_stock.loc[~per_stock["excluded"]]
        by_stock = kept.groupby("group")["median_pct"].median()
        by_session = (
            sample.loc[sample["ticker"].isin(kept["ticker"])]
            .groupby("group")["range_pct"]
            .median()
        )
        pd.DataFrame(
            [
                {
                    "bo_ma": int(per_stock["excluded"].sum()),
                    "chenh_theo_ma": self.group_gap(by_stock),
                    "chenh_gop_phien": self.group_gap(by_session),
                }
            ]
        ).to_csv(self.folder / "bo_dong_thoi.csv", index=False)
        return {
            f"chenh_nguon_dpt_{row.market.lower()}": float(row.chenh_nguon_dpt)
            for row in comparison.itertuples()
            if pd.notna(row.chenh_nguon_dpt)
        }
