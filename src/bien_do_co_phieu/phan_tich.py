"""Two-level range analysis, sensitivity, quarterly, and LOO checks."""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression, Ridge
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .cau_hinh import load_config
from .lop_co_so import ProjectError, order_markets, validate_columns

MARKET_GROUP = ["market", "group"]
FINANCE_GROUPS = ["ca_hai", "chi_mot"]
RESERVED_COLS = frozenset(
    {
        "ticker",
        "range_pct",
        "median_pct",
        "so_phien",
        "so_ma",
        "q1_pct",
        "q3_pct",
    }
)


class RangeAnalyzer:
    """Compute descriptive range stats, gaps, and sensitivity tables.

    Tham so:
        config: Analysis rules, market order and thresholds.
    Tra ve:
        RangeAnalyzer instance.
    Ngoai le:
        KeyError: Missing analysis setting.
    """

    def __init__(self, config: dict) -> None:
        """Store validated analysis settings and random seed.

        Tham so:
            config: Validated configuration mapping with `phan_tich`.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `phan_tich` or `seed` is invalid.
        """
        if not isinstance(config, dict) or "phan_tich" not in config:
            raise ProjectError("RangeAnalyzer: missing 'phan_tich' config")
        raw_seed = config.get("seed", 20262)
        if isinstance(raw_seed, bool) or not isinstance(raw_seed, int):
            raise ProjectError("RangeAnalyzer: invalid 'seed' in config")
        self.config = config
        self.settings = config["phan_tich"]
        self.seed = int(raw_seed)

    @classmethod
    def from_config_path(
        cls, config_path: str | Path = "cau_hinh.yaml"
    ) -> "RangeAnalyzer":
        """Create a RangeAnalyzer instance from a YAML config file.

        Tham so:
            config_path: Relative path to the YAML configuration file.
        Tra ve:
            Initialized RangeAnalyzer instance.
        Ngoai le:
            ProjectError: If the configuration file is invalid.
        """
        return cls(load_config(config_path))

    @property
    def markets(self) -> list[str]:
        """Return a defensive copy of configured exchange codes.

        Tham so:
            None.
        Tra ve:
            Ordered list of market code strings.
        Ngoai le:
            None.
        """
        return list(self.settings["thi_truong"])

    @property
    def thresholds(self) -> list[int]:
        """Return a defensive copy of minimum session thresholds.

        Tham so:
            None.
        Tra ve:
            List of positive integer session cutoffs.
        Ngoai le:
            None.
        """
        return list(self.settings["nguong_phien"])

    @property
    def market_labels(self) -> dict[str, str]:
        """Return a defensive copy of exchange display labels.

        Tham so:
            None.
        Tra ve:
            Dictionary mapping market codes to display labels.
        Ngoai le:
            None.
        """
        return dict(self.settings["nhan_thi_truong"])

    def __repr__(self) -> str:
        """Return an unambiguous string representation."""
        return (
            f"{type(self).__name__}(markets={self.markets!r}, "
            f"thresholds={self.thresholds!r})"
        )

    def __eq__(self, other: object) -> bool:
        """Compare two analyzers by settings and seed."""
        if not isinstance(other, RangeAnalyzer):
            return NotImplemented
        return self.settings == other.settings and self.seed == other.seed

    @staticmethod
    def validate_ranges(df: pd.DataFrame, grouping: list[str]) -> None:
        """Validate grouping columns and finite non-negative ranges.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            grouping: Grouping column names required for aggregation.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If schema, missing values, or range fail.
        """
        required = [*grouping, "range_pct"]
        validate_columns(df, required, "Analysis input")
        missing = df[required].isna().any()
        if missing.any():
            cols = missing.index[missing].tolist()
            raise ProjectError(f"Analysis input: missing values in {cols}")
        blank_cols = [
            col
            for col in grouping
            if (
                pd.api.types.is_string_dtype(df[col])
                or df[col].dtype == object
            )
            and bool(df[col].astype(str).str.strip().eq("").any())
        ]
        if blank_cols:
            raise ProjectError(
                f"Analysis input: missing values in {blank_cols}"
            )
        ranges = df["range_pct"]
        if (
            not pd.api.types.is_numeric_dtype(ranges)
            or pd.api.types.is_bool_dtype(ranges)
            or pd.api.types.is_complex_dtype(ranges)
            or not (np.isfinite(ranges) & ranges.ge(0)).all()
        ):
            raise ProjectError("Analysis input: invalid range_pct")

    def per_ticker(self, df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        """Compute level-1 session median and count per ticker.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            by: Unique grouping columns excluding reserved names.
        Tra ve:
            DataFrame with group keys, `ticker`, `median_pct`,
            and `so_phien`.
        Ngoai le:
            ProjectError: If grouping columns or ranges are invalid.
        """
        if (
            not isinstance(by, list)
            or not by
            or any(not isinstance(col, str) or not col.strip() for col in by)
            or len(set(by)) != len(by)
            or RESERVED_COLS.intersection(by)
        ):
            raise ProjectError("Analysis input: invalid grouping columns")
        keys = [*by, "ticker"]
        # Avoid copying df.attrs metadata during groupby aggregation.
        sessions = pd.DataFrame(df, copy=False)
        self.validate_ranges(sessions, keys)
        return sessions.groupby(keys, as_index=False, observed=True).agg(
            median_pct=("range_pct", "median"),
            so_phien=("range_pct", "size"),
        )

    @staticmethod
    def summarize_tickers(
        tickers: pd.DataFrame, by: list[str]
    ) -> pd.DataFrame:
        """Aggregate equal-weight group medians and quartiles.

        Tham so:
            tickers: Per-ticker summary table from `per_ticker`.
            by: Grouping columns retained in the output table.
        Tra ve:
            Table with `so_ma`, `so_phien`, `median_pct`, `q1_pct`,
            and `q3_pct`.
        Ngoai le:
            None.
        """
        groups = tickers.groupby(by, as_index=False, observed=True)
        return groups.agg(
            so_ma=("ticker", "size"),
            so_phien=("so_phien", "sum"),
            median_pct=("median_pct", "median"),
            q1_pct=("median_pct", lambda values: values.quantile(0.25)),
            q3_pct=("median_pct", lambda values: values.quantile(0.75)),
        )

    def summarize(self, df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        """Summarize two-level descriptive stats by specified columns.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            by: Unique non-empty list of grouping column names.
        Tra ve:
            Group-level summary DataFrame.
        Ngoai le:
            ProjectError: If grouping columns or input data are invalid.
        """
        return self.summarize_tickers(self.per_ticker(df, by), by)

    def group_levels(self, df: pd.DataFrame) -> pd.DataFrame:
        """Summarize both finance groups across each exchange.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Summary DataFrame grouped by `market` and `group`.
        Ngoai le:
            ProjectError: If invalid group labels or missing cols exist.
        """
        levels = self.summarize(df, MARKET_GROUP)
        if not levels["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("Analysis input: invalid group label")
        return levels

    @staticmethod
    def differences(levels: pd.DataFrame) -> pd.DataFrame:
        """Compute signed group gap `ca_hai - chi_mot` per market.

        Tham so:
            levels: Market-group summary table with `median_pct`.
        Tra ve:
            Wide table with `market`, `ca_hai`, `chi_mot`, `chenh_dpt`.
        Ngoai le:
            None.
        """
        wide = levels.pivot(
            index="market", columns="group", values="median_pct"
        ).reindex(columns=FINANCE_GROUPS)
        wide.columns.name = None
        wide["chenh_dpt"] = wide["ca_hai"] - wide["chi_mot"]
        return wide.reset_index()

    def answer(self, df: pd.DataFrame) -> dict[str, object]:
        """Compute signed market gaps and find largest absolute gap.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            JSON-safe dictionary answering the research question.
        Ngoai le:
            ProjectError: If no market has both comparison groups.
        """
        gaps = self.differences(self.group_levels(df))
        valid = gaps.dropna(subset=["chenh_dpt"])
        if valid.empty:
            raise ProjectError("Analysis input: no market has both groups")
        gaps_by_market = valid.set_index("market")["chenh_dpt"]
        largest = gaps_by_market.abs().max()
        tied = np.isclose(gaps_by_market.abs(), largest, rtol=0, atol=1e-12)
        labels = self.market_labels
        answers: dict[str, object] = {
            f"chenh_dpt_{market.lower()}": float(gap)
            for market, gap in gaps_by_market.items()
        }
        answers["san_chenh_lon_nhat"] = ", ".join(
            labels.get(market, market)
            for market in gaps_by_market[tied].index
        )
        answers["do_lon_chenh_dpt"] = float(largest)
        return answers

    def largest_gap_market(self, df: pd.DataFrame) -> str:
        """Return the market code with the largest absolute group gap.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Exchange code string with maximum absolute gap.
        Ngoai le:
            ProjectError: If no market contains both comparison groups.
        """
        gaps = self.differences(self.group_levels(df))
        valid = gaps.dropna(subset=["chenh_dpt"])
        if valid.empty:
            raise ProjectError("Analysis input: no market has both groups")
        ordered = order_markets(valid["market"], self.markets)
        valid_idx = valid.set_index("market").loc[ordered]
        return str(valid_idx["chenh_dpt"].abs().idxmax())

    def sensitivity(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compare ticker-equal, pooled-session, and cutoff gaps.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Sensitivity table across weighting and session cutoffs.
        Ngoai le:
            ProjectError: If range values or group labels are invalid.
        """
        sessions = pd.DataFrame(df, copy=False)
        tickers = self.per_ticker(sessions, MARKET_GROUP)
        if not tickers["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("Analysis input: invalid group label")
        base = self.differences(self.summarize_tickers(tickers, MARKET_GROUP))
        groups = sessions.groupby(MARKET_GROUP, observed=True, as_index=False)
        pooled = groups.agg(median_pct=("range_pct", "median"))
        scenarios = [
            base.assign(kich_ban="theo_ma", nguong_phien=0),
            self.differences(pooled).assign(
                kich_ban="gop_phien", nguong_phien=0
            ),
        ]
        for cutoff in self.thresholds:
            eligible = tickers.loc[tickers["so_phien"].ge(cutoff)]
            levels = self.summarize_tickers(eligible, MARKET_GROUP)
            gaps = self.differences(levels).set_index("market")
            gaps = gaps.reindex(base["market"]).reset_index()
            scenarios.append(
                gaps.assign(kich_ban="nguong_phien", nguong_phien=cutoff)
            )
        return pd.concat(scenarios, ignore_index=True)

    def quarterly_summary(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute quarterly two-level medians and signed gaps.

        Tham so:
            df: Cleaned session-level stock DataFrame with `date`.
        Tra ve:
            DataFrame of quarterly group medians and signed gaps.
        Ngoai le:
            ProjectError: If `date` or required columns are invalid.
        """
        sessions = pd.DataFrame(df, copy=False)
        self.validate_ranges(sessions, ["date", "market", "group", "ticker"])
        if not sessions["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("Analysis input: invalid group label")
        dates = pd.to_datetime(sessions["date"], format="ISO8601", errors="coerce")
        if bool(dates.isna().any()):
            raise ProjectError("quarterly_summary: invalid date values")
        with_q = sessions.assign(
            quarter=dates.dt.to_period("Q").astype(str)
        )
        levels = self.summarize(with_q, ["quarter", "market", "group"])
        labels = self.market_labels
        rows: list[dict[str, object]] = []
        for quarter in sorted(levels["quarter"].unique()):
            q_df = levels[levels["quarter"] == quarter]
            for market in order_markets(q_df["market"], self.markets):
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
        """Assess gap stability when omitting one ticker at a time.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            market: Optional target market; defaults to largest gap.
        Tra ve:
            DataFrame showing new gap and shift after dropping ticker.
        Ngoai le:
            ProjectError: If target market lacks both comparison groups.
        """
        sessions = pd.DataFrame(df, copy=False)
        target = market if market is not None else self.largest_gap_market(df)
        sub_df = sessions[sessions["market"] == target]
        if sub_df.empty:
            raise ProjectError(
                f"leave_one_out: no rows for market {target!r}"
            )
        base_gaps = self.differences(self.group_levels(sub_df)).dropna(
            subset=["chenh_dpt"]
        )
        if base_gaps.empty:
            raise ProjectError(
                f"leave_one_out: market {target!r} lacks both groups"
            )
        base_gap = float(base_gaps["chenh_dpt"].iloc[0])
        label = self.market_labels.get(target, target)
        tickers = self.per_ticker(sub_df, MARKET_GROUP)
        rows = [
            self.leave_one_out_row(sub_df, target, label, base_gap, row)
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
        sub_df: pd.DataFrame,
        market: str,
        label: str,
        base_gap: float,
        ticker_row: pd.Series,
    ) -> dict[str, object]:
        """Compute one leave-one-out sensitivity row.

        Tham so:
            sub_df: Cleaned sessions filtered to `market`.
            market: Exchange code string.
            label: Exchange display label string.
            base_gap: Baseline signed gap of `market`.
            ticker_row: Single ticker summary row to omit.
        Tra ve:
            Dictionary describing gap change when omitting ticker.
        Ngoai le:
            None.
        """
        ticker = str(ticker_row["ticker"])
        remain = sub_df[sub_df["ticker"] != ticker]
        new_gap = np.nan
        shift = np.nan
        same_sign = False
        if not remain.empty:
            levels = self.summarize(remain, MARKET_GROUP)
            if set(FINANCE_GROUPS).issubset(levels["group"]):
                new_gap = float(self.differences(levels)["chenh_dpt"].iloc[0])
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


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tong hop so lieu theo cac cot duoc chi dinh.

    Tham so:
        df: bang du lieu da lam sach.
        theo: danh sach ten cot dung de nhom.
    Tra ve:
        Bang moi, moi dong la mot nhom, kem cac cot thong ke mo ta.
    Ngoai le:
        ProjectError: khi thieu cot trong `theo` hoac du lieu loi.
    """
    return RangeAnalyzer(load_config()).summarize(df, theo)


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tra loi cau hoi nghien cuu tu trung vi tinh qua hai cap.

    Tham so:
        df: bang du lieu da lam sach.
    Tra ve:
        Tu dien chi so tra loi cau hoi phan tich.
    Ngoai le:
        ProjectError: khi du lieu khong du de so sanh.
    """
    return RangeAnalyzer(load_config()).answer(df)


COVARIATE_CANDIDATES = ("log_so_phien", "log_volume", "log_close")
CLASSIFIER_NUMERIC = (
    "median_pct",
    "iqr_pct",
    "log_so_phien",
    "log_volume",
    "log_close",
)


class ExplanatoryModeler:
    """Fit sklearn Pipelines for gap regression and group classification.

    Tham so:
        analyzer: Analyzer providing per-ticker summaries.
    Tra ve:
        ExplanatoryModeler instance.
    Ngoai le:
        ProjectError: Invalid analyzer.
    """

    def __init__(self, analyzer: RangeAnalyzer) -> None:
        """Initialize ML modeler via composition with RangeAnalyzer.

        Tham so:
            analyzer: RangeAnalyzer providing validation, seed, and cfg.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `analyzer` is not a RangeAnalyzer instance.
        """
        if not isinstance(analyzer, RangeAnalyzer):
            raise ProjectError("ExplanatoryModeler: invalid analyzer")
        self.analyzer = analyzer
        self._ridge_alpha = float(
            analyzer.settings.get("ridge_alpha", 1.0)
        )

    @property
    def ridge_alpha(self) -> float:
        """Return the L2 penalty strength used in Ridge regression.

        Tham so:
            None.
        Tra ve:
            Positive float regularization parameter.
        Ngoai le:
            None.
        """
        return self._ridge_alpha

    def __repr__(self) -> str:
        """Return an unambiguous string representation."""
        return (
            f"{type(self).__name__}(ridge_alpha={self.ridge_alpha}, "
            f"seed={self.analyzer.seed})"
        )

    @staticmethod
    def median_log_value(sub: pd.DataFrame, col: str) -> float:
        """Return log1p of median non-negative numeric values.

        Tham so:
            sub: Session subset DataFrame for a single ticker.
            col: Numeric source column name (`volume` or `close`).
        Tra ve:
            Log-transformed median value, or NaN if unavailable.
        Ngoai le:
            None.
        """
        if col not in sub.columns:
            return np.nan
        vals = pd.to_numeric(sub[col], errors="coerce").dropna()
        if vals.empty:
            return np.nan
        return float(np.log1p(max(0.0, float(vals.median()))))

    def build_ticker_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Aggregate ticker-level features from cleaned session rows.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame with one row per ticker and modeling features.
        Ngoai le:
            ProjectError: If required columns or ranges are invalid.
        """
        sessions = pd.DataFrame(df, copy=False)
        self.analyzer.validate_ranges(
            sessions, ["market", "group", "ticker"]
        )
        if not sessions["group"].isin(FINANCE_GROUPS).all():
            raise ProjectError("ExplanatoryModeler: invalid group label")
        rows: list[dict[str, object]] = []
        keys = ["market", "group", "ticker"]
        for (mkt, grp, tkr), sub in sessions.groupby(keys, sort=True):
            arr = sub["range_pct"].to_numpy(dtype=float)
            q1 = float(np.percentile(arr, 25))
            q3 = float(np.percentile(arr, 75))
            n_sess = int(len(arr))
            rec: dict[str, object] = {
                "market": str(mkt),
                "group": str(grp),
                "ticker": str(tkr),
                "la_ca_hai": int(grp == "ca_hai"),
                "median_pct": float(np.median(arr)),
                "iqr_pct": q3 - q1,
                "so_phien": n_sess,
                "log_so_phien": float(np.log1p(n_sess)),
            }
            for src_col, feat_col in (
                ("volume", "log_volume"),
                ("close", "log_close"),
            ):
                val = self.median_log_value(sub, src_col)
                if not np.isnan(val):
                    rec[feat_col] = val
            rows.append(rec)
        return (
            pd.DataFrame(rows)
            .sort_values(["market", "ticker"])
            .reset_index(drop=True)
        )

    @staticmethod
    def build_regression_preprocessor(
        cov_cols: list[str], pass_cols: list[str]
    ) -> ColumnTransformer:
        """Build preprocessing ColumnTransformer for OLS and Ridge.

        Tham so:
            cov_cols: Standardized numeric covariate column names.
            pass_cols: Dummy and interaction column names passed as-is.
        Tra ve:
            Configured `ColumnTransformer` instance.
        Ngoai le:
            None.
        """
        num_pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        return ColumnTransformer(
            [
                ("num", num_pipe, cov_cols),
                ("pass", "passthrough", pass_cols),
            ],
            remainder="drop",
        )

    @staticmethod
    def compute_price_correlation(feats: pd.DataFrame) -> float:
        """Compute Pearson correlation between log_close and range.

        Tham so:
            feats: Ticker-level feature DataFrame.
        Tra ve:
            Pearson correlation coefficient, or NaN if unavailable.
        Ngoai le:
            None.
        """
        if "log_close" not in feats.columns:
            return np.nan
        sub = feats[["log_close", "median_pct"]].dropna()
        if len(sub) < 2 or float(sub["log_close"].std()) == 0.0:
            return np.nan
        return float(sub["log_close"].corr(sub["median_pct"]))

    def compute_mean_cv_r2(
        self, pipe: Pipeline, design: pd.DataFrame, y: np.ndarray
    ) -> float:
        """Compute cross-validated R2 when enough tickers exist.

        Tham so:
            pipe: Unfitted regression `Pipeline` instance.
            design: Feature design DataFrame.
            y: Target array of per-ticker median ranges.
        Tra ve:
            Mean cross-validated R2 score, or NaN if < 4 tickers.
        Ngoai le:
            None.
        """
        if len(design) < 4:
            return np.nan
        n_splits = min(5, len(design))
        cv = KFold(
            n_splits=n_splits, shuffle=True, random_state=self.analyzer.seed
        )
        scores = cross_val_score(pipe, design, y, cv=cv, scoring="r2")
        return float(np.mean(scores))

    def controlled_gap_regression(self, df: pd.DataFrame) -> pd.DataFrame:
        """Estimate unadjusted OLS, controlled OLS, and Ridge gaps.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame comparing raw, OLS, and Ridge adjusted gaps.
        Ngoai le:
            ProjectError: If markets lack comparison groups or invalid.
        """
        gaps_df = (
            self.analyzer.differences(self.analyzer.group_levels(df))
            .dropna(subset=["chenh_dpt"])
            .set_index("market")
        )
        if gaps_df.empty:
            raise ProjectError(
                "controlled_gap_regression: no market has both groups"
            )
        markets = order_markets(gaps_df.index, self.analyzer.markets)
        feats = self.build_ticker_features(df)
        feats = feats[feats["market"].isin(markets)].reset_index(drop=True)
        cov_cols = [
            col
            for col in COVARIATE_CANDIDATES
            if col in feats.columns and bool(feats[col].notna().any())
        ]
        pass_cols: list[str] = []
        design_data: dict[str, pd.Series] = {}
        for mkt in markets:
            m_col, g_col = f"mkt_{mkt}", f"gap_{mkt}"
            in_mkt = (feats["market"] == mkt).astype(float)
            design_data[m_col] = in_mkt
            design_data[g_col] = in_mkt * feats["la_ca_hai"].astype(float)
            pass_cols.extend([m_col, g_col])
        for col in cov_cols:
            design_data[col] = feats[col]
        design = pd.DataFrame(design_data)
        y = feats["median_pct"].to_numpy(dtype=float)

        unadj = LinearRegression(fit_intercept=False).fit(
            design[pass_cols], y
        )
        unadj_coefs = dict(zip(pass_cols, unadj.coef_))

        pre = self.build_regression_preprocessor(cov_cols, pass_cols)
        ols_pipe = Pipeline([("pre", pre), ("reg", LinearRegression())])
        ridge_pipe = Pipeline(
            [("pre", pre), ("reg", Ridge(alpha=self.ridge_alpha))]
        )
        ols_pipe.fit(design, y)
        ridge_pipe.fit(design, y)

        ols_names = ols_pipe.named_steps["pre"].get_feature_names_out()
        ols_coefs = dict(zip(ols_names, ols_pipe.named_steps["reg"].coef_))
        rdg_coefs = dict(zip(ols_names, ridge_pipe.named_steps["reg"].coef_))
        r2_ols = self.compute_mean_cv_r2(ols_pipe, design, y)
        r2_ridge = self.compute_mean_cv_r2(ridge_pipe, design, y)
        corr = self.compute_price_correlation(feats)
        labels = self.analyzer.market_labels
        cov_text = ", ".join(cov_cols)
        rows = [
            {
                "market": mkt,
                "nhan_san": labels.get(mkt, mkt),
                "so_ma": int((feats["market"] == mkt).sum()),
                "chenh_trung_vi_dpt": float(gaps_df.loc[mkt, "chenh_dpt"]),
                "chenh_ols_khong_kiem_soat_dpt": float(
                    unadj_coefs[f"gap_{mkt}"]
                ),
                "chenh_ols_co_kiem_soat_dpt": float(
                    ols_coefs[f"pass__gap_{mkt}"]
                ),
                "chenh_ridge_co_kiem_soat_dpt": float(
                    rdg_coefs[f"pass__gap_{mkt}"]
                ),
                "r2_cv_ols": r2_ols,
                "r2_cv_ridge": r2_ridge,
                "tuong_quan_gia_bien_do": corr,
                "bien_kiem_soat": cov_text,
            }
            for mkt in markets
        ]
        return pd.DataFrame(rows)

    def classify_group_behavior(self, df: pd.DataFrame) -> pd.DataFrame:
        """Evaluate Stratified CV LogisticRegression classifying `ca_hai`.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            One-row DataFrame with CV ROC-AUC and balanced accuracy.
        Ngoai le:
            ProjectError: If either group has fewer than 2 tickers.
        """
        feats = self.build_ticker_features(df)
        y = feats["la_ca_hai"].to_numpy(dtype=int)
        min_count = min(int((y == 0).sum()), int((y == 1).sum()))
        if min_count < 2:
            raise ProjectError(
                "classify_group_behavior: at least 2 tickers per group needed"
            )
        num_cols = [
            col
            for col in CLASSIFIER_NUMERIC
            if col in feats.columns and bool(feats[col].notna().any())
        ]
        x_df = feats[num_cols + ["market"]]
        num_pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        pre = ColumnTransformer(
            [
                ("num", num_pipe, num_cols),
                ("cat", OneHotEncoder(handle_unknown="ignore"), ["market"]),
            ]
        )
        clf = Pipeline(
            [
                ("pre", pre),
                (
                    "clf",
                    LogisticRegression(
                        max_iter=1000,
                        class_weight="balanced",
                        random_state=self.analyzer.seed,
                    ),
                ),
            ]
        )
        n_splits = min(5, min_count)
        cv = StratifiedKFold(
            n_splits=n_splits, shuffle=True, random_state=self.analyzer.seed
        )
        roc_auc = float(
            np.mean(cross_val_score(clf, x_df, y, cv=cv, scoring="roc_auc"))
        )
        bal_acc = float(
            np.mean(
                cross_val_score(
                    clf, x_df, y, cv=cv, scoring="balanced_accuracy"
                )
            )
        )
        return pd.DataFrame(
            [
                {
                    "mo_hinh": "LogisticRegression",
                    "so_ma": int(len(feats)),
                    "so_fold": n_splits,
                    "roc_auc_tb": roc_auc,
                    "balanced_accuracy_tb": bal_acc,
                    "dac_trung_su_dung": ", ".join(num_cols + ["market"]),
                }
            ]
        )

    def summary_metrics(
        self, df: pd.DataFrame, top_market: str
    ) -> dict[str, object]:
        """Compute flat JSON-ready ML summary metrics for `tom_tat.json`.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            top_market: Exchange code with the largest descriptive gap.
        Tra ve:
            Dictionary with OLS, Ridge, and LogisticRegression metrics.
        Ngoai le:
            ProjectError: If regression or classification fails.
        """
        reg = self.controlled_gap_regression(df)
        cls_df = self.classify_group_behavior(df)
        match = reg[reg["market"] == top_market]
        if match.empty:
            raise ProjectError(
                f"summary_metrics: market {top_market!r} missing in reg"
            )
        row = match.iloc[0]
        return {
            "ols_khong_kiem_soat_san_lon_nhat_dpt": round(
                float(row["chenh_ols_khong_kiem_soat_dpt"]), 4
            ),
            "ols_co_kiem_soat_san_lon_nhat_dpt": round(
                float(row["chenh_ols_co_kiem_soat_dpt"]), 4
            ),
            "ridge_co_kiem_soat_san_lon_nhat_dpt": round(
                float(row["chenh_ridge_co_kiem_soat_dpt"]), 4
            ),
            "ml_logistic_roc_auc": round(
                float(cls_df.iloc[0]["roc_auc_tb"]), 4
            ),
        }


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
