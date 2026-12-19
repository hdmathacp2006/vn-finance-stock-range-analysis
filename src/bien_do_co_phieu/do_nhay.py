"""Kiem tra do nhay cua chenh lech bien do theo mau va cach tinh."""

from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from .lop_co_so import ProjectError, order_markets, validate_columns

if TYPE_CHECKING:
    from .doi_chieu import ReportChecks
    from .thong_ke import RangeAnalyzer

MARKET_GROUP = ["market", "group"]
FINANCE_GROUPS = ["ca_hai", "chi_mot"]


class RangeSensitivity:
    """So sanh do on dinh cua ket qua theo cach tinh, quy va thanh phan mau.

    Tham so:
        analyzer: Bo tinh trung vi hai cap va chenh lech giua cac nhom.
    Tra ve:
        Doi tuong RangeSensitivity.
    Ngoai le:
        Khong co.
    """

    def __init__(
        self, analyzer: "RangeAnalyzer", checks: "ReportChecks | None" = None
    ) -> None:
        """Nhan bo tinh de dung lai cung quy tac thong ke.

        Tham so:
            analyzer: Bo tinh trung vi hai cap va chenh lech.
            checks: Bo doi chieu dung chung khi so sanh hai danh muc.
        Tra ve:
            None.
        Ngoai le:
            Khong co.
        """
        self.analyzer = analyzer
        self.checks = checks

    def sensitivity(
        self, df: pd.DataFrame, tickers: pd.DataFrame | None = None
    ) -> pd.DataFrame:
        """So sanh hieu nhom theo trung vi hai cap, gop phien va nguong so phien.

        Tham so:
            df: DataFrame dau vao.
            tickers: Bang cap ma da kiem tra, neu da tinh.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Thieu nhom, sai nhan hoac bien do khong huu han.
        """
        sessions = pd.DataFrame(df, copy=False)
        if tickers is None:
            self.analyzer.validate_classification(df)
            tickers = self.analyzer.per_ticker(sessions, MARKET_GROUP)
        if not tickers["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("Analysis input: invalid group label")
        base = self.analyzer.differences(self.analyzer.summarize_tickers(tickers, MARKET_GROUP))
        groups = sessions.groupby(MARKET_GROUP, observed=True, as_index=False)
        pooled = groups.agg(median_pct=("range_pct", "median"))
        scenarios = [
            base.assign(kich_ban="theo_ma", nguong_phien=0),
            self.analyzer.differences(pooled).assign(
                kich_ban="gop_phien", nguong_phien=0
            ),
        ]
        for cutoff in self.analyzer.thresholds:
            eligible = tickers.loc[tickers["so_phien"].ge(cutoff)]
            levels = self.analyzer.summarize_tickers(eligible, MARKET_GROUP)
            gaps = self.analyzer.differences(levels).set_index("market")
            gaps = gaps.reindex(base["market"]).reset_index()
            scenarios.append(
                gaps.assign(kich_ban="nguong_phien", nguong_phien=cutoff)
            )
        return pd.concat(scenarios, ignore_index=True)

    def quarterly_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tinh trung vi hai cap va chenh lech co dau theo tung quy.

        Tham so:
            df: DataFrame phien giao dich da lam sach co cot `date`.

        Tra ve:
            DataFrame gom trung vi hai nhom va chenh lech co dau theo quy.

        Ngoai le:
            ProjectError: Khi cot `date` hoac cac cot bat buoc khong hop le.
        """
        self.analyzer.validate_classification(df)
        sessions = pd.DataFrame(df, copy=False)
        self.analyzer.validate_ranges(sessions, ["date", "market", "group", "ticker"])
        if not sessions["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("Analysis input: invalid group label")
        dates = pd.to_datetime(
            sessions["date"], format="ISO8601", errors="coerce"
        )
        if bool(dates.isna().any()):
            raise ProjectError("quarterly_summary: invalid date values")
        with_q = sessions.assign(
            quarter=dates.dt.to_period("Q").astype(str)
        )
        levels = self.analyzer.summarize(with_q, ["quarter", "market", "group"])
        labels = self.analyzer.market_labels
        rows: list[dict[str, object]] = []
        for quarter in sorted(levels["quarter"].unique()):
            q_df = levels[levels["quarter"] == quarter]
            for market in order_markets(q_df["market"], self.analyzer.markets):
                sub = q_df[q_df["market"] == market].set_index("group")
                has_b = "ca_hai" in sub.index
                has_o = "chi_mot" in sub.index
                b_med = (
                    float(sub.loc["ca_hai", "median_pct"])
                    if has_b
                    else np.nan
                )
                o_med = (
                    float(sub.loc["chi_mot", "median_pct"])
                    if has_o
                    else np.nan
                )
                rows.append(
                    {
                        "quarter": quarter,
                        "market": market,
                        "nhan_san": labels.get(market, market),
                        "ca_hai": b_med,
                        "chi_mot": o_med,
                        "chenh_dpt": b_med - o_med,
                        "so_ma_ca_hai": (
                            int(sub.loc["ca_hai", "so_ma"]) if has_b else 0
                        ),
                        "so_ma_chi_mot": (
                            int(sub.loc["chi_mot", "so_ma"]) if has_o else 0
                        ),
                    }
                )
        return pd.DataFrame(rows)

    def leave_one_out(
        self, df: pd.DataFrame, market: str | None = None
    ) -> pd.DataFrame:
        """Danh gia do on dinh cua chenh lech khi bo lan luot tung ma co phieu.

        Tham so:
            df: DataFrame phien giao dich da lam sach.
            market: Ma san muc tieu tuy chon; mac dinh lay san chenh lech lon nhat.

        Tra ve:
            DataFrame the hien chenh lech moi va muc thay doi khi bo tung ma.

        Ngoai le:
            ProjectError: Khi san muc tieu thieu mot trong hai nhom so sanh.
        """
        sessions = pd.DataFrame(df, copy=False)
        if market is not None:
            validate_columns(sessions, ["market"], "leave_one_out")
        target = market if market is not None else self.analyzer.largest_gap_market(df)
        sub_df = sessions[sessions["market"] == target]
        if sub_df.empty:
            raise ProjectError(
                f"leave_one_out: no rows for market {target!r}"
            )
        base_gaps = self.analyzer.differences(self.analyzer.group_levels(sub_df)).dropna(
            subset=["chenh_dpt"]
        )
        if base_gaps.empty:
            raise ProjectError(
                f"leave_one_out: market {target!r} lacks both groups"
            )
        base_gap = float(base_gaps["chenh_dpt"].iloc[0])
        tickers = self.analyzer.per_ticker(sub_df, MARKET_GROUP)
        return self.leave_one_out_tickers(tickers, base_gap)

    def leave_one_out_tickers(self, tickers: pd.DataFrame, base_gap: float) -> pd.DataFrame:
        """Bo tung ma cua mot san tren bang da tong hop.

        Tham so:
            tickers: Trung vi cac ma tren san du hai nhom.
            base_gap: Hieu hai nhom truoc khi bo ma.
        Tra ve:
            Bang anh huong tung ma.
        Ngoai le:
            ProjectError: Nhom khong hop le.
        """
        rows = [
            self.leave_one_out_row(tickers, base_gap, row)
            for _, row in tickers.iterrows()
        ]
        out = pd.DataFrame(rows)
        out["_abs"] = out["thay_doi_dpt"].abs()
        out = out.sort_values(
            ["_abs", "ticker"], ascending=[False, True], na_position="last"
        )
        return out.drop(columns=["_abs"]).reset_index(drop=True)

    def leave_one_out_row(
        self,
        tickers: pd.DataFrame,
        base_gap: float,
        ticker_row: pd.Series,
    ) -> dict[str, object]:
        """Tinh mot dong ket qua phan tich do nhay leave-one-out cho mot ma.

        Tham so:
            tickers: Bang trung vi va so phien cua tung ma tren san.
            base_gap: Chenh lech co dau goc cua `market`.
            ticker_row: Dong thong ke tong hop cua mot ma can bo qua.

        Tra ve:
            Dict mo ta su thay doi chenh lech khi bo ma co phieu nay.

        Ngoai le:
            Khong co (None).
        """
        ticker = str(ticker_row["ticker"])
        market = str(ticker_row["market"])
        label = self.analyzer.market_labels.get(market, market)
        remain = tickers[tickers["ticker"] != ticker]
        new_gap = np.nan
        shift = np.nan
        same_sign = False
        if not remain.empty:
            levels = self.analyzer.summarize_tickers(remain, MARKET_GROUP)
            if set(FINANCE_GROUPS).issubset(levels["group"]):
                new_gap = float(self.analyzer.differences(levels)["chenh_dpt"].iloc[0])
                shift = new_gap - base_gap
                same_sign = (new_gap * base_gap > 0) or (
                    new_gap == 0.0 and base_gap == 0.0
                )
        return {
            "market": market,
            "nhan_san": label,
            "ticker": ticker,
            "group": str(ticker_row["group"]),
            "median_ma_pct": float(ticker_row["median_pct"]),
            "so_phien": int(ticker_row["so_phien"]),
            "chenh_goc_dpt": base_gap,
            "chenh_moi_dpt": new_gap,
            "thay_doi_dpt": shift,
            "giu_nguyen_dau": bool(same_sign),
        }

    def quarterly_catalogs(
        self, clean: pd.DataFrame, stocks: pd.DataFrame | None = None
    ) -> pd.DataFrame:
        """Tinh chenh lech truc tiep hai danh muc theo tung quy.

        Tham so:
            clean: DataFrame phien giao dich co cot date.
            stocks: Bang ma da kiem tra tren toan ky.

        Tra ve:
            DataFrame trung vi hai cap va co mau theo quy, san.

        Ngoai le:
            ProjectError: Ngay, phien hoac nhan khong hop le.
        """
        checks = self.checks
        if checks is None:
            raise ProjectError("Catalog quarterly: missing ReportChecks")
        if stocks is None:
            stocks = checks.stocks(clean)
        validate_columns(clean, ["date"], "Catalog quarterly")
        dates = pd.to_datetime(clean["date"], format="ISO8601", errors="coerce")
        if dates.isna().any():
            raise ProjectError("Catalog quarterly: invalid date")
        ordered = pd.Index(
            order_markets(stocks["market"], self.analyzer.markets), name="market"
        )
        by_quarter = self.analyzer.per_ticker(
            clean.assign(quarter=dates.dt.to_period("Q").astype(str)),
            ["quarter", "market", "subgroup"],
        ).rename(columns={"median_pct": "range_pct"})
        blocks = []
        for quarter, part in by_quarter.groupby("quarter", sort=True):
            blocks.append(checks.compare_tickers(part, ordered).assign(quarter=quarter))
        return pd.concat(blocks, ignore_index=True)

    def leave_one_out_catalogs(
        self, stocks: pd.DataFrame, baseline: pd.DataFrame
    ) -> pd.DataFrame:
        """Bo tung ma va so voi hieu goc da tinh.

        Tham so:
            stocks: Bang cap ma cua ReportChecks.
            baseline: Bang so sanh goc tren cung mau.
        Tra ve:
            Hieu goc, hieu moi va co mau sau khi bo ma.
        Ngoai le:
            ProjectError: Thieu bo doi chieu.
        """
        checks = self.checks
        if checks is None:
            raise ProjectError("Catalog leave one out: missing ReportChecks")
        rows = []
        for market, base in baseline.set_index("market")["chenh_nguon_dpt"].items():
            part = stocks.loc[stocks["market"].eq(market)]
            index = pd.Index([market], name="market")
            for row in part.itertuples(index=False):
                remaining = part.loc[part["ticker"].ne(row.ticker)]
                after = checks.compare_tickers(remaining, index).iloc[0]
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
