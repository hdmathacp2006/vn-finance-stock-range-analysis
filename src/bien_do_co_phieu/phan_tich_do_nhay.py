"""Sensitivity, quarterly trajectory, and leave-one-out checks."""
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from .lop_co_so import ProjectError

if TYPE_CHECKING:
    from .phan_tich_mo_ta import DescriptiveRangeAnalyzer

SENSITIVITY_COLS = [
    "phuong_phap",
    "market",
    "nhan_san",
    "so_ma_ca_hai",
    "so_ma_chi_mot",
    "so_phien_ca_hai",
    "so_phien_chi_mot",
    "trung_vi_ca_hai",
    "trung_vi_chi_mot",
    "chenh_dpt",
    "chenh_tuyet_doi_dpt",
]


def group_stats(sub: pd.DataFrame, key: str) -> tuple[float, int, int]:
    """Read the median, ticker count, and session count of one group.

    Tham so:
        sub: Summary DataFrame indexed by `group`.
        key: Group label to look up.
    Tra ve:
        Tuple `(median_pct, so_ma, so_phien)`; `(NaN, 0, 0)` if absent.
    Ngoai le:
        None.
    """
    if key not in sub.index:
        return np.nan, 0, 0
    row = sub.loc[key]
    return float(row["median_pct"]), int(row["so_ma"]), int(row["so_phien"])


def gap_fields(
    both: tuple[float, int, int],
    one: tuple[float, int, int],
    has_both: bool,
) -> dict[str, object]:
    """Combine two group statistics into counts, medians, and gaps.

    Tham so:
        both: Statistics tuple of the `ca_hai` group.
        one: Statistics tuple of the `chi_mot` group.
        has_both: Whether both groups are present.
    Tra ve:
        Dictionary of counts, medians, signed and absolute gaps.
    Ngoai le:
        None.
    """
    gap = both[0] - one[0] if has_both else np.nan
    return {
        "so_ma_ca_hai": both[1],
        "so_ma_chi_mot": one[1],
        "so_phien_ca_hai": both[2],
        "so_phien_chi_mot": one[2],
        "trung_vi_ca_hai": both[0],
        "trung_vi_chi_mot": one[0],
        "chenh_dpt": gap,
        "chenh_tuyet_doi_dpt": abs(gap) if has_both else np.nan,
    }


def build_signed_gap_row(
    analyzer: "DescriptiveRangeAnalyzer",
    market: str,
    sub: pd.DataFrame,
    keep_incomplete: bool = False,
    extra: dict[str, object] | None = None,
) -> dict[str, object] | None:
    """Build a signed gap dictionary from a group-indexed summary table.

    Tham so:
        analyzer: Base descriptive analyzer with labels and group keys.
        market: Exchange code string.
        sub: Summary DataFrame indexed by `group`.
        keep_incomplete: Keep rows missing one group as NaN.
        extra: Optional extra metadata fields inserted after label.
    Tra ve:
        Dictionary of group counts and signed gap, or None.
    Ngoai le:
        None.
    """
    key_b, key_o = analyzer.GROUP_BOTH, analyzer.GROUP_ONE
    has_both = key_b in sub.index and key_o in sub.index
    if not has_both and not keep_incomplete:
        return None
    row: dict[str, object] = {
        "market": market,
        "nhan_san": analyzer.market_labels.get(market, market),
    }
    if extra:
        row.update(extra)
    both, one = group_stats(sub, key_b), group_stats(sub, key_o)
    row.update(gap_fields(both, one, has_both))
    return row


def compute_pooled_session_summary(
    analyzer: "DescriptiveRangeAnalyzer", valid: pd.DataFrame
) -> pd.DataFrame:
    """Compute direct session-pooled medians by `(market, group)`.

    Tham so:
        analyzer: Base descriptive analyzer.
        valid: Validated session-level stock DataFrame.
    Tra ve:
        DataFrame of pooled session statistics per market and group.
    Ngoai le:
        ProjectError: If numeric statistics fail to compute.
    """
    rows: list[dict[str, object]] = []
    for (market, group), sub in valid.groupby(["market", "group"], sort=True):
        stats = analyzer.compute_descriptive_stats(sub["range_pct"])
        rows.append(
            {
                "market": market,
                "group": group,
                "so_ma": int(sub["ticker"].nunique()),
                "so_phien": int(len(sub)),
                **stats,
            }
        )
    return pd.DataFrame(rows)


