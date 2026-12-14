from collections.abc import Callable
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import ProjectError
from .lop_co_so import CleaningLog
from .lop_co_so import validate_columns

from .bo_tro_lam_sach import (
    split_sources,
    normalize_text,
    normalize_uppercase,
    count_normalized_values,
    convert_data_types,
    handle_missing_data,
    count_missing_values,
    remove_duplicates,
    find_unmatched_tickers,
    merge_data,
    validate_prices,
    calculate_price_range,
    collect_removed_rows,
)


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


class LamSachDuLieu:
    """Coordinate the stock data cleaning pipeline.

    Tham so:
        log: Per-run audit counters.
        rules: Classification and date rules.
    Tra ve:
        LamSachDuLieu instance.
    Ngoai le:
        None.
    """

    def __init__(self, log: CleaningLog, rules: CatalogRules) -> None:
        """Initialize the data cleaning object.

        Tham so:
            log: Object responsible for managing the cleaning log.
            rules: Object responsible for stock filtering rules.
        Tra ve:
            None.
        Ngoai le:
            No custom exceptions.
        """

        self.log = log
        self.rules = rules

    def normalize_column(
        self, table: pd.DataFrame, column: str, uppercase: bool = False
    ) -> None:
        """Normalize a data column and log the changes.

        Tham so:
            table: DataFrame to normalize.
            column: Name of the column to normalize.
            uppercase: Whether to convert text to uppercase.
        Tra ve:
            None. The input DataFrame is modified in place.
        Ngoai le:
            KeyError: If the column is missing.
        """

        before = table[column].copy()

        if uppercase:
            table[column] = normalize_uppercase(table[column])
        else:
            table[column] = normalize_text(table[column])

        change_count = count_normalized_values(before, table[column])

        self.log.record_defect("danh_muc_chuan_hoa", change_count)

    def process_data_types(self, prices: pd.DataFrame) -> pd.DataFrame:
        """Convert data types and record the number of invalid values.

        Tham so:
            prices: DataFrame containing trading prices.
        Tra ve:
            A price DataFrame with converted data types.
        Ngoai le:
            KeyError: If a required column is missing.
            ProjectError: If the configuration is invalid.
        """

        columns = ["date", "open", "high", "low", "close", "volume"]

        before = count_missing_values(prices, columns)
        prices = convert_data_types(prices, self.rules.date_format)
        after = count_missing_values(prices, columns)

        self.log.record_defect("kieu_sai", after - before)
        self.log.record_step("sau_chuyen_kieu", len(prices))

        return prices

    def process_missing_data(
        self, table: pd.DataFrame, columns: list[str], step_name: str
    ) -> pd.DataFrame:
        """Remove rows with missing required values and log the results.

        Tham so:
            table: DataFrame to process.
            columns: List of columns that must not contain missing values.
            step_name: Name of the step to record in the log.
        Tra ve:
            A DataFrame with rows missing required values removed.
        Ngoai le:
            KeyError: If a required column is missing.
            ProjectError: If a required column contains only missing values.
        """

        table = handle_missing_data(table, columns)

        self.log.record_step(step_name, len(table))

        return table

    def process_duplicates(
        self, table: pd.DataFrame, columns: list[str], step_name: str
    ) -> pd.DataFrame:
        """Remove duplicate and conflicting records and log the results.

        Tham so:
            table: DataFrame to process.
            columns: List of columns defining the key.
            step_name: Name of the step to record in the log.
        Tra ve:
            A DataFrame with duplicate and conflicting records removed.
        Ngoai le:
            KeyError: If a key column is missing.
        """

        before = len(table)

        exact = int(table.duplicated().sum())
        table = remove_duplicates(table, columns)
        self.log.record_step(step_name + "_trung_het", exact)
        self.log.record_step(step_name + "_xung_dot", before - len(table) - exact)

        after = len(table)

        self.log.record_defect("ban_ghi_trung", before - after)
        self.log.record_step(step_name, after)

        return table

    def filter_data(
        self,
        table: pd.DataFrame,
        filter_func: Callable[[pd.DataFrame], pd.DataFrame],
        removal_reason: str,
        step_name: str,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Filter the data and record the removed rows.

        Tham so:
            table: DataFrame to filter.
            filter_func: Filtering function that preserves the original index.
            removal_reason: Reason for removing trading rows.
            step_name: Name of the step to record in the log.
        Tra ve:
            A tuple containing the filtered DataFrame and the removed rows.
        Ngoai le:
            KeyError: If a column required by the filtering function is missing.
            TypeError: If filter_func cannot be called correctly.
        """

        original_table = table.copy()
        filtered_table = filter_func(table)

        removed_rows = collect_removed_rows(
            original_table, filtered_table, removal_reason
        )

        self.log.record_step(step_name, len(filtered_table))
        return filtered_table, removed_rows

    def get_statistics(self, after: pd.DataFrame) -> dict[str, int]:
        """Read and validate the cleaning statistics keys.

        Tham so:
            after: DataFrame after cleaning.
        Tra ve:
            A copy of the cleaning statistics dictionary.
        Ngoai le:
            ProjectError: If statistics or required statistics keys are missing.
        """

        if "cleaning_stats" not in after.attrs:
            raise ProjectError("Khong tim thay thong ke lam sach.")

        stats = after.attrs["cleaning_stats"]

        if not isinstance(stats, dict) or stats.keys() != self.log.stats.keys():
            raise ProjectError("Thong ke lam sach phai co dung bon khoa.")
        return {
            key: self.log.parse_non_negative(stats[key], key)
            for key in self.log.stats
        }

    def prepare_sources(
        self, df: pd.DataFrame
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Normalize each source before enforcing its unique key.

        Tham so:
            df: Combined source records.
        Tra ve:
            Price, catalog and API tables, in that order.
        Ngoai le:
            ProjectError: Invalid source data.
        """
        log = self.log
        # Buoc 1: Tach nguon
        prices, catalog, api = split_sources(df)
        price_columns = ["ticker", "date", "open", "high", "low", "close", "volume"]
        mendeley_columns = ["ticker", "company_history", "industry", "market_history"]
        api_columns = ["ticker", "company_api", "sector", "market_api"]

        validate_columns(prices, price_columns, "Bang gia")
        validate_columns(catalog, mendeley_columns, "Mendeley")
        validate_columns(api, api_columns, "API")

        log.record_step("bang_gia", len(prices))
        log.record_step("bang_mendeley", len(catalog))
        log.record_step("bang_api", len(api))

        prices = prices[price_columns].replace(
            r"^\s*$", pd.NA, regex=True
        )  # chuyen cac ki tu chuoi rong , khoang trang thanh NA
        catalog = catalog[mendeley_columns].replace(r"^\s*$", pd.NA, regex=True)
        api = api[api_columns].replace(r"^\s*$", pd.NA, regex=True)

        missing_count = count_missing_values(prices, price_columns)
        missing_count += count_missing_values(catalog, mendeley_columns)
        missing_count += count_missing_values(api, api_columns)

        log.record_defect("gia_tri_thieu", missing_count)

        # Buoc 2: Chuan hoa cot de ghep bang
        for table in [prices, catalog, api]:
            self.normalize_column(table, "ticker", True)

        # Chuan hoa Mendeley
        for column in ["company_history", "industry"]:
            self.normalize_column(catalog, column)

        # Chuan hoa API
        for column in ["company_api", "sector"]:
            self.normalize_column(api, column)

        # Chuan hoa san giao dich
        self.normalize_column(catalog, "market_history", True)

        self.normalize_column(api, "market_api", True)

        log.record_step("gia_sau_chuan_hoa", len(prices))
        log.record_step("mendeley_sau_chuan_hoa", len(catalog))
        log.record_step("api_sau_chuan_hoa", len(api))

        # Buoc 3: Chuyen kieu du lieu
        prices = self.process_data_types(prices)

        # Buoc 4: Xu ly du lieu thieu
        prices = self.process_missing_data(prices, price_columns, "gia_sau_xu_ly_thieu")
        catalog = self.process_missing_data(
            catalog, ["ticker"], "mendeley_sau_xu_ly_thieu"
        )
        api = self.process_missing_data(api, ["ticker"], "api_sau_xu_ly_thieu")

        # Buoc 5: Xu ly trung lap
        prices = self.process_duplicates(
            prices, ["ticker", "date"], "gia_sau_xu_ly_trung"
        )

        catalog = self.process_duplicates(
            catalog, ["ticker"], "mendeley_sau_xu_ly_trung"
        )

        api = self.process_duplicates(api, ["ticker"], "api_sau_xu_ly_trung")

        return prices, catalog, api

    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean and merge stock data from three sources.

        Tham so:
            df: Combined DataFrame containing prices, Mendeley, and API data.
        Tra ve:
            A cleaned DataFrame with 11 columns and the row count after
            each step recorded in attrs["cleaning_steps"].
        Ngoai le:
            ProjectError: If the configuration or data is invalid.
            KeyError: If a required column or configuration key is missing.
            pd.errors.MergeError: If a catalog key is not unique.
            AttributeError: If a column does not support string operations.
            TypeError: If values do not support arithmetic or comparison operations.
        """
        validate_columns(df, ["nguon", "ticker"], "Du lieu dau vao")

        # Khoi tao nhat ky
        log = self.log
        log.record_step("du_lieu_ban_dau", len(df))
        # Out-of-window diagnostics belong to ingestion only.

        prices, catalog, api = self.prepare_sources(df)
        # Buoc 6: Ghep du lieu
        unmatched_tickers = find_unmatched_tickers(prices, catalog, api)

        table = merge_data(prices, catalog, api)
        log.record_step("sau_ghep", len(table))

        # Buoc 7 : Loc co phieu
        table, excluded_stocks = self.filter_data(
            table, self.rules.filter_stocks, "khong_dat_dieu_kien_loc", "sau_loc"
        )

        # Buoc 8 : Phan Nhom
        table, excluded_groups = self.filter_data(
            table, self.rules.classify_stocks, "khong_thuoc_tai_chinh", "sau_phan_nhom"
        )

        # Buoc 9 : Kiem tra gia
        table, invalid_prices = self.filter_data(
            table,
            validate_prices,
            "gia_hoac_khoi_luong_khong_hop_le",
            "sau_kiem_tra_gia",
        )

        removed_rows = pd.concat(
            [excluded_stocks, excluded_groups, invalid_prices], ignore_index=True
        )  # ket noi thanh 1 dataframe , danh index lai

        removed_rows = removed_rows[["ticker", "date", "ly_do"]]
        # Buoc 10: Tinh bien do
        table = calculate_price_range(table)
        log.record_step("sau_tinh_bien_do", len(table))

        # Buoc 11: Chon cac cot dau ra
        output_columns = [
            "ticker",
            "date",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "market",
            "group",
            "subgroup",
            "range_pct",
        ]
        industries = (
            table.drop_duplicates("ticker").set_index("ticker")["industry"].to_dict()
        )
        table = table[output_columns].copy()
        table.attrs["industries"] = industries

        # Luu nhat ky lam sach
        table.attrs["cleaning_steps"] = log.steps
        table.attrs["cleaning_stats"] = log.stats
        table.attrs["ma_khong_khop"] = unmatched_tickers.to_dict(
            "records"
        )  # chuyen dataframe thanh cac dict luu trong attrs
        table.attrs["phien_bi_loai"] = removed_rows.to_dict("records")
        return table


def lam_sach(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and merge stock data.

    Tham so:
        df: Combined DataFrame from three sources.
    Tra ve:
        A cleaned DataFrame with 11 columns and statistics stored in attrs.
    Ngoai le:
        ProjectError: If the data or configuration is invalid.
        KeyError: If a required column or configuration key is missing.
        pd.errors.MergeError: If a catalog key is not unique.
    """

    config = load_config()["phan_tich"]
    log = CleaningLog()
    rules = CatalogRules(config)

    cleaner = LamSachDuLieu(log, rules)
    return cleaner.process(df)


def thong_ke_lam_sach(truoc: pd.DataFrame, sau: pd.DataFrame) -> dict[str, int]:
    """Retrieve statistics recorded during data cleaning.

    Tham so:
        truoc: DataFrame before cleaning, retained for the required public interface.
        sau: DataFrame after cleaning.
    Tra ve:
        A dictionary containing counts for the four types of data defects.
    Ngoai le:
        ProjectError: If statistics are missing or the configuration is invalid.
        KeyError: If a required configuration key is missing.
    """

    config = load_config()["phan_tich"]
    log = CleaningLog()
    rules = CatalogRules(config)

    cleaner = LamSachDuLieu(log, rules)

    return cleaner.get_statistics(sau)
