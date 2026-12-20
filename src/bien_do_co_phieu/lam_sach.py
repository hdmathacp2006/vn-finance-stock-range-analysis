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
from .ghep_danh_muc import (
    API_JOIN_COLUMNS,
    MENDELEY_JOIN_COLUMNS,
    PRICE_JOIN_COLUMNS,
    CatalogJoiner,
)
from .lop_co_so import CleaningLog, ProjectError, validate_columns


class LamSachDuLieu:
    """Dieu phoi tach nguon, lam sach, ghep va tinh bien do.

    Tham so:
        log: CleaningLog ghi nhan cac moc va so dem.
        rules: CatalogRules loc phien va phan nganh.
        joiner: CatalogJoiner ghep bang gia voi hai danh muc.
    Tra ve:
        Doi tuong LamSachDuLieu.
    Ngoai le:
        ProjectError: Du lieu thieu cot hoac khong con phien hop le.
    """

    def __init__(
        self,
        log: CleaningLog,
        rules: CatalogRules,
        joiner: CatalogJoiner | None = None,
        # Có thể truyền CatalogJoiner hoặc bỏ trống (None -> tự tạo mặc định)
    ) -> None:
        """Khoi tao bo lam sach bang composition voi log, rules va joiner.

        Tham so:
            log: Doi tuong CleaningLog.
            rules: Doi tuong CatalogRules.
            joiner: Doi tuong CatalogJoiner (mac dinh tao moi neu bo trong).
        Tra ve:
            None.
        Ngoai le:
            Khong co ngoai le rieng.
        """
        self.log = log
        self.rules = rules
        # Biểu thức điều nếu người gọi không truyền joiner thì tự tạo đối tượng mặc định
        self.joiner = joiner if joiner is not None else CatalogJoiner()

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
        # Lưu bản sao cột trước khi sửa để đếm chính xác bao nhiêu ô thay đổi
        before = table[column].copy()

        if uppercase:
            table[column] = normalize_uppercase(table[column])  # Dùng cho ticker và tên sàn
        else:
            table[column] = normalize_text(table[column])  # Giữ nguyên chữ hoa/thường

        change_count = count_normalized_values(before, table[column])

        self.log.record_defect("danh_muc_chuan_hoa", change_count)

    def process_data_types(self, prices: pd.DataFrame) -> pd.DataFrame:
        """Ep kieu gia va ngay, ghi so o moi bi loi.

        Tham so:
            prices: DataFrame gia. kiện:

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            KeyError: Thieu cot hoac khoa cau hinh bat buoc.
            ProjectError: So dem loi ep kieu khong hop le.
        """
        columns = ["date", "open", "high", "low", "close", "volume"]

        before = count_missing_values(prices, columns)
        prices = convert_data_types(prices, self.rules.date_format) # Ép Kiểu Dữ Liệu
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

        # Đếm riêng số bản sao giống y hệt mọi cột (trùng hoàn toàn) bị bỏ
        exact = int(table.duplicated(keep="first").sum())
        table = remove_duplicates(table, columns)
        self.log.record_step(step_name + "_trung_het", exact)

        # Các dòng bị loại còn lại chính là các dòng xung đột cùng khóa nhưng khác giá trị
        self.log.record_step(step_name + "_xung_dot", before - len(table) - exact)

        after = len(table)

        self.log.record_defect("ban_ghi_trung", before - after)
        self.log.record_step(step_name, after)

        return table

    def filter_data(
        self,
        table: pd.DataFrame,
        # Tham số là một hàm: nhận vào DataFrame và trả ra DataFrame đã lọc
        filter_func: Callable[[pd.DataFrame], pd.DataFrame],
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
        # Giữ bản sao trước khi lọc để đối chiếu tìm ra chính xác những dòng vừa bị loại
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
        # Ghép tên từng cột với kiểu dữ liệu của cột đó thành bộ lược đồ cố định
        schema = tuple(zip(frame.columns, frame.dtypes.astype(str)))
        # Khởi tạo mã băm SHA-256 từ lược đồ bảng
        digest = hashlib.sha256(repr(schema).encode())
        # Băm tiếp nội dung từng dòng kèm index thành byte để tạo "dấu vân tay" duy nhất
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
        # Kiểm tra mã băm để chắc chắn `before` đúng là bảng gốc đã tạo ra `after`
        if after.attrs.get("source_digest") != self.fingerprint(before):
            raise ProjectError("Bang truoc khong khop voi nguon da lam sach.")
        # Kiểm tra `after` chưa bị sửa nội dung hay mất metadata (ví dụ lưu rồi đọc lại CSV)
        if after.attrs.get("clean_digest") != self.fingerprint(after):
            raise ProjectError("Bang sach da thay doi hoac mat metadata.")
        if "cleaning_stats" not in after.attrs:
            raise ProjectError("Khong tim thay thong ke lam sach.")

        stats = after.attrs["cleaning_stats"]

        # Đảm bảo thống kê là dict và chứa đúng 4 khóa quy định trong CleaningLog
        if not isinstance(stats, dict) or stats.keys() != self.log.stats.keys():
            raise ProjectError("Thong ke lam sach phai co dung bon khoa.")
        # Tạo dict mới và kiểm tra từng bộ đếm phải là số nguyên không âm (không phải bool)
        return {
            key: self.log.parse_non_negative(stats[key], key)
            for key in self.log.stats
        }

    def prepare_prices(self, prices: pd.DataFrame) -> pd.DataFrame:
        """Chuan hoa, ep kieu, loc ngay va khu trung cho bang gia.

        Tham so:
            prices: Bang gia da tach va chuyen o rong thanh NA.
        Tra ve:
            Bang gia sach khoa (ticker, date) san sang de ghep.
        Ngoai le:
            ProjectError: Khi cot bat buoc toan thieu hoac loi so dem.
        """
        # B1 : Chuẩn hóa mã cổ phiếu in hoa trước khi ép kiểu và ghép bảng
        self.normalize_column(prices, "ticker", True)
        self.log.record_step("gia_sau_chuan_hoa", len(prices))
        # B2: Ép kiểu ngày và 5 cột OHLCV
        prices = self.process_data_types(prices)
        # B3: Loại dòng thiếu ở 7 cột bắt buộc của bảng giá
        prices = self.process_missing_data(
            prices, PRICE_JOIN_COLUMNS, "gia_sau_xu_ly_thieu"
        )
        # inclusive="left" giữ nửa khoảng [start_date, end_date): lấy ngày đầu, bỏ đúng ngày cuối
        prices = prices.loc[
            prices["date"].between(
                self.rules.start_date, self.rules.end_date, inclusive="left"
            )
        ].copy()
        self.log.record_step("gia_sau_loc_ngay", len(prices))
        # B4: Khử trùng hoàn toàn và loại xung đột trên khóa (ticker, date)
        return self.process_duplicates(
            prices, ["ticker", "date"], "gia_sau_xu_ly_trung"
        )

    def prepare_catalog(
        self,
        table: pd.DataFrame,
        text_columns: list[str],
        market_column: str,
        prefix: str,
    ) -> pd.DataFrame:
        """Chuan hoa, loai thieu ticker va khu trung mot bang danh muc.

        Tham so:
            table: Bang danh muc Mendeley hoac API da chuyen o rong thanh NA.
            text_columns: Cac cot chu giu nguyen hoa/thuong (ten, nganh).
            market_column: Ten cot san giao dich can viet in hoa.
            prefix: Tien to ten moc ghi vao CleaningLog (mendeley/api).
        Tra ve:
            Bang danh muc co khoa ticker duy nhat.
        Ngoai le:
            ProjectError: Khi cot ticker toan gia tri thieu.
        """
        # Hàm dùng chung cho cả Mendeley và API nhờ truyền tên cột và tiền tố log vào tham số
        self.normalize_column(table, "ticker", True)
        for column in text_columns:
            self.normalize_column(table, column)
        self.normalize_column(table, market_column, True)
        self.log.record_step(f"{prefix}_sau_chuan_hoa", len(table))

        # Chỉ loại dòng thiếu ticker; giữ nguyên NA ở cột ngành để đối soát ở bước sau
        table = self.process_missing_data(
            table, ["ticker"], f"{prefix}_sau_xu_ly_thieu"
        )
        return self.process_duplicates(
            table, ["ticker"], f"{prefix}_sau_xu_ly_trung"
        )

    def prepare_sources(
        self, df: pd.DataFrame
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Tach ba nguon, dem thieu ban dau va chuan bi tung bang truoc khi ghep.

        Tham so:
            df: DataFrame dau vao.
        Tra ve:
            Tuple ba DataFrame (prices, catalog, api).
        Ngoai le:
            ProjectError: Thieu nguon hoac cot khoa bat buoc.
        """
        log = self.log
        # Bước 1: Tách 3 nguồn và kiểm tra đủ cột bắt buộc trên từng bảng
        prices, catalog, api = split_sources(df)

        validate_columns(prices, PRICE_JOIN_COLUMNS, "Bang gia")
        validate_columns(catalog, MENDELEY_JOIN_COLUMNS, "Mendeley")
        validate_columns(api, API_JOIN_COLUMNS, "API")
        log.record_step("bang_gia", len(prices))
        log.record_step("bang_mendeley", len(catalog))
        log.record_step("bang_api", len(api))

        # Regex r"^\s*$" khớp chuỗi rỗng hoặc chỉ toàn khoảng trắng/tab để đổi thành NA
        prices = prices[PRICE_JOIN_COLUMNS].replace(r"^\s*$", pd.NA, regex=True)
        catalog = catalog[MENDELEY_JOIN_COLUMNS].replace(
            r"^\s*$", pd.NA, regex=True
        )
        api = api[API_JOIN_COLUMNS].replace(r"^\s*$", pd.NA, regex=True)

        missing_count = count_missing_values(prices, PRICE_JOIN_COLUMNS)
        missing_count += count_missing_values(catalog, MENDELEY_JOIN_COLUMNS)
        missing_count += count_missing_values(api, API_JOIN_COLUMNS)
        log.record_defect("gia_tri_thieu", missing_count)
        # B2: Làm sạch riêng từng bảng trước khi ghép
        prices = self.prepare_prices(prices)
        catalog = self.prepare_catalog(
            catalog, ["company_history", "industry"], "market_history", "mendeley"
        )
        api = self.prepare_catalog(
            api, ["company_api", "sector"], "market_api", "api"
        )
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

        # Xóa sạch log cũ để không bị cộng dồn nếu gọi lại process() trên cùng đối tượng
        self.log.reset()
        log = self.log
        log.record_step("du_lieu_ban_dau", len(df))
        # Ghi chú: khuyết tật ngoài khoảng ngày chỉ ghi nhận ở bước nạp, không cộng lặp ở đây

        prices, catalog, api = self.prepare_sources(df)
        # B3: Ghép trái 3 bảng và lấy kèm danh sách mã không khớp (bảng B5)
        table, unmatched_tickers = self.joiner.join_and_audit(
            prices, catalog, api
        )
        log.record_step("sau_ghep", len(table))

        # B4: Kiểm tra giá OHLC và khối lượng hợp lệ trước khi lọc sàn/ngành
        table, invalid_prices = self.filter_data(
            table, validate_prices, "gia_hoac_khoi_luong_khong_hop_le", "sau_kiem_tra_gia"
        )
        removed = [invalid_prices]
        # B5: Tách riêng từng lý do thiếu nhãn sàn hoặc nhãn ngành để dễ đối soát ở bảng B6
        for column, reason in (
            ("market_history", "thieu_san_mendeley"),
            ("market_api", "thieu_san_hugging_face"),
            ("industry", "thieu_nhan_nganh_mendeley"),
            ("sector", "thieu_nhan_nganh_hugging_face"),
        ):
            # lambda tạo hàm lọc ngắn gọn tại chỗ, giữ các dòng mà cột đang xét không bị NA
            table, rows = self.filter_data(
                table, lambda frame: frame.loc[frame[column].notna()], reason, f"sau_{reason}"
            )
            removed.append(rows)
        # .eq() so sánh bằng nhau an toàn với NA: chỉ giữ các mã có hai nguồn ghi cùng một sàn
        table, conflicting = self.filter_data(
            table,
            lambda frame: frame.loc[frame["market_history"].eq(frame["market_api"])],
            "san_khong_khop",
            "sau_doi_chieu_san",
        )
        # Lọc các sàn nằm trong phạm vi nghiên cứu và phân nhóm tài chính ca_hai / chi_mot
        table, excluded_stocks = self.filter_data(
            table, self.rules.filter_stocks, "san_ngoai_pham_vi", "sau_loc"
        )
        table, excluded_groups = self.filter_data(
            table, self.rules.classify_stocks, "khong_thuoc_tai_chinh", "sau_phan_nhom"
        )
        # Dấu * giải nén danh sách `removed` để nối phẳng cùng 3 bảng dòng bị loại còn lại
        removed_rows = pd.concat(
            [*removed, conflicting, excluded_stocks, excluded_groups], ignore_index=True
        )
        removed_rows = removed_rows[["ticker", "date", "ly_do"]]
        # B6 : Tính biên độ phần trăm trong phiên và kiểm tra bảng không rỗng
        table = calculate_price_range(table)
        if table.empty:
            raise ProjectError("Khong con phien giao dich hop le sau khi lam sach.")
        log.record_step("sau_tinh_bien_do", len(table))

        # B7 : Chọn đúng 13 cột đầu ra theo thứ tự chuẩn
        output_columns = [
            "ticker", "date", "open", "high", "low", "close", "volume",
            "market", "group", "subgroup", "range_pct", "industry", "sector",
        ]
        table = table[output_columns].copy()
        # Lưu mã băm và nhật ký vào ngăn phụ table.attrs (không làm thay đổi số cột bảng sạch)
        table.attrs["source_digest"] = self.fingerprint(df)
        table.attrs["clean_digest"] = self.fingerprint(table)
        table.attrs["cleaning_steps"] = log.steps
        table.attrs["cleaning_stats"] = log.stats
        # to_dict("records") đổi mỗi dòng thành một dict để dễ xuất ra file kiểm toán B5/B6
        table.attrs["ma_khong_khop"] = unmatched_tickers.to_dict("records")
        table.attrs["phien_bi_loai"] = removed_rows.to_dict("records")
        return table


def lam_sach(df: pd.DataFrame) -> pd.DataFrame:
    """Lam sach va ghep ba nguon du lieu.

    Tham so:
        df: DataFrame dau vao.
    Tra ve:
        DataFrame ket qua.
    Ngoai le:
        ProjectError: Thieu nguon, cot bat buoc, trung khoa hoac rong.
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
    """
    #  đọc cấu hình rồi giao toàn bộ việc xử lý cho lớp LamSachDuLieu
    config = load_config()["phan_tich"]
    cleaner = LamSachDuLieu(CleaningLog(), CatalogRules(config), CatalogJoiner())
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
    # giao việc kiểm tra mã băm và 4 khóa đếm cho get_statistics()
    config = load_config()["phan_tich"]
    cleaner = LamSachDuLieu(CleaningLog(), CatalogRules(config), CatalogJoiner())
    return cleaner.get_statistics(truoc, sau)