def empty_gap_rows(
    analyzer: "DescriptiveRangeAnalyzer",
    markets: list[str],
    method_label: str,
) -> pd.DataFrame:
    """Create NaN placeholder gap rows for markets without data.

    Tham so:
        analyzer: Base descriptive analyzer with market labels.
        markets: List of market codes lacking data.
        method_label: Sensitivity method identifier string.
    Tra ve:
        DataFrame of placeholder rows filled with NaN gaps.
    Ngoai le:
        None.
    """
    rows = [
        {
            "phuong_phap": method_label,
            "market": m,
            "nhan_san": analyzer.market_labels.get(m, m),
            "so_ma_ca_hai": 0,
            "so_ma_chi_mot": 0,
            "so_phien_ca_hai": 0,
            "so_phien_chi_mot": 0,
            "trung_vi_ca_hai": np.nan,
            "trung_vi_chi_mot": np.nan,
            "chenh_dpt": np.nan,
            "chenh_tuyet_doi_dpt": np.nan,
        }
        for m in markets
    ]
    return pd.DataFrame(rows)


def evaluate_threshold_gap(
    analyzer: "DescriptiveRangeAnalyzer",
    valid: pd.DataFrame,
    counts: pd.Series,
    all_markets: list[str],
    min_sessions: int,
) -> pd.DataFrame:
    """Compute market gaps after filtering tickers by session count.

    Tham so:
        analyzer: Base descriptive analyzer.
        valid: Validated session-level stock DataFrame.
        counts: Per-ticker session counts aligned with `valid`.
        all_markets: Ordered list of all observed market codes.
        min_sessions: Minimum required session count per ticker.
    Tra ve:
        DataFrame of signed gaps for the filtered threshold slice.
    Ngoai le:
        ProjectError: If summary computation fails.
    """
    label = f"nguong_{min_sessions}_phien"
    filtered = valid.loc[counts >= min_sessions]
    if filtered.empty:
        return empty_gap_rows(analyzer, all_markets, label)
    part = analyzer.pivot_market_gaps(
        analyzer.summarize(filtered, ["market", "group"]),
        keep_incomplete=True,
    )
    present = set(part["market"]) if not part.empty else set()
    missing = [m for m in all_markets if m not in present]
    if missing:
        part = pd.concat(
            [part, empty_gap_rows(analyzer, missing, label)],
            ignore_index=True,
        )
    part["phuong_phap"] = label
    return part


def compute_sensitivity_comparison(
    analyzer: "DescriptiveRangeAnalyzer", df: pd.DataFrame
) -> pd.DataFrame:
    """Compare market gaps across weighting and session thresholds.

    Tham so:
        analyzer: Base descriptive analyzer.
        df: Cleaned session-level stock DataFrame.
    Tra ve:
        DataFrame comparing baseline, pooled, and filtered gaps.
    Ngoai le:
        ProjectError: If input data fails validation.
    """
    valid = analyzer.validate_frame(
        df, ["ticker", "market", "group", "range_pct"], "sensitivity"
    )
    frames = [
        analyzer.market_gaps(valid).assign(phuong_phap="bang_nhau"),
        analyzer.pivot_market_gaps(
            analyzer.pooled_session_summary(valid), keep_incomplete=True
        ).assign(phuong_phap="gop_phien"),
    ]
    counts = valid.groupby(["market", "ticker"])["range_pct"].transform(
        "count"
    )
    all_markets = analyzer.ordered_markets(valid["market"].unique())
    for min_sessions in analyzer.thresholds:
        frames.append(
            evaluate_threshold_gap(
                analyzer, valid, counts, all_markets, min_sessions
            )
        )
    return pd.concat(frames, ignore_index=True)[SENSITIVITY_COLS]


