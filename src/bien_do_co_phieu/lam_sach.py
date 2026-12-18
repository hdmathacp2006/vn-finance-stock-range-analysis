"""Dieu phoi lam sach, ghep nguon va tinh bien do phien."""
import hashlib
from collections.abc import Callable

import pandas as pd

from .bo_tro_lam_sach import (
    CatalogRules,
    calculate_price_range,
    collect_removed_rows,
    convert_data_types,
    count_missing_values,
    count_normalized_values,
    find_unmatched_tickers,
    merge_data,
    normalize_text,
    normalize_uppercase,
    remove_duplicates,
    split_sources,
    validate_prices,
)
from .bo_tro_lam_sach import (
    handle_missing_data as handle_missing_data,
)
from .cau_hinh import load_config
from .lop_co_so import CleaningLog, ProjectError, validate_columns


class LamSachDuLieu:
    """Dieu phoi tach nguon, lam sach, ghep va tinh bien do.

    Tham so:
        log: CleaningLog ghi nhan cac moc va so dem.
        rules: CatalogRules loc phien va phan nganh.

    Tra ve:
        Doi tuong LamSachDuLieu.

    Ngoai le:
        ProjectError: Du lieu thieu cot hoac khong con phien hop le.
    """

    def __init__(self, log: CleaningLog, rules: CatalogRules) -> None:
        """Khoi tao bo lam sach bang composition voi log va rules.

        Tham so:
            log: Doi tuong CleaningLog.
            rules: Doi tuong CatalogRules.

        Tra ve:
            None.

        Ngoai le:
            Khong co ngoai le rieng.
        """

        self.log = log
        self.rules = rules

    def normalize_column(
        self, table: pd.DataFrame, column: str, uppercase: bool = False
    ) -> None:
        """Chuan hoa cot du lieu va ghi so gia tri thay doi.

        Tham so:
            table: DataFrame can xu ly.
            column: Cot can xu ly.
            uppercase: Co chuyen sang chu hoa.

        Tra ve:
            None.

        Ngoai le:
            KeyError: Thieu cot hoac khoa cau hinh bat buoc.
        """

        before = table[column].copy()

        if uppercase:
            table[column] = normalize_uppercase(table[column])
        else:
            table[column] = normalize_text(table[column])

        change_count = count_normalized_values(before, table[column])

        self.log.record_defect("danh_muc_chuan_hoa", change_count)

    def process_data_types(self, prices: pd.DataFrame) -> pd.DataFrame:
        """Ep kieu gia va ngay, ghi so o moi bi loi.

        Tham so:
            prices: DataFrame gia.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            KeyError: Thieu cot hoac khoa cau hinh bat buoc.
            ProjectError: So dem loi ep kieu khong hop le.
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
        """Loai dong thieu cot bat buoc va ghi so dem.

        Tham so:
            table: DataFrame can xu ly.
            columns: Danh sach cot can kiem tra.
            step_name: Ten moc xu ly.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            KeyError: Thieu cot hoac khoa cau hinh bat buoc.
            ProjectError: Cot bat buoc khong co gia tri nao.
        """

        table = handle_missing_data(table, columns)

        self.log.record_step(step_name, len(table))

        return table

    def process_duplicates(
        self, table: pd.DataFrame, columns: list[str], step_name: str
    ) -> pd.DataFrame:
        """Loai dong trung va khoa xung dot, ghi so dem.

        Tham so:
            table: DataFrame can xu ly.
            columns: Danh sach cot can kiem tra.
            step_name: Ten moc xu ly.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            KeyError: Thieu cot hoac khoa cau hinh bat buoc.
        """

        before = len(table)

        exact = int(table.duplicated(keep="first").sum()) # so ban giong nhau y het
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
        # chuyen vao 1 ham, [[kieu dau vao],kieu dau ra] 
        removal_reason: str,
        step_name: str,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Loc bang theo quy tac va ghi lai dong bi loai.

        Tham so:
            table: DataFrame can xu ly.
            filter_func: Ham loc DataFrame.
            removal_reason: Nhan ly do loai.
            step_name: Ten moc xu ly.

        Tra ve:
            tuple[pd.DataFrame, pd.DataFrame].

        Ngoai le:
            KeyError: Thieu cot hoac khoa cau hinh bat buoc.
            TypeError: Kieu du lieu khong phu hop phep bien doi.
        """

        original_table = table.copy()
        filtered_table = filter_func(table)

        removed_rows = collect_removed_rows(
            original_table, filtered_table, removal_reason
        )

        self.log.record_step(step_name, len(filtered_table))
        return filtered_table, removed_rows

    @staticmethod
    def fingerprint(frame: pd.DataFrame) -> str:
        """Tinh ma bam cua cau truc, thu tu va noi dung bang.

        Tham so:
            frame: Bang du lieu can nhan dien.

        Tra ve:
            Ma bam SHA-256 cua bang, khong tinh metadata trong attrs.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        schema = tuple(zip(frame.columns, frame.dtypes.astype(str)))
        digest = hashlib.sha256(repr(schema).encode())
        digest.update(pd.util.hash_pandas_object(frame, index=True).values.tobytes())
        return digest.hexdigest()

    def get_statistics(self, before: pd.DataFrame, after: pd.DataFrame) -> dict[str, int]:
        """Doc va kiem tra cac khoa thong ke lam sach.

        Tham so:
            before: Bang nguon cua lan lam sach.
            after: Bang sach con nguyen attrs.

        Tra ve:
            Bon bo dem khuyet tat cua dung cap bang.

        Ngoai le:
            ProjectError: Sai cap bang, thieu attrs hoac bo dem khong hop le.
        """

        validate_columns(before, ["nguon", "ticker"], "Bang truoc lam sach")
        validate_columns(after, ["ticker", "date", "range_pct"], "Bang sau lam sach")
        if after.attrs.get("source_digest") != self.fingerprint(before):
            raise ProjectError("Bang truoc khong khop voi nguon da lam sach.")
        if after.attrs.get("clean_digest") != self.fingerprint(after):
            raise ProjectError("Bang sach da thay doi hoac mat metadata.")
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
        """Chuan hoa tung nguon truoc khi kiem tra khoa duy nhat.

        Tham so:
            df: DataFrame dau vao.

        Tra ve:
            Tuple ba DataFrame.

        Ngoai le:
            ProjectError: Thieu nguon hoac cot khoa bat buoc.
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
        # Ham cong khai lam_sach cung phai tuan thu cua so ngay cau hinh.
        prices = prices.loc[prices["date"].between(
            self.rules.start_date, self.rules.end_date, inclusive="left"
        )].copy()
        log.record_step("gia_sau_loc_ngay", len(prices))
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
        """Chay quy trinh lam sach, ghep, loc va tinh bien do phien.

        Tham so:
            df: DataFrame dau vao.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Nguon sai, khoa loi hoac khong con phien hop le.
            KeyError: Thieu cot hoac khoa cau hinh bat buoc.
            pd.errors.MergeError: Khoa ticker ben danh muc khong duy nhat.
            AttributeError: Doi tuong khong ho tro thao tac tren cot.
            TypeError: Kieu du lieu khong phu hop phep bien doi.
        """
        validate_columns(df, ["nguon", "ticker"], "Du lieu dau vao")

        # Khoi tao nhat ky cho moi lan goi, ke ca khi tai su dung doi tuong.
        self.log.reset()
        log = self.log
        log.record_step("du_lieu_ban_dau", len(df))
        # Chi buoc nap ghi khuyet tat cua phien nam ngoai khoang ngay.

        prices, catalog, api = self.prepare_sources(df)
        # Buoc 6: Ghep du lieu
        unmatched_tickers = find_unmatched_tickers(prices, catalog, api)

        table = merge_data(prices, catalog, api)
        log.record_step("sau_ghep", len(table))

        table, invalid_prices = self.filter_data(
            table, validate_prices, "gia_hoac_khoi_luong_khong_hop_le", "sau_kiem_tra_gia"
        )
        removed = [invalid_prices]
        for column, reason in (
            ("market_history", "thieu_san_mendeley"),
            ("market_api", "thieu_san_hugging_face"),
            ("industry", "thieu_nhan_nganh_mendeley"),
            ("sector", "thieu_nhan_nganh_hugging_face"),
        ):
            table, rows = self.filter_data(
                table, lambda frame: frame.loc[frame[column].notna()], reason, f"sau_{reason}"
            )
            removed.append(rows)
        table, conflicting = self.filter_data(
            table,
            lambda frame: frame.loc[frame["market_history"].eq(frame["market_api"])],
            "san_khong_khop",
            "sau_doi_chieu_san",
        )
        table, excluded_stocks = self.filter_data(
            table, self.rules.filter_stocks, "san_ngoai_pham_vi", "sau_loc"
        )
        table, excluded_groups = self.filter_data(
            table, self.rules.classify_stocks, "khong_thuoc_tai_chinh", "sau_phan_nhom"
        )
        removed_rows = pd.concat(
            [*removed, conflicting, excluded_stocks, excluded_groups], ignore_index=True
        )
        removed_rows = removed_rows[["ticker", "date", "ly_do"]]
        # Buoc 10: Tinh bien do
        table = calculate_price_range(table)
        if table.empty:
            raise ProjectError("Khong con phien giao dich hop le sau khi lam sach.")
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
            "industry",
            "sector",
        ]
