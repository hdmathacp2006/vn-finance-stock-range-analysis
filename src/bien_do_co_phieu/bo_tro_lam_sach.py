"""Helper functions for cleaning and validating stock market data."""
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import ProjectError


def split_sources(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split the combined data into three separate sources.

    Tham so:
        df: Combined DataFrame containing the nguon column.
    Tra ve:
        Tuple of price, Mendeley catalog, and API DataFrames.
    Ngoai le:
        KeyError: If the nguon column is missing.
    """
    # Lọc bảng giá, thêm copy để tránh tình trạng thay đổi giá trị gốc
    prices = df[df["nguon"] == "gia"].copy()
    catalog = df[df["nguon"] == "mendeley"].copy()  # Lọc danh mục
    api = df[df["nguon"] == "api"].copy()  # Lọc API

    return prices, catalog, api


def normalize_text(column: pd.Series) -> pd.Series:
    """Normalize Unicode and whitespace in text values.

    Tham so:
        column: Series containing text values to normalize.
    Tra ve:
        Series normalized to NFC with excess whitespace removed.
    Ngoai le:
        AttributeError: If the column lacks string operations.
    """
    # chuyen cot thanh kieu str de tranh truong hop ca cot la Nan
    # (python hieu la float)
    column = column.astype("string")
    column = column.str.normalize("NFC")  # Chuẩn hóa Unicode
    column = column.str.split()  # Tách từ, bỏ khoảng trắng thừa
    column = column.str.join(" ")  # Ghép lại thành chuỗi

    return column


def normalize_uppercase(column: pd.Series) -> pd.Series:
    """Normalize text and convert it to uppercase.

    Tham so:
        column: Series containing text values to normalize.
    Tra ve:
        Normalized uppercase Series.
    Ngoai le:
        AttributeError: If the column lacks string operations.
    """
    column = normalize_text(column)  # Chuẩn hóa chuỗi
    column = column.str.upper()  # Chuyển thành chữ hoa

    return column


def count_normalized_values(before: pd.Series, after: pd.Series) -> int:
    """Count values changed during normalization.

    Tham so:
        before: Series before normalization.
        after: Series after normalization.
    Tra ve:
        Number of non-missing values that changed.
    Ngoai le:
        ValueError: If the two Series have incompatible indexes.
    """
    valid = before.notna() & after.notna()
    changed = before[valid] != after[valid]
    return int(changed.sum())


def convert_data_types(table: pd.DataFrame) -> pd.DataFrame:
    """Convert date, price, and volume columns to required types.

    Tham so:
        table: Price DataFrame with date, OHLC, and volume columns.
    Tra ve:
        New DataFrame with converted types; bad values become NA.
    Ngoai le:
        KeyError: If a required column or config key is missing.
        ProjectError: If load_config reports an invalid config.
    """
    table = table.copy()  # Tránh thay đổi bảng gốc
    config = load_config()  # Đọc cấu hình YAML

    table["date"] = pd.to_datetime(
        table["date"],
        format=config["phan_tich"]["dinh_dang_ngay"],
        errors="coerce",  # Ngày không hợp lệ thành NaT
    )

    numeric_columns = ["open", "high", "low", "close", "volume"]

    for column in numeric_columns:
        # Giá trị sai thành NaN
        table[column] = pd.to_numeric(table[column], errors="coerce")
    return table


def handle_missing_data(
    table: pd.DataFrame, columns: list[str]
) -> pd.DataFrame:
    """Remove rows with missing values in required columns.

    Tham so:
        table: DataFrame to process.
        columns: Required column names that cannot be missing.
    Tra ve:
        DataFrame with rows missing required values removed.
    Ngoai le:
        KeyError: If a specified column is missing.
        ProjectError: If a required column is entirely missing.
    """
    table = table.replace("", pd.NA)  # Đổi chuỗi rỗng thành NA

    for column_name in columns:
        # neu ca bang la cac gia tri NA
        if table[column_name].isna().all():
            raise ProjectError(f"{column_name} toan gia tri thieu.")
    table = table.dropna(subset=columns)  # Loại dòng thiếu

    return table


def count_missing_values(table: pd.DataFrame, columns: list[str]) -> int:
    """Count missing values in the specified columns.

    Tham so:
        table: DataFrame to inspect.
        columns: List of column names to inspect.
    Tra ve:
        Total number of missing cells.
    Ngoai le:
        KeyError: If a specified column is missing.
    """
    return int(table[columns].isna().sum().sum())


def remove_duplicates(
    table: pd.DataFrame, columns: list[str]
) -> pd.DataFrame:
    """Remove exact duplicates and conflicting records on keys.

    Tham so:
        table: DataFrame to process.
        columns: List of columns defining the key.
    Tra ve:
        DataFrame with duplicate and conflicting records removed.
    Ngoai le:
        KeyError: If a key column is missing.
    """
    # Loai cac ban ghi trung hoan toan
    table = table.drop_duplicates(keep="first")

    # Loai toan bo cac ban ghi trung khoa con lai
    # Bổ sung trong trường hợp có xung đột khóa, tại ko có nguồn nào
    # đáng tin cậy thì nên xóa cả 2
    table = table.drop_duplicates(subset=columns, keep=False)

    return table


def find_conflicts(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Find records sharing keys but differing in other columns.

    Tham so:
        table: DataFrame to inspect.
        columns: List of columns defining the key.
    Tra ve:
        DataFrame containing conflicting records.
    Ngoai le:
        KeyError: If a key column is missing.
    """
    table = table.drop_duplicates(keep="first")
    condition = table.duplicated(subset=columns, keep=False)
    return table[condition].copy()


def find_unmatched_tickers(
    prices: pd.DataFrame, catalog: pd.DataFrame, api: pd.DataFrame
) -> pd.DataFrame:
    """Find stock tickers that do not match across data sources.

    Tham so:
        prices: Trading price DataFrame.
        catalog: Mendeley catalog DataFrame.
        api: API catalog DataFrame.
    Tra ve:
        DataFrame of tickers missing from at least one catalog.
    Ngoai le:
        KeyError: If the ticker column is missing.
    """
    # lay rieng mot cot duoi dang dataFrame, xuat hien 1 lan
    # Ko can copy vi khi su dung lenh drop_duplicates thi no da tro
    # thanh mot dataFrame moi
    table = prices[["ticker"]].drop_duplicates()

    # isin: kiem tra ma ko co o nguon danh muc
    table["thieu_mendeley"] = ~table["ticker"].isin(catalog["ticker"])
    table["thieu_api"] = ~table["ticker"].isin(api["ticker"])

    condition = table["thieu_mendeley"] | table["thieu_api"]

    return table[condition]


def merge_data(
    prices: pd.DataFrame, catalog: pd.DataFrame, api: pd.DataFrame
) -> pd.DataFrame:
    """Merge the price, catalog, and API DataFrames on ticker.

    Tham so:
        prices: DataFrame containing stock trading prices.
        catalog: DataFrame containing stock info from Mendeley.
        api: DataFrame containing stock info from the API.
    Tra ve:
        Left-joined DataFrame containing prices and both catalogs.
    Ngoai le:
        KeyError: If a required column is missing.
        pd.errors.MergeError: If a catalog key is not unique.
        ProjectError: If row count changes after merging.
    """
    # Lay nhieu cot nen dung [[]]
    prices = prices[
        ["ticker", "date", "open", "high", "low", "close", "volume"]
    ]
    catalog = catalog[
        ["ticker", "company_history", "industry", "market_history"]
    ]
    api = api[["ticker", "company_api", "sector", "market_api"]]

    # Ghep bang gia voi bang danh muc
    table = prices.merge(
        catalog,  # Bảng cần ghép vào
        on="ticker",  # Ghép dựa trên mã cổ phiếu
        how="left",  # Giữ tất cả dòng của bảng gia
        validate="many_to_one",  # Nhiều phiên ứng với một mã
    )

    # Ghép API
    table = table.merge(api, on="ticker", how="left", validate="many_to_one")

    if len(table) != len(prices):  # kiem tra so dong co thay doi ko
        raise ProjectError("So dong thay doi sau khi ghep.")
    return table


def validate_prices(table: pd.DataFrame) -> pd.DataFrame:
    """Remove rows with invalid prices or trading volumes.

    Tham so:
        table: DataFrame with numeric price and volume columns.
    Tra ve:
        DataFrame with positive OHLCV satisfying OHLC relations.
    Ngoai le:
        KeyError: If a price or volume column is missing.
        TypeError: If values do not support comparison operations.
    """
    # Dk 1 : so luong giao dich phai duong
    valid_volume = table["volume"] > 0

    # Dk2 : Tat ca gia phai duong
    positive_prices = (
        (table["open"] > 0)
        & (table["high"] > 0)
        & (table["low"] > 0)
        & (table["close"] > 0)
    )

    # Dk3 : Gia cao nhat hop le
    valid_high = (
        (table["high"] >= table["open"])
        & (table["high"] >= table["low"])
        & (table["high"] >= table["close"])
    )

    # DK4 : Gia thap nhat hop le
    valid_low = (
        (table["low"] <= table["open"])
        & (table["low"] <= table["high"])
        & (table["low"] <= table["close"])
    )

    condition = valid_volume & positive_prices & valid_high & valid_low
    return table[condition]


def calculate_price_range(table: pd.DataFrame) -> pd.DataFrame:
    """Calculate intraday price range percentage per trading row.

    Tham so:
        table: Validated price DataFrame with positive open price.
    Tra ve:
        New DataFrame with range_pct = 100 * (high - low) / open.
    Ngoai le:
        KeyError: If high, low, or open is missing.
        TypeError: If price columns lack arithmetic operations.
    """
    table = table.copy()

    table["range_pct"] = (table["high"] - table["low"]) / table["open"] * 100

    return table


def collect_removed_rows(
    before: pd.DataFrame, after: pd.DataFrame, reason: str
) -> pd.DataFrame:
    """Identify trading rows removed during filtering.

    Tham so:
        before: DataFrame before filtering.
        after: DataFrame after filtering, keeping original index.
        reason: Reason for removing the trading rows.
    Tra ve:
        DataFrame of removed rows with an additional ly_do column.
    Ngoai le:
        None.
    """
    # lay cac index cua truoc roi kiem tra cac index o sau co trong
    # truoc ko roi nghich dao lai de lay nhung cai bi xoa theo index
    condition = ~before.index.isin(after.index)
    table = before[condition].copy()
    table["ly_do"] = reason

    return table
