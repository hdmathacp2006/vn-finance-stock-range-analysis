"""Cac mo hinh Machine Learning bo tro phan tich bat dong va uu tien ra soat."""

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression, Ridge
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_predict, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .doi_chieu import ReportChecks
from .lop_co_so import ProjectError, order_markets, validate_columns
from .thong_ke import RangeAnalyzer

COVARIATE_CANDIDATES = ("log_so_phien", "log_volume", "log_close")
CLASSIFIER_NUMERIC = ("median_pct", "iqr_pct", *COVARIATE_CANDIDATES)
VALID_TARGETS = frozenset({"uu_tien_ra", "la_bat_dong"})


class ExplanatoryModeler:
    """Huan luyen Pipeline sklearn cho hoi quy va phan loai nhom uu tien ra soat.

    Tham so:
        analyzer: Doi tuong RangeAnalyzer cung cap kiem tra du lieu, seed va cau hinh.
    Tra ve:
        Thuc the ExplanatoryModeler da khoi tao.
    Ngoai le:
        ProjectError: Khi analyzer, ridge_alpha hoac nhan uu tien khong hop le.
    """

    def __init__(self, analyzer: RangeAnalyzer) -> None:
        """Khoi tao mo hinh ML qua thanh phan (composition) voi RangeAnalyzer.

        Tham so:
            analyzer: RangeAnalyzer cung cap tham so settings va random seed.
        Tra ve:
            Khong tra ve gia tri (None).
        Ngoai le:
            ProjectError: Khi analyzer, ridge_alpha hoac nhan uu tien khong hop le.
        """
        if not isinstance(analyzer, RangeAnalyzer):
            raise ProjectError("ExplanatoryModeler: invalid analyzer")
        raw_alpha = analyzer.settings.get("ridge_alpha", 1.0)
        if (
            isinstance(raw_alpha, bool)
            or not isinstance(raw_alpha, (int, float))
            or not np.isfinite(raw_alpha)
            or float(raw_alpha) <= 0.0
        ):
            raise ProjectError("ExplanatoryModeler: ridge_alpha must be > 0")
        doi_chieu = analyzer.config.get("doi_chieu")
        priority = doi_chieu.get("nhan_uu_tien") if isinstance(doi_chieu, dict) else None
        if (
            not isinstance(priority, list)
            or not priority
            or any(not isinstance(x, str) or not x.strip() for x in priority)
        ):
            raise ProjectError("ExplanatoryModeler: missing doi_chieu.nhan_uu_tien")
        self.analyzer = analyzer
        self._ridge_alpha = float(raw_alpha)
        self._priority = tuple(priority)

    @property
    def ridge_alpha(self) -> float:
        """Tra ve he so phat L2 regularization dung trong hoi quy Ridge.

        Tham so:
            Khong co (None).
        Tra ve:
            So thuc duong bieu thi tham so phat L2 (ridge_alpha).
        Ngoai le:
            Khong co (None).
        """
        return self._ridge_alpha

    def __repr__(self) -> str:
        """Tra ve chuoi bieu dien ro rang cua doi tuong ExplanatoryModeler.

        Tham so:
            Khong co (None).
        Tra ve:
            Chuoi mo ta ridge_alpha va random seed.
        Ngoai le:
            Khong co (None).
        """
        return f"{type(self).__name__}(ridge_alpha={self.ridge_alpha}, seed={self.analyzer.seed})"

    @staticmethod
    def median_log_value(sub: pd.DataFrame, col: str) -> float:
        """Tinh log1p cua trung vi cac gia tri so huu han va khong am.

        Tham so:
            sub: DataFrame cac phien giao dich cua mot ma co phieu.
            col: Ten cot du lieu so nguon (`volume` hoac `close`).
        Tra ve:
            Gia tri trung vi da bien doi log1p, hoac NaN neu khong hop le.
        Ngoai le:
            Khong co (None).
        """
        if col not in sub.columns:
            return np.nan
        vals = pd.to_numeric(sub[col], errors="coerce").dropna()
        vals = vals[np.isfinite(vals)]
        if vals.empty:
            return np.nan
        # Dung log1p(x) = ln(1 + x) de nen phan phoi lech phai, an toan tai x=0.
        return float(np.log1p(max(0.0, float(vals.median()))))

    def build_ticker_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Tong hop dac trung (features) va nhan ra soat theo tung ma co phieu.

        Tham so:
            df: DataFrame phien giao dich da lam sach co cot `industry` va `sector`.
        Tra ve:
            DataFrame moi dong mot ma gom cac feature, `uu_tien_ra` va `la_bat_dong`.
        Ngoai le:
            ProjectError: Khi thieu cot bat buoc, sai range_pct hoac trung nhan ma.
        """
        sessions = pd.DataFrame(df, copy=False)
        validate_columns(sessions, ["ticker", "industry", "sector"], "ML")
        ReportChecks.stocks(sessions)
        meta = sessions[["ticker", "industry", "sector"]].drop_duplicates()
        if meta["ticker"].duplicated().any():
            raise ProjectError("ML: conflicting source labels for a ticker")
        label_map = meta.set_index("ticker").to_dict("index")
        rows: list[dict[str, object]] = []
        for (mkt, subgrp, tkr), sub in sessions.groupby(
            ["market", "subgroup", "ticker"], sort=True
        ):
            # Gan nhan nhi phan muc tieu va tinh median, IQR, log1p(so_phien) theo ma.
            arr = sub["range_pct"].to_numpy(dtype=float)
            q1, q3 = float(np.percentile(arr, 25)), float(np.percentile(arr, 75))
            n_sess, ind = int(len(arr)), str(label_map[tkr]["industry"])
            rec: dict[str, object] = {
                "market": str(mkt),
                "ticker": str(tkr),
                "subgroup": str(subgrp),
                "industry": ind,
                "sector": str(label_map[tkr]["sector"]),
                "la_bat_dong": int(subgrp != "ca_hai"),
                "la_chi_hf": int(subgrp == "chi_hugging_face"),
                "uu_tien_ra": int(subgrp == "chi_hugging_face" and ind in self._priority),
                "median_pct": float(np.median(arr)),
                "iqr_pct": q3 - q1,
                "so_phien": n_sess,
                "log_so_phien": float(np.log1p(n_sess)),
            }
            for src_col, feat_col in (("volume", "log_volume"), ("close", "log_close")):
                val = self.median_log_value(sub, src_col)
                if not np.isnan(val):
                    rec[feat_col] = val
            rows.append(rec)
        return pd.DataFrame(rows).sort_values(["market", "ticker"]).reset_index(drop=True)

    @staticmethod
    def build_regression_preprocessor(
        cov_cols: list[str], pass_cols: list[str]
    ) -> ColumnTransformer:
        """Tao ColumnTransformer tien xu ly cho hoi quy OLS va Ridge.

        Tham so:
            cov_cols: Danh sach ten cot bien kiem soat (covariates) can impute va scale.
            pass_cols: Danh sach cot bien gia (dummy) va tuong tac giu nguyen khong scale.
        Tra ve:
            Doi tuong sklearn `ColumnTransformer` da cau hinh.
        Ngoai le:
            Khong co (None).
        """
        # Dien khuyet bang trung vi va chuan hoa Z-score trong tung fold train
        # de chong ro ri du lieu (data leakage) khi kiem tra cheo CV.
        num_pipe = Pipeline(
            [("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]
        )
        return ColumnTransformer(
            [("num", num_pipe, cov_cols), ("pass", "passthrough", pass_cols)], remainder="drop"
        )

    @staticmethod
    def compute_price_correlation(feats: pd.DataFrame) -> float:
        """Tinh he so tuong quan Pearson giua `log_close` va `median_pct`.

        Tham so:
            feats: DataFrame dac trung theo tung ma co phieu.
        Tra ve:
            He so tuong quan Pearson trong [-1, 1], hoac NaN neu phuong sai bang 0.
        Ngoai le:
            Khong co (None).
        """
        if "log_close" not in feats.columns:
            return np.nan
        sub = feats[["log_close", "median_pct"]].dropna()
        if (
            len(sub) < 2
            or float(sub["log_close"].std()) == 0.0
            or float(sub["median_pct"].std()) == 0.0
        ):
            return np.nan
        return float(sub["log_close"].corr(sub["median_pct"]))

    def compute_mean_cv_r2(self, pipe: Pipeline, design: pd.DataFrame, y: np.ndarray) -> float:
        """Tinh R2 trung binh bang K-Fold cross-validation khi du so luong ma.

        Tham so:
            pipe: `Pipeline` hoi quy chua duoc fit.
            design: DataFrame ma tran thiet ke cac bien dau vao (X).
            y: Vector muc tieu gom `median_pct` cua tung ma co phieu.
        Tra ve:
            Diem R2 trung binh qua CV, hoac NaN neu co it hon 4 ma co phieu.
        Ngoai le:
            Khong co (None).
        """
        if len(design) < 4:
            return np.nan
        # Chia toi da 5 fold nhung <= N // 2 de moi tap test co >= 2 ma (tranh chia 0 o R2).
        cv = KFold(n_splits=min(5, len(design) // 2), shuffle=True, random_state=self.analyzer.seed)
        return float(np.mean(cross_val_score(pipe, design, y, cv=cv, scoring="r2")))

    def has_review_groups(self, df: pd.DataFrame) -> bool:
        """Kiem tra xem co it nhat mot san HF chua du hai nhom ra soat hay khong.

        Tham so:
            df: DataFrame phien giao dich da lam sach co cot `industry` va `sector`.
        Tra ve:
            True neu ton tai it nhat mot san du hai nhom `uu_tien_ra` {0, 1}.
        Ngoai le:
            ProjectError: Khi thieu cot bat buoc hoac gia tri range khong hop le.
        """
        feats = self.build_ticker_features(df)
        hf = feats[feats["subgroup"].isin(["ca_hai", "chi_hugging_face"])]
        return any(set(sub["uu_tien_ra"]) == {0, 1} for _, sub in hf.groupby("market"))

    def can_model_review(self, df: pd.DataFrame) -> bool:
        """Kiem tra du dieu kien chay dong thoi hoi quy va phan loai CV 2 muc tieu.

        Tham so:
            df: DataFrame phien giao dich da lam sach co cot `industry` va `sector`.
        Tra ve:
            True neu co du hai nhom ra soat va moi lop co it nhat 2 ma.
        Ngoai le:
            ProjectError: Khi thieu cot bat buoc hoac gia tri range khong hop le.
        """
        feats = self.build_ticker_features(df)
        hf = feats[feats["subgroup"].isin(["ca_hai", "chi_hugging_face"])]
        has_grp = any(set(sub["uu_tien_ra"]) == {0, 1} for _, sub in hf.groupby("market"))
        return has_grp and all(
            min(int((feats[t] == 0).sum()), int((feats[t] == 1).sum())) >= 2
            for t in ("uu_tien_ra", "la_bat_dong")
        )

    def controlled_review_regression(self, df: pd.DataFrame) -> pd.DataFrame:
        """Uoc luong chenh lech nhom uu tien ra qua OLS chua/co kiem soat va Ridge.

        Tham so:
            df: DataFrame phien giao dich da lam sach co cot `industry` va `sector`.
        Tra ve:
            DataFrame theo san so sanh chenh lech trung vi, OLS va Ridge.
        Ngoai le:
            ProjectError: Khi khong co san HF nao chua du hai nhom ra soat.
        """
        feats = self.build_ticker_features(df)
        hf = feats[feats["subgroup"].isin(["ca_hai", "chi_hugging_face"])]
        comp_mkts = [mkt for mkt, sub in hf.groupby("market") if set(sub["uu_tien_ra"]) == {0, 1}]
        if not comp_mkts:
            raise ProjectError("controlled_review_regression: no market has both review groups")
        markets = order_markets(comp_mkts, self.analyzer.markets)
        hf = hf[hf["market"].isin(markets)].reset_index(drop=True)
        cov_cols = [c for c in COVARIATE_CANDIDATES if c in hf.columns and hf[c].notna().any()]
        pass_cols: list[str] = []
        design_data: dict[str, pd.Series] = {}
        for mkt in markets:
            m_col, r_col = f"mkt_{mkt}", f"ra_{mkt}"
            in_mkt = (hf["market"] == mkt).astype(float)
            design_data[m_col] = in_mkt
            # Bien tuong tac mkt * uu_tien_ra do rieng chenh lech nhom ra tren san mkt.
            design_data[r_col] = in_mkt * hf["uu_tien_ra"].astype(float)
            pass_cols.extend([m_col, r_col])
        for col in cov_cols:
            design_data[col] = hf[col]
        design, y = pd.DataFrame(design_data), hf["median_pct"].to_numpy(dtype=float)

        # fit_intercept=False tren OLS vi cac bien gia san mkt_* da cong bang 1.
        unadj = LinearRegression(fit_intercept=False).fit(design[pass_cols], y)
        unadj_coefs = dict(zip(pass_cols, unadj.coef_))
        ols_pipe = Pipeline([
            ("pre", self.build_regression_preprocessor(cov_cols, pass_cols)),
            ("reg", LinearRegression(fit_intercept=False)),
        ]).fit(design, y)
        # Ridge them phat L2 = alpha * ||w||^2 de giam phuong sai khi bien nhieu tuong quan.
        rdg_pipe = Pipeline([
            ("pre", self.build_regression_preprocessor(cov_cols, pass_cols)),
            ("reg", Ridge(alpha=self.ridge_alpha)),
        ]).fit(design, y)

        ols_coefs = dict(zip(
            ols_pipe.named_steps["pre"].get_feature_names_out(), ols_pipe.named_steps["reg"].coef_
        ))
        rdg_coefs = dict(zip(
            rdg_pipe.named_steps["pre"].get_feature_names_out(), rdg_pipe.named_steps["reg"].coef_
        ))
        r2_ols = self.compute_mean_cv_r2(ols_pipe, design, y)
        r2_ridge = self.compute_mean_cv_r2(rdg_pipe, design, y)
        corr = self.compute_price_correlation(hf)
        labels, cov_text = self.analyzer.market_labels, ", ".join(cov_cols)
        rows = []
        for mkt in markets:
            sub_m = hf[hf["market"] == mkt]
            med_gap = float(sub_m.loc[sub_m["uu_tien_ra"] == 1, "median_pct"].median()) - float(
                sub_m.loc[sub_m["uu_tien_ra"] == 0, "median_pct"].median()
            )
            rows.append({
                "market": mkt,
                "nhan_san": labels.get(mkt, mkt),
                "so_ma_hf": int(len(sub_m)),
                "so_ma_uu_tien_ra": int(sub_m["uu_tien_ra"].sum()),
                "chenh_trung_vi_dpt": med_gap,
                "chenh_ols_khong_kiem_soat_dpt": float(unadj_coefs[f"ra_{mkt}"]),
                "chenh_ols_co_kiem_soat_dpt": float(ols_coefs[f"pass__ra_{mkt}"]),
                "chenh_ridge_co_kiem_soat_dpt": float(rdg_coefs[f"pass__ra_{mkt}"]),
                "r2_cv_ols": r2_ols,
                "r2_cv_ridge": r2_ridge,
                "tuong_quan_gia_bien_do": corr,
                "bien_kiem_soat": cov_text,
            })
        return pd.DataFrame(rows)

    def build_classifier(self, num_cols: list[str]) -> Pipeline:
        """Tao Pipeline tien xu ly va mo hinh LogisticRegression can bang lop.

        Tham so:
            num_cols: Danh sach ten cot dac trung so can impute va scale.
        Tra ve:
            `Pipeline` sklearn chua fit gom `ColumnTransformer` va `LogisticRegression`.
        Ngoai le:
            Khong co (None).
        """
        num_pipe = Pipeline(
            [("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]
        )
        pre = ColumnTransformer([
            ("num", num_pipe, num_cols),
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["market"]),
        ])
        # class_weight="balanced" tu dong dat trong so nghich voi tan suat hai lop.
        return Pipeline([
            ("pre", pre),
            ("clf", LogisticRegression(
                max_iter=1000, class_weight="balanced", random_state=self.analyzer.seed
            )),
        ])

    def prepare_classification_inputs(
        self, feats: pd.DataFrame, target: str
    ) -> tuple[pd.DataFrame, np.ndarray, list[str], Pipeline, StratifiedKFold]:
        """Kiem tra so luong mau moi lop va tao bo chia StratifiedKFold CV.

        Tham so:
            feats: DataFrame dac trung theo tung ma co phieu.
            target: Ten cot muc tieu nhi phan (`uu_tien_ra` hoac `la_bat_dong`).
        Tra ve:
            Tuple `(X_df, y, num_cols, pipeline, cv_splitter)`.
        Ngoai le:
            ProjectError: Khi target khong hop le hoac moi lop co it hon 2 ma.
        """
        if target not in VALID_TARGETS:
            raise ProjectError(f"Unknown ML target: {target!r}")
        y = feats[target].to_numpy(dtype=int)
        min_count = min(int((y == 0).sum()), int((y == 1).sum()))
        if min_count < 2:
            raise ProjectError("classify_review_priority: at least 2 tickers per class needed")
        num_cols = [c for c in CLASSIFIER_NUMERIC if c in feats.columns and feats[c].notna().any()]
        # StratifiedKFold giu nguyen ty le lop duong tinh qua moi fold (toi da 5 fold).
        cv = StratifiedKFold(
            n_splits=min(5, min_count), shuffle=True, random_state=self.analyzer.seed
        )
        return feats[num_cols + ["market"]], y, num_cols, self.build_classifier(num_cols), cv

    def classify_review_priority(
        self, df: pd.DataFrame, targets: tuple[str, ...] = ("uu_tien_ra", "la_bat_dong")
    ) -> pd.DataFrame:
        """Danh gia LogisticRegression bang Stratified CV tren cac cot muc tieu.

        Tham so:
            df: DataFrame phien giao dich da lam sach co nhan phan nganh.
            targets: Tuple cac cot muc tieu can danh gia (`uu_tien_ra`, `la_bat_dong`).
        Tra ve:
            DataFrame chua ROC-AUC va Balanced Accuracy trung binh CV cho moi muc tieu.
        Ngoai le:
            ProjectError: Khi target rong, khong hop le hoac moi lop co it hon 2 ma.
        """
        if not targets:
            raise ProjectError("classify_review_priority: empty targets")
        feats, rows = self.build_ticker_features(df), []
        for target in targets:
            x_df, y, num_cols, clf, cv = self.prepare_classification_inputs(feats, target)
            roc_auc = float(np.mean(cross_val_score(clf, x_df, y, cv=cv, scoring="roc_auc")))
            bal_acc = float(
                np.mean(cross_val_score(clf, x_df, y, cv=cv, scoring="balanced_accuracy"))
            )
            rows.append({
                "muc_tieu": target,
                "mo_hinh": "LogisticRegression",
                "so_ma": int(len(feats)),
                "so_duong_tinh": int((y == 1).sum()),
                "so_fold": cv.n_splits,
                "roc_auc_tb": roc_auc,
                "balanced_accuracy_tb": bal_acc,
                "dac_trung_su_dung": ", ".join(num_cols + ["market"]),
            })
        return pd.DataFrame(rows)

    def score_disagreements(self, df: pd.DataFrame, target: str = "uu_tien_ra") -> pd.DataFrame:
        """Xep hang cac ma bat dong bang xac suat out-of-fold tu mo hinh ML.

        Tham so:
            df: DataFrame phien giao dich da lam sach co nhan phan nganh.
            target: Cot muc tieu nhi phan dung de huan luyen bo cham diem out-of-fold.
        Tra ve:
            DataFrame cac ma bat dong xep theo co `uu_tien_ra` va `xac_suat_ml` giam dan.
        Ngoai le:
            ProjectError: Khi target khong hop le hoac so mau moi lop nho hon 2.
        """
        feats = self.build_ticker_features(df)
        x_df, y, _, clf, cv = self.prepare_classification_inputs(feats, target)
        # cross_val_predict cham xac suat ngoai mau (out-of-fold) de tranh qua khop khi xep hang.
        probs = cross_val_predict(clf, x_df, y, cv=cv, method="predict_proba")[:, 1]
        disagree = feats.assign(xac_suat_ml=probs)
        disagree = disagree[disagree["subgroup"] != "ca_hai"]
        cols = [
            "ticker", "market", "subgroup", "industry", "sector",
            "median_pct", "so_phien", "uu_tien_ra", "xac_suat_ml",
        ]
        return disagree[cols].sort_values(
            ["uu_tien_ra", "xac_suat_ml", "ticker"], ascending=[False, False, True]
        ).reset_index(drop=True)

    def summary_metrics(
        self,
        df: pd.DataFrame,
        reg: pd.DataFrame | None = None,
        cls_df: pd.DataFrame | None = None,
    ) -> dict[str, object]:
        """Tao dict chi so tong hop ML dang phang de ghi vao `tom_tat.json`.

        Tham so:
            df: DataFrame phien giao dich da lam sach co nhan phan nganh.
            reg: DataFrame ket qua tinh san tu `controlled_review_regression` (tuy chon).
            cls_df: DataFrame ket qua tinh san tu `classify_review_priority` (tuy chon).
        Tra ve:
            Dict chua cac chi so ML da lam tron va chenh lech Ridge theo tung san.
        Ngoai le:
            ProjectError: Khi hoi quy, phan loai loi hoac thieu dong `uu_tien_ra`.
        """
        reg_tbl = reg if reg is not None else self.controlled_review_regression(df)
        cls_tbl = cls_df if cls_df is not None else self.classify_review_priority(df)
        pri_row = cls_tbl[cls_tbl["muc_tieu"] == "uu_tien_ra"]
        if pri_row.empty:
            raise ProjectError("summary_metrics: missing 'uu_tien_ra' row")
        r2_val = float(reg_tbl.iloc[0]["r2_cv_ridge"])
        metrics: dict[str, object] = {
            "ml_roc_auc_uu_tien_ra": round(float(pri_row.iloc[0]["roc_auc_tb"]), 4),
            "ml_bal_acc_uu_tien_ra": round(float(pri_row.iloc[0]["balanced_accuracy_tb"]), 4),
            "ml_r2_cv_ridge": round(r2_val, 4) if np.isfinite(r2_val) else "khong_du_du_lieu",
        }
        dis_row = cls_tbl[cls_tbl["muc_tieu"] == "la_bat_dong"]
        if not dis_row.empty:
            metrics["ml_roc_auc_bat_dong"] = round(float(dis_row.iloc[0]["roc_auc_tb"]), 4)
        for row in reg_tbl.itertuples(index=False):
            metrics[f"ml_ridge_uu_tien_ra_{str(row.market).lower()}"] = round(
                float(row.chenh_ridge_co_kiem_soat_dpt), 4
            )
        return metrics
