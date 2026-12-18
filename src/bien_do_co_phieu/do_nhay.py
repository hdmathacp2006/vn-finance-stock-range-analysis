"""Kiem tra do nhay cua chenh lech bien do theo mau va cach tinh."""

from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from .lop_co_so import ProjectError, order_markets, validate_columns

if TYPE_CHECKING:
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

    def __init__(self, analyzer: "RangeAnalyzer") -> None:
        """Nhan bo tinh de dung lai cung quy tac thong ke.

        Tham so:
            analyzer: Bo tinh trung vi hai cap va chenh lech.
        Tra ve:
            None.
        Ngoai le:
            Khong co.
        """
        self.analyzer = analyzer

    def sensitivity(self, df: pd.DataFrame) -> pd.DataFrame:
        """So sanh hieu nhom theo trung vi hai cap, gop phien va nguong so phien.

        Tham so:
            df: DataFrame dau vao.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Thieu nhom, sai nhan hoac bien do khong huu han.
        """
        self.analyzer.validate_classification(df)
        sessions = pd.DataFrame(df, copy=False)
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
