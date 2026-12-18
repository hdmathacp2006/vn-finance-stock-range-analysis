"""Cleaning operations shared by the pipeline."""

import numpy as np
import pandas as pd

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


def convert_data_types(table: pd.DataFrame, date_format: str) -> pd.DataFrame:
    """Convert date, price, and volume columns to required types.

    Tham so:
        table: Price DataFrame with date, OHLC, and volume columns.
        date_format: Source date format from the selected configuration.
    Tra ve:
        New DataFrame with converted types; bad values become NA.
    Ngoai le:
        KeyError: If a required column or config key is missing.
    """
    table = table.copy()  # Tránh thay đổi bảng gốc

    table["date"] = pd.to_datetime(
        table["date"],
        format=date_format,
        errors="coerce",  # Ngày không hợp lệ thành NaT
    )

    numeric_columns = ["open", "high", "low", "close", "volume"]

    for column in numeric_columns:
        # Giá trị sai thành NaN
        values = pd.to_numeric(table[column], errors="coerce")
        table[column] = values.where(np.isfinite(values)) # thay cac gia tri inf,-inf thanh NaN
    return table


def handle_missing_data(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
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


def remove_duplicates(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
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
    table = prices[["ticker"]].drop_duplicates(keep="first")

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
    prices = prices[["ticker", "date", "open", "high", "low", "close", "volume"]]
    catalog = catalog[["ticker", "company_history", "industry", "market_history"]]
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


class CatalogRules:
    """Manage filtering and classification rules for financial stocks.

    Tham so:
        config: Market and industry rules from phan_tich.
    Tra ve:
        CatalogRules instance.
    Ngoai le:
        KeyError: Missing classification rule.
    """

    def __init__(self, config: dict) -> None:
        """Initialize the rules from the configuration.

        Tham so:
            config: Dictionary containing the analysis rules.
        Tra ve:
            None.
        Ngoai le:
            KeyError: If a required configuration key is missing.
        """

        self.date_format = config["dinh_dang_ngay"]
        self.markets = config["thi_truong"]
        self.finance_industries = config["nganh_tai_chinh"]
        self.finance_sector = config["sector_tai_chinh"]

    def filter_stocks(self, table: pd.DataFrame) -> pd.DataFrame:
        """Filter stocks by matching exchanges, valid exchanges, and complete industry information.

        Tham so:
            table: DataFrame obtained by merging the three sources.
        Tra ve:
            A DataFrame containing only rows that satisfy all three filtering conditions.
        Ngoai le:
            KeyError: If a required column or configuration key is missing.
        """

        table = table.replace("", pd.NA)  # Xu ly chuoi rong
        # Dk1 : Cung san
        # Chi giu nhung san ma nguon medeley va api deu ghi cung mot san giao dich 
        # tai moi san co bien do san khac nhau
        same_market = table["market_history"] == table["market_api"]

        # DK2 : San Hop Le
        valid_market = table["market_history"].isin(self.markets)

        # DK3 : du thong tin nganh
        has_industry = table["industry"].notna() & table["sector"].notna()

        condition = same_market & valid_market & has_industry
        return table[condition]

    def classify_stocks(self, table: pd.DataFrame) -> pd.DataFrame:
        """Retain and classify tickers identified as financial stocks by one or both sources.

        Tham so:
            table: Stock DataFrame filtered by exchange and industry information.
        Tra ve:
            A DataFrame with group, subgroup, and market columns added,
            excluding rows classified as non-financial by both sources.
        Ngoai le:
            KeyError: If a required column or configuration key is missing.
        """

        table = table.copy()

        # kiem tra co phieu co thuoc tai chinh ko
        finance_mendeley = table["industry"].isin(self.finance_industries)
        finance_api = table["sector"] == self.finance_sector
        # tai chinh co 4 gia tri dc chap nhan nen sai isin , api thi chi co 1 la finance

        table["group"] = pd.NA
        table["subgroup"] = pd.NA
        # Cả hai nguồn đều xếp vào ngành tài chính
        both_sources = finance_mendeley & finance_api

        # Chỉ nguồn Mendeley xếp vào tài chính
        mendeley_only = finance_mendeley & ~finance_api

        # Chỉ nguồn API xếp vào tài chính
        api_only = ~finance_mendeley & finance_api

        # Dua vao bang group
        table.loc[both_sources, "group"] = "ca_hai"
        table.loc[mendeley_only | api_only, "group"] = "chi_mot"

        # Dua vao bang subgroup
        table.loc[both_sources, "subgroup"] = "ca_hai"
        table.loc[mendeley_only, "subgroup"] = "chi_mendeley"
        table.loc[api_only, "subgroup"] = "chi_hugging_face"

        table["market"] = table["market_history"]  # lay = bang["market_api"] cung dc

        return table.dropna(subset=["group"])  # loai nhung dong ko co trong bang
