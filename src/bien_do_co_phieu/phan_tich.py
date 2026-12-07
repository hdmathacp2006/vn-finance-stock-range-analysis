"""Public analysis and storytelling interface conforming to section 5.2."""
import sqlite3
from typing import Any

import numpy as np
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import ProjectError
from .phan_tich_sql import SqliteBackend, StockRangeAnalyzer


def tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame:
    """Tong hop trung vi hai tang theo cac cot phan nhom.

    Tham so:
        df: DataFrame phien giao dich da lam sach.
        theo: Danh sach ten cot can gom nhom (vi du ["market", "group"]).

    Tra ve:
        DataFrame gom cac cot theo, trung_vi_pct, q1_pct, q3_pct,
        so_ma, so_phien.

    Ngoai le:
        ProjectError: Neu du lieu hoac danh sach cot khong hop le.
    """
    analyzer = StockRangeAnalyzer(backend=SqliteBackend())
    return analyzer.summarize(df, theo)


def tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]:
    """Tra loi cau hoi nghien cuu ve chenh lech bien do theo san.

    Tham so:
        df: DataFrame phien giao dich da lam sach.

    Tra ve:
        Tu dien chua san chenh lon nhat, cac gia tri trung vi va do
        chenh lech theo tung san giao dich.

    Ngoai le:
        ProjectError: Neu thieu nhom hoac san de so sanh.
    """
    analyzer = StockRangeAnalyzer(backend=SqliteBackend())
    return analyzer.answer_question(df)


def phan_tich_do_nhay(
    df: pd.DataFrame, nguong_list: list[int] | None = None
) -> pd.DataFrame:
    """Kiem tra do ben ket luan theo cac nguong HAVING COUNT(*) >= k.

    Tham so:
        df: DataFrame phien giao dich da lam sach.
        nguong_list: Danh sach nguong so phien; mac dinh doc tu cau hinh.

    Tra ve:
        Bang so sanh trung vi va chenh lech theo tung san va nguong.

    Ngoai le:
        ProjectError: Neu du lieu rong hoac khong co ma dat nguong.
    """
    StockRangeAnalyzer.validate_inputs(df, ["market", "group"])
    cfg = load_config()["phan_tich"]
    raw_list = (
        [1, *cfg["nguong_phien"]] if nguong_list is None else nguong_list
    )
    thresholds = sorted({int(k) for k in raw_list})
    backend = SqliteBackend()
    rows: list[dict[str, Any]] = []
    for k in thresholds:
        tbl = backend.run_pipeline(
            df,
            ["market", "group"],
            min_sessions=k,
            start_date=str(cfg["tu_ngay"]),
            end_before=str(cfg["den_truoc"]),
        )
        piv = tbl.pivot(index="market", columns="group", values="trung_vi_pct")
        ma_map = tbl.groupby("market")["so_ma"].sum().to_dict()
        phien_map = tbl.groupby("market")["so_phien"].sum().to_dict()
        for mkt in piv.index:
            if "ca_hai" not in piv.columns or "chi_mot" not in piv.columns:
                continue
            v_both = piv.loc[mkt, "ca_hai"]
            v_one = piv.loc[mkt, "chi_mot"]
            if pd.isna(v_both) or pd.isna(v_one):
                continue
            rows.append(
                {
                    "nguong_phien": k,
                    "market": mkt,
                    "ca_hai_pct": float(v_both),
                    "chi_mot_pct": float(v_one),
                    "chenh_dpt": backend.compute_spread(v_both, v_one),
                    "so_ma": int(np.int64(ma_map[mkt])),
                    "so_phien": int(np.int64(phien_map[mkt])),
                }
            )
    if not rows:
        raise ProjectError("Khong du du lieu de phan tich do nhay.")
    return pd.DataFrame(rows)