def parse_configured_dates(
    analyzer: "DescriptiveRangeAnalyzer",
    series: pd.Series,
    source_name: str,
) -> pd.Series:
    """Parse date strings using configured format with validation.

    Tham so:
        analyzer: Base descriptive analyzer holding date format config.
        series: Pandas Series of dates or date strings.
        source_name: Context label included in error messages.
    Tra ve:
        Parsed datetime Series.
    Ngoai le:
        ProjectError: If any non-null date fails parsing.
    """
    if pd.api.types.is_datetime64_any_dtype(series):
        dates = series
    else:
        fmt = analyzer.analysis_cfg["dinh_dang_ngay"]
        dates = pd.to_datetime(series, format=fmt, errors="coerce")
    if (
        bool(dates.isna().all())
        or bool((series.notna() & dates.isna()).any())
    ):
        raise ProjectError(
            f"{source_name}: invalid or unparseable date values"
        )
    return dates


def compute_quarterly_summary(
    analyzer: "DescriptiveRangeAnalyzer", df: pd.DataFrame
) -> pd.DataFrame:
    """Compute quarterly two-level medians and signed gaps by market.

    Tham so:
        analyzer: Base descriptive analyzer.
        df: Cleaned session-level stock DataFrame with `date`.
    Tra ve:
        DataFrame of quarterly group medians and gaps per market.
    Ngoai le:
        ProjectError: If required columns or dates are invalid.
    """
    cols = ["ticker", "date", "market", "group", "range_pct"]
    valid = analyzer.validate_frame(df, cols, "quarterly_summary")
    dates = parse_configured_dates(
        analyzer, valid["date"], "quarterly_summary"
    )
    valid["quarter"] = dates.dt.to_period("Q").astype(str)
    summary = analyzer.summarize(valid, ["market", "quarter", "group"])
    rows: list[dict[str, object]] = []
    for market in analyzer.ordered_markets(summary["market"].unique()):
        rows.extend(quarter_gap_rows(analyzer, summary, market))
    return pd.DataFrame(rows)


def quarter_gap_rows(
    analyzer: "DescriptiveRangeAnalyzer",
    summary: pd.DataFrame,
    market: str,
) -> list[dict[str, object]]:
    """Build the gap row of every quarter of one market.

    Tham so:
        analyzer: Base descriptive analyzer.
        summary: Summary table by market, quarter, and group.
        market: Exchange code string.
    Tra ve:
        List of gap row dictionaries, one per quarter.
    Ngoai le:
        None.
    """
    rows: list[dict[str, object]] = []
    mkt_df = summary[summary["market"] == market]
    for quarter in sorted(mkt_df["quarter"].unique()):
        sub = mkt_df[mkt_df["quarter"] == quarter].set_index("group")
        rec = analyzer.build_gap_row(
            market, sub, keep_incomplete=True, extra={"quarter": quarter}
        )
        if rec is not None:
            rows.append(rec)
    return rows


def gap_after_drop(
    rem: pd.DataFrame,
    base_gap: float,
    analyzer: "DescriptiveRangeAnalyzer",
) -> tuple[float, float, float, float, bool]:
    """Recompute the two-level gap on the remaining tickers.

    Tham so:
        rem: Per-ticker table without the omitted ticker.
        base_gap: Baseline signed gap prior to dropping any ticker.
        analyzer: Base descriptive analyzer providing group labels.
    Tra ve:
        Tuple `(med_both, med_one, new_gap, shift, same_sign)`.
    Ngoai le:
        None.
    """
    rem_both = rem.loc[rem["group"] == analyzer.GROUP_BOTH, "median_pct"]
    rem_one = rem.loc[rem["group"] == analyzer.GROUP_ONE, "median_pct"]
    if rem_both.empty or rem_one.empty:
        return np.nan, np.nan, np.nan, np.nan, False
    med_b = float(np.median(rem_both))
    med_o = float(np.median(rem_one))
    new_gap = med_b - med_o
    same_sign = bool(
        (new_gap * base_gap) > 0 or (new_gap == 0.0 and base_gap == 0.0)
    )
    return med_b, med_o, new_gap, new_gap - base_gap, same_sign