<<<<<<< HEAD
        industries = (
            table.drop_duplicates("ticker").set_index("ticker")["industry"].to_dict()
        )
        #moi ma giu mot dong , lay ticker lam index (key) , lay cot industry (value)
        # to_dict() doi thanh dang dict {ticker : industry}
        
=======
>>>>>>> origin/main
        table = table[output_columns].copy()

        # Luu nhat ky lam sach
        table.attrs["source_digest"] = self.fingerprint(df)
        table.attrs["clean_digest"] = self.fingerprint(table)
        table.attrs["cleaning_steps"] = log.steps
        table.attrs["cleaning_stats"] = log.stats
        table.attrs["ma_khong_khop"] = unmatched_tickers.to_dict(
            "records"
        )  # chuyen dataframe thanh cac dict luu trong attrs
        table.attrs["phien_bi_loai"] = removed_rows.to_dict("records")
        return table


def lam_sach(df: pd.DataFrame) -> pd.DataFrame:
    """Lam sach va ghep ba nguon du lieu.

    Tham so:
        df: DataFrame dau vao.

    Tra ve:
        DataFrame ket qua.

    Ngoai le:
        ProjectError: Thieu nguon, cot bat buoc hoac khong con phien hop le.
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
        pd.errors.MergeError: Khoa ticker ben danh muc khong duy nhat.
    """

    config = load_config()["phan_tich"]
    log = CleaningLog()
    rules = CatalogRules(config)

    cleaner = LamSachDuLieu(log, rules)
    return cleaner.process(df)


def thong_ke_lam_sach(truoc: pd.DataFrame, sau: pd.DataFrame) -> dict[str, int]:
    """Lay so dem kiem toan cua qua trinh lam sach.

    Tham so:
        truoc: DataFrame goc khong thay doi noi dung hay thu tu.
        sau: Ket qua lam_sach(truoc) con giu attrs, chua luu va doc lai CSV.

    Tra ve:
        dict[str, int].

    Ngoai le:
        ProjectError: Hai bang khong khop, mat attrs hoac bo dem sai.
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
    """

    config = load_config()["phan_tich"]
    log = CleaningLog()
    rules = CatalogRules(config)

    cleaner = LamSachDuLieu(log, rules)

    return cleaner.get_statistics(truoc, sau)