def phan_tich_theo_quy(df: pd.DataFrame) -> pd.DataFrame:
    """Tong hop trung vi hai tang theo tung quy bang SQL CASE WHEN.

    Tham so:
        df: DataFrame phien giao dich da lam sach.

    Tra ve:
        Bang tong hop theo quarter, market, group.

    Ngoai le:
        ProjectError: Neu du lieu khong hop le hoac rong sau loc.
    """
    StockRangeAnalyzer.validate_inputs(df, ["market", "group"])
    cfg = load_config()["phan_tich"]
    work = df[["ticker", "date", "market", "group", "range_pct"]].copy()
    work["date"] = work["date"].astype(str).str.slice(0, 10)
    sql = (
        "SELECT ticker, date, market, \"group\", range_pct, "
        "  SUBSTR(date, 1, 4) || '-Q' || "
        "  CASE "
        "    WHEN CAST(SUBSTR(date, 6, 2) AS INTEGER) <= 3 THEN '1' "
        "    WHEN CAST(SUBSTR(date, 6, 2) AS INTEGER) <= 6 THEN '2' "
        "    WHEN CAST(SUBSTR(date, 6, 2) AS INTEGER) <= 9 THEN '3' "
        "    ELSE '4' "
        "  END AS quarter "
        "FROM prices "
        "WHERE range_pct IS NOT NULL AND date IS NOT NULL "
        "  AND date >= ? AND date < ?"
    )
    with sqlite3.connect(":memory:") as conn:
        work.to_sql("prices", conn, if_exists="replace", index=False)
        with_q = pd.read_sql_query(
            sql, conn, params=(str(cfg["tu_ngay"]), str(cfg["den_truoc"]))
        )
    if with_q.empty:
        raise ProjectError("Khong co du lieu hop le theo quy.")
    return tong_hop(with_q, ["quarter", "market", "group"])


def tom_tat_pheu_sql(df: pd.DataFrame) -> dict[str, int]:
    """Dem phieu loc du lieu bang SQL phuc vu thuyet trinh va bao cao.

    Tham so:
        df: DataFrame phien giao dich da lam sach.

    Tra ve:
        Tu dien so phien va so ma qua tung tang loc SQL.

    Ngoai le:
        ProjectError: Neu bang rong hoac thieu cot bat buoc.
    """
    StockRangeAnalyzer.validate_inputs(df, ["market", "group"])
    cfg = load_config()["phan_tich"]
    work = df[["ticker", "date", "range_pct"]].copy()
    work["date"] = work["date"].astype(str).str.slice(0, 10)
    params = (str(cfg["tu_ngay"]), str(cfg["den_truoc"]))
    sql_valid = (
        "SELECT COUNT(*) AS n_rows, COUNT(DISTINCT ticker) AS n_tickers "
        "FROM prices "
        "WHERE range_pct IS NOT NULL AND date IS NOT NULL "
        "  AND date >= ? AND date < ?"
    )
    sql_thr = (
        "WITH q AS ("
        "  SELECT ticker, COUNT(*) AS cnt FROM prices "
        "  WHERE range_pct IS NOT NULL AND date IS NOT NULL "
        "    AND date >= ? AND date < ? "
        "  GROUP BY ticker HAVING COUNT(*) >= ?"
        ") SELECT COUNT(*) AS n_tickers, COALESCE(SUM(cnt), 0) AS n_rows "
        "FROM q"
    )
    with sqlite3.connect(":memory:") as conn:
        work.to_sql("prices", conn, if_exists="replace", index=False)
        valid_row = conn.execute(sql_valid, params).fetchone()
        out: dict[str, int] = {
            "so_phien_goc": int(np.int64(len(work))),
            "so_phien_hop_le": int(np.int64(valid_row[0])),
            "so_ma_hop_le": int(np.int64(valid_row[1])),
        }
        for k in cfg["nguong_phien"]:
            thr = int(k)
            row = conn.execute(sql_thr, (*params, thr)).fetchone()
            out[f"so_ma_nguong_{thr}"] = int(np.int64(row[0]))
            out[f"so_phien_nguong_{thr}"] = int(np.int64(row[1]))
    return out