def evaluate_omitted_ticker(
    per_ticker: pd.DataFrame,
    idx: int,
    row: pd.Series,
    base_gap: float,
    analyzer: "DescriptiveRangeAnalyzer",
) -> dict[str, object]:
    """Compute the new gap and shift after dropping a single ticker.

    Tham so:
        per_ticker: Per-ticker summary table for the target market.
        idx: Row index of the ticker being omitted.
        row: Series corresponding to the omitted ticker row.
        base_gap: Baseline signed gap prior to dropping any ticker.
        analyzer: Base descriptive analyzer providing group labels.
    Tra ve:
        Dictionary recording leave-one-out metrics for the ticker.
    Ngoai le:
        None.
    """
    rem = per_ticker.drop(index=idx)
    med_b, med_o, new_gap, shift, same_sign = gap_after_drop(
        rem, base_gap, analyzer
    )
    return {
        "market": str(row["market"]),
        "ticker": str(row["ticker"]),
        "group": str(row["group"]),
        "so_phien": int(row["so_phien"]),
        "median_pct": float(row["median_pct"]),
        "chenh_goc_dpt": base_gap,
        "trung_vi_ca_hai_moi": med_b,
        "trung_vi_chi_mot_moi": med_o,
        "chenh_moi_dpt": new_gap,
        "thay_doi_dpt": shift,
        "giu_nguyen_dau": same_sign,
    }


def baseline_gap(
    per_ticker: pd.DataFrame,
    analyzer: "DescriptiveRangeAnalyzer",
    target: str,
) -> float:
    """Compute the two-level gap with every ticker present.

    Tham so:
        per_ticker: Per-ticker summary table for the target market.
        analyzer: Base descriptive analyzer providing group labels.
        target: Target market code used in error messages.
    Tra ve:
        Signed gap between the `ca_hai` and `chi_mot` medians.
    Ngoai le:
        ProjectError: If the market lacks one of the groups.
    """
    both = per_ticker.loc[
        per_ticker["group"] == analyzer.GROUP_BOTH, "median_pct"
    ]
    one = per_ticker.loc[
        per_ticker["group"] == analyzer.GROUP_ONE, "median_pct"
    ]
    if both.empty or one.empty:
        raise ProjectError(
            f"leave_one_out: market {target!r} lacks both groups"
        )
    return float(np.median(both)) - float(np.median(one))


def rank_by_shift(out: pd.DataFrame) -> pd.DataFrame:
    """Sort leave-one-out rows by descending absolute gap shift.

    Tham so:
        out: Leave-one-out table with `thay_doi_dpt` and `ticker`.
    Tra ve:
        Sorted DataFrame with a fresh integer index.
    Ngoai le:
        None.
    """
    out = out.assign(_abs_shift=out["thay_doi_dpt"].abs())
    return (
        out.sort_values(
            ["_abs_shift", "ticker"], ascending=[False, True],
            na_position="last",
        )
        .drop(columns=["_abs_shift"])
        .reset_index(drop=True)
    )


def compute_leave_one_out(
    analyzer: "DescriptiveRangeAnalyzer",
    df: pd.DataFrame,
    market: str | None = None,
) -> pd.DataFrame:
    """Assess sensitivity of a market gap when dropping each ticker.

    Tham so:
        analyzer: Base descriptive analyzer.
        df: Cleaned session-level stock DataFrame.
        market: Target market code; defaults to largest-gap market.
    Tra ve:
        DataFrame showing gap shift when each ticker is omitted.
    Ngoai le:
        ProjectError: If market is missing or lacks both groups.
    """
    valid = analyzer.validate_frame(
        df, ["ticker", "market", "group", "range_pct"], "leave_one_out"
    )
    target = market
    if target is None:
        target = analyzer.largest_gap_market(valid)
    sub = valid[valid["market"] == target]
    if sub.empty:
        raise ProjectError(
            f"leave_one_out: no rows found for market {target!r}"
        )
    per_ticker = analyzer.ticker_medians(sub, extra_cols=["market", "group"])
    base_gap = baseline_gap(per_ticker, analyzer, target)
    rows = [
        evaluate_omitted_ticker(per_ticker, idx, row, base_gap, analyzer)
        for idx, row in per_ticker.iterrows()
    ]
    return rank_by_shift(pd.DataFrame(rows))
