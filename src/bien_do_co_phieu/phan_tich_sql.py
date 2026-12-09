"""In-memory SQLite relational queries for stock range profiling."""
import sqlite3

import pandas as pd

from .lop_co_so import ProjectError
from .phan_tich_mo_ta import DescriptiveRangeAnalyzer


SESSION_COLUMNS = ["ticker", "date", "market", "group", "range_pct"]
TABLE_CHECK_SQL = (
    "SELECT name FROM sqlite_master "
    "WHERE type = 'table' AND name = 'phien_giao_dich'"
)
PROFILE_COLUMNS = [
    "market",
    "nhan_san",
    "group",
    "so_ma_sql",
    "so_phien_sql",
    "ty_trong_phien_san_pct",
    "bien_do_tb_sql",
    "bien_do_max_sql",
    "ty_le_phien_bien_do_cao_pct",
    "tb_bien_do_theo_ma_sql",
]
TOP_COLUMNS = [
    "market",
    "nhan_san",
    "hang_san",
    "ticker",
    "group",
    "so_phien",
    "bien_do_tb_dpt",
    "bien_do_max_dpt",
]
PROFILE_SQL = """
        WITH ticker_agg AS (
            SELECT
                market,
                "group" AS grp,
                ticker,
                AVG(CAST(range_pct AS REAL)) AS avg_range_pct
            FROM phien_giao_dich
            GROUP BY market, "group", ticker
        ),
        group_session AS (
            SELECT
                market,
                "group" AS grp,
                COUNT(DISTINCT ticker) AS so_ma_sql,
                COUNT(*) AS so_phien_sql,
                AVG(CAST(range_pct AS REAL)) AS bien_do_tb_sql,
                MAX(CAST(range_pct AS REAL)) AS bien_do_max_sql,
                100.0 * AVG(
                    CASE
                        WHEN CAST(range_pct AS REAL) >= ? THEN 1.0
                        ELSE 0.0
                    END
                ) AS ty_le_phien_bien_do_cao_pct
            FROM phien_giao_dich
            GROUP BY market, "group"
            HAVING COUNT(*) > 0
        ),
        ticker_avg_by_grp AS (
            SELECT
                market,
                grp,
                AVG(avg_range_pct) AS tb_bien_do_theo_ma_sql
            FROM ticker_agg
            GROUP BY market, grp
        )
        SELECT
            gs.market AS market,
            gs.grp AS "group",
            gs.so_ma_sql,
            gs.so_phien_sql,
            100.0 * gs.so_phien_sql / SUM(gs.so_phien_sql) OVER (
                PARTITION BY gs.market
            ) AS ty_trong_phien_san_pct,
            gs.bien_do_tb_sql,
            gs.bien_do_max_sql,
            gs.ty_le_phien_bien_do_cao_pct,
            ta.tb_bien_do_theo_ma_sql
        FROM group_session AS gs
        JOIN ticker_avg_by_grp AS ta
            ON gs.market = ta.market AND gs.grp = ta.grp
        """
TOP_SQL = """
        WITH ticker_stats AS (
            SELECT
                market,
                ticker,
                "group" AS grp,
                COUNT(*) AS so_phien,
                AVG(CAST(range_pct AS REAL)) AS bien_do_tb_dpt,
                MAX(CAST(range_pct AS REAL)) AS bien_do_max_dpt
            FROM phien_giao_dich
            GROUP BY market, ticker, "group"
        ),
        ranked AS (
            SELECT
                market,
                RANK() OVER (
                    PARTITION BY market
                    ORDER BY bien_do_tb_dpt DESC, ticker ASC
                ) AS hang_san,
                ticker,
                grp AS "group",
                so_phien,
                bien_do_tb_dpt,
                bien_do_max_dpt
            FROM ticker_stats
        )
        SELECT
            market,
            hang_san,
            ticker,
            "group",
            so_phien,
            bien_do_tb_dpt,
            bien_do_max_dpt
        FROM ranked
        WHERE hang_san <= ?
        ORDER BY market ASC, hang_san ASC, ticker ASC
        """


