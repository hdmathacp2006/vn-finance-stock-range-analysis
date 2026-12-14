"""Additional descriptive checks supporting sections 6 through 9 of the report."""

from pathlib import Path

import pandas as pd

from .lop_co_so import ProjectError


class ReportChecks:
    """Recompute the report's post-hoc comparisons from the same clean rows.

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

    def write(self, clean: pd.DataFrame, industries: dict) -> None:
        """Write audit tables from clean trading dates and the original industry labels.

        Tham so:
            clean: Validated sessions with ISO dates.
            industries: Mendeley labels keyed by normalized ticker.
        Tra ve:
            None.
        Ngoai le:
            OSError: A table cannot be written.
        """
        self.folder.mkdir(parents=True, exist_ok=True)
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