class SqlRangeAnalyzer:
    """Run SQL CTE and window-function queries in memory SQLite."""

    def __init__(self, analyzer: DescriptiveRangeAnalyzer) -> None:
        """Initialize SQL analyzer via composition with base analyzer.

        Tham so:
            analyzer: DescriptiveRangeAnalyzer with config and labels.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If `analyzer` is invalid.
        """
        if not isinstance(analyzer, DescriptiveRangeAnalyzer):
            raise ProjectError("SqlRangeAnalyzer: invalid analyzer")
        self.analyzer = analyzer
        cfg = analyzer.analysis_cfg
        self._high_range_threshold = float(cfg.get("nguong_bien_do_cao", 5.0))
        self._top_n = int(cfg.get("top_ma_sql", 5))

    @property
    def high_range_threshold(self) -> float:
        """Return the percentage threshold defining high-range sessions.

        Tham so:
            None.
        Tra ve:
            Positive float threshold in percent.
        Ngoai le:
            None.
        """
        return self._high_range_threshold

    @property
    def top_n(self) -> int:
        """Return the top volatile ticker count kept per market.

        Tham so:
            None.
        Tra ve:
            Positive integer rank limit.
        Ngoai le:
            None.
        """
        return self._top_n

    def __repr__(self) -> str:
        """Return an unambiguous string representation."""
        return (
            f"{type(self).__name__}("
            f"high_range_threshold={self.high_range_threshold}, "
            f"top_n={self.top_n})"
        )

    def prepare_session_frame(self, df: pd.DataFrame) -> pd.DataFrame:
        """Validate rows and keep the columns loaded into SQLite.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            Copy with string-typed key columns.
        Ngoai le:
            ProjectError: If required columns or values are invalid.
        """
        valid = self.analyzer.validate_frame(
            df, SESSION_COLUMNS, "sql_analysis"
        )
        frame = valid[SESSION_COLUMNS].copy()
        for col in ["date", "ticker", "market", "group"]:
            frame[col] = frame[col].astype(str)
        return frame

    def create_session_connection(
        self, df: pd.DataFrame
    ) -> sqlite3.Connection:
        """Load validated session rows into in-memory SQLite.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            In-memory `sqlite3.Connection` with `phien_giao_dich`.
        Ngoai le:
            ProjectError: If required columns or values are invalid.
        """
        frame = self.prepare_session_frame(df)
        conn = sqlite3.connect(":memory:")
        try:
            frame.to_sql(
                "phien_giao_dich", conn, index=False, if_exists="replace"
            )
            if conn.execute(TABLE_CHECK_SQL).fetchone() is None:
                raise ProjectError("sql_analysis: missing SQLite table")
        except sqlite3.Error as exc:
            conn.close()
            raise ProjectError(f"sql_analysis: SQLite load failed ({exc})")
        return conn

    def execute_query(
        self, df: pd.DataFrame, sql: str, params: tuple, name: str
    ) -> pd.DataFrame:
        """Run one SQL statement on a fresh in-memory database.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            sql: SQL text with positional placeholders.
            params: Values bound to the placeholders.
            name: Query name used in error messages.
        Tra ve:
            Query result as a DataFrame.
        Ngoai le:
            ProjectError: If SQL execution fails.
        """
        conn = self.create_session_connection(df)
        try:
            return pd.read_sql_query(sql, conn, params=params)
        except (sqlite3.Error, pd.errors.DatabaseError) as exc:
            raise ProjectError(f"{name}: SQL failed ({exc})") from exc
        finally:
            conn.close()

    def order_and_label(
        self, out: pd.DataFrame, sort_cols: list[str], cols: list[str]
    ) -> pd.DataFrame:
        """Add exchange labels, sort by market order, select columns.

        Tham so:
            out: Raw SQL result with a `market` column.
            sort_cols: Columns after the market order used to sort.
            cols: Output columns in final order.
        Tra ve:
            Sorted DataFrame restricted to `cols`.
        Ngoai le:
            None.
        """
        order = self.analyzer.ordered_markets(out["market"].unique())
        rank_map = {m: i for i, m in enumerate(order)}
        labels = self.analyzer.market_labels
        out["nhan_san"] = out["market"].map(lambda m: labels.get(m, m))
        out["_ord"] = out["market"].map(rank_map)
        out = out.sort_values(["_ord", *sort_cols]).drop(columns=["_ord"])
        return out[cols].reset_index(drop=True)

    def query_market_group_profile(self, df: pd.DataFrame) -> pd.DataFrame:
        """Run CTE and window SQL query for market-group profiles.

        Tham so:
            df: Cleaned session-level stock DataFrame.
        Tra ve:
            DataFrame of SQL counts, shares, and high-range rates.
        Ngoai le:
            ProjectError: If validation or SQL execution fails.
        """
        out = self.execute_query(
            df,
            PROFILE_SQL,
            (self._high_range_threshold,),
            "query_market_group_profile",
        )
        return self.order_and_label(out, ["group"], PROFILE_COLUMNS)

    def query_top_volatile_tickers(
        self, df: pd.DataFrame, top_n: int | None = None
    ) -> pd.DataFrame:
        """Rank top-N highest average-range tickers per market.

        Tham so:
            df: Cleaned session-level stock DataFrame.
            top_n: Optional rank limit per market; defaults to config.
        Tra ve:
            DataFrame of top-N volatile tickers per market with ranks.
        Ngoai le:
            ProjectError: If `top_n` < 1 or SQL execution fails.
        """
        limit = self._top_n if top_n is None else int(top_n)
        if limit < 1:
            raise ProjectError("query_top_volatile_tickers: top_n must >= 1")
        out = self.execute_query(
            df, TOP_SQL, (limit,), "query_top_volatile_tickers"
        )
        return self.order_and_label(
            out, ["hang_san", "ticker"], TOP_COLUMNS
        )


def run_sql_analysis(
    df: pd.DataFrame,
    analyzer: DescriptiveRangeAnalyzer | None = None,
) -> dict[str, pd.DataFrame]:
    """Run in-memory SQLite CTE queries for group and top-ticker views.

    Tham so:
        df: Cleaned session-level stock DataFrame.
        analyzer: Optional base descriptive analyzer instance.
    Tra ve:
        Dictionary containing `ho_so_san_nhom` and `top_ma_bien_do`.
    Ngoai le:
        ProjectError: If data validation or SQL execution fails.
    """
    base = (
        analyzer
        if analyzer is not None
        else DescriptiveRangeAnalyzer.from_config_path()
    )
    sql_analyzer = SqlRangeAnalyzer(base)
    return {
        "ho_so_san_nhom": sql_analyzer.query_market_group_profile(df),
        "top_ma_bien_do": sql_analyzer.query_top_volatile_tickers(df),
    }
