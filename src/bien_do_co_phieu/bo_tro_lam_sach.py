"""Cac thao tac lam sach dung chung trong pipeline."""
import numpy as np
import pandas as pd

from .ghep_danh_muc import CatalogJoiner
from .lop_co_so import ProjectError


def split_sources(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Tach DataFrame theo cot nguon thanh ba bang gia, Mendeley va API; khong sua bang goc.

    Tham so:
        df: DataFrame dau vao.

    Tra ve:
        Tuple ba DataFrame.

    Ngoai le:
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
        ProjectError: Nhan nguon khac gia, mendeley, api hoac bi thieu.
    """
    # Đảm bảo toàn bộ giá trị ở cột nguon chỉ thuộc đúng 3 nhãn cho phép
    if not df["nguon"].isin(["gia", "mendeley", "api"]).all():
        raise ProjectError("Cot nguon chua nhan khong hop le.")
    # Tách từng nguồn kèm .copy() để thao tác sau không làm thay đổi df gốc
    prices = df[df["nguon"] == "gia"].copy()
    catalog = df[df["nguon"] == "mendeley"].copy()  # Lọc danh mục Mendeley
    api = df[df["nguon"] == "api"].copy()  # Lọc danh mục API

    return prices, catalog, api


def normalize_text(column: pd.Series) -> pd.Series:
    """Chuan hoa Unicode NFC va loai khoang trang thua, giu gia tri thieu.

    Tham so:
        column: Cot can xu ly.

    Tra ve:
        Series ket qua.

    Ngoai le:
        AttributeError: Doi tuong khong ho tro thao tac tren cot.
    """
    # Ép sang kiểu "string" để tránh lỗi khi cả cột toàn NaN (pandas hiểu mặc định là float)
    column = column.astype("string")
    # Đưa dấu tiếng Việt về cùng dạng mã dựng sẵn NFC để so sánh chuỗi chính xác
    column = column.str.normalize("NFC")
    column = column.str.split()  # Cắt theo khoảng trắng, bỏ dấu cách thừa ở đầu/cuối/giữa
    column = column.str.join(" ")  # Ghép lại các từ bằng đúng một dấu cách

    return column


def normalize_uppercase(column: pd.Series) -> pd.Series:
    """Chuan hoa chuoi NFC, khoang trang va viet hoa.

    Tham so:
        column: Cot can xu ly.

    Tra ve:
        Series ket qua.

    Ngoai le:
        AttributeError: Doi tuong khong ho tro thao tac tren cot.
    """
    column = normalize_text(column)
    column = column.str.upper()

    return column


def count_normalized_values(before: pd.Series, after: pd.Series) -> int:
    """Dem so gia tri khong thieu da thay doi sau chuan hoa.

    Tham so:
        before: Du lieu truoc xu ly.
        after: Du lieu sau xu ly.

    Tra ve:
        So nguyen.

    Ngoai le:
        ValueError: Hai Series khac chi muc.
    """
    valid = before.notna() & after.notna()
    changed = before[valid] != after[valid]
    return int(changed.sum())  # Cộng tổng các giá trị True để ra số ô thay đổi


def convert_data_types(table: pd.DataFrame, date_format: str) -> pd.DataFrame:
    """Ep kieu ngay va OHLCV; gia tri khong hop le chuyen thanh NA, NaT.

    Tham so:
        table: DataFrame can xu ly.
        date_format: Dinh dang ngay cua nguon.

    Tra ve:
        DataFrame ket qua.

    Ngoai le:
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
    """
    table = table.copy()  # Sao chép bảng để không sửa trực tiếp dữ liệu đầu vào

    table["date"] = pd.to_datetime(
        table["date"],
        format=date_format,
        errors="coerce",  # Ngày sai định dạng tự chuyển thành NaT thay vì văng lỗi
    )

    numeric_columns = ["open", "high", "low", "close", "volume"]

    for column in numeric_columns:
        # Giá trị không phải số (ví dụ "abc") tự chuyển thành NaN
        values = pd.to_numeric(table[column], errors="coerce")
        # Chỉ giữ số hữu hạn; các giá trị inf hoặc -inf bị đổi thành NaN
        table[column] = values.where(np.isfinite(values))
    return table


def handle_missing_data(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Loai dong thieu cot bat buoc; bao loi neu ca cot deu thieu.

    Tham so:
        table: DataFrame can xu ly.
        columns: Danh sach cot can kiem tra.

    Tra ve:
        DataFrame ket qua.

    Ngoai le:
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
        ProjectError: Mot cot bat buoc thieu toan bo gia tri.
    """
    table = table.replace("", pd.NA)  # Đổi chuỗi rỗng thành NA để thống nhất cách nhận diện

    for column_name in columns:
        # Nếu toàn bộ giá trị của một cột bắt buộc đều là NA thì dừng và báo lỗi
        if table[column_name].isna().all():
            raise ProjectError(f"{column_name} toan gia tri thieu.")
    table = table.dropna(subset=columns)  # Loại bỏ dòng bị thiếu ở bất kỳ cột bắt buộc nào

    return table


def count_missing_values(table: pd.DataFrame, columns: list[str]) -> int:
    """Dem so o thieu trong cac cot duoc chi dinh.

    Tham so:
        table: DataFrame can xu ly.
        columns: Danh sach cot can kiem tra.

    Tra ve:
        So nguyen.

    Ngoai le:
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
    """
    # .sum() lần 1 đếm số ô thiếu theo từng cột; .sum() lần 2 cộng dồn tất cả các cột
    return int(table[columns].isna().sum().sum())


def remove_duplicates(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Giu mot dong trung hoan toan, loai toan bo cac dong cung khoa nhung xung dot.

    Tham so:
        table: DataFrame can xu ly.
        columns: Danh sach cot can kiem tra.

    Tra ve:
        DataFrame ket qua.

    Ngoai le:
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
    """
    # Các dòng giống hệt nhau ở mọi cột thì giữ lại 1 dòng đầu tiên
    table = table.drop_duplicates(keep="first")

    # TH : gặp xung đột khóa , dòng nào còn trùng khóa mà khác giá trị thì loại bỏ cả 2.
    # vì không có căn cứ chọn bản nào đúng
    table = table.drop_duplicates(subset=columns, keep=False)

    return table


def find_unmatched_tickers(
    prices: pd.DataFrame, catalog: pd.DataFrame, api: pd.DataFrame
) -> pd.DataFrame:
    """Tim ma gia khong co trong it nhat mot danh muc.

    Tham so:
        prices: DataFrame gia.
        catalog: DataFrame danh muc Mendeley.
        api: DataFrame danh muc API.

    Tra ve:
        DataFrame ket qua.

    Ngoai le:
        ProjectError: Khi thieu cot ticker o mot trong ba bang.
    """
    # Gọi lại phương thức trong CatalogJoiner để tránh viết trùng logic
    return CatalogJoiner().find_unmatched(prices, catalog, api)


def merge_data(
    prices: pd.DataFrame, catalog: pd.DataFrame, api: pd.DataFrame
) -> pd.DataFrame:
    """Ghep trai bang gia voi hai danh muc theo ticker, rang buoc many_to_one.

    Tham so:
        prices: DataFrame gia.
        catalog: DataFrame danh muc Mendeley.
        api: DataFrame danh muc API.

    Tra ve:
        DataFrame ket qua.

    Ngoai le:
        ProjectError: Khi thieu cot, trung khoa danh muc hoac so dong doi.
    """
    # Gọi lại phương thức trong CatalogJoiner để tránh viết trùng logic
    return CatalogJoiner().merge_sources(prices, catalog, api)


def validate_prices(table: pd.DataFrame) -> pd.DataFrame:
    """Chi giu OHLC  duong, dung quan he cao-thap va volume duong.

    Tham so:
        table: DataFrame can xu ly.

    Tra ve:
        DataFrame ket qua.

    Ngoai le:
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
        TypeError: Kieu du lieu khong phu hop phep bien doi.
    """
    # Điều kiện 1: Khối lượng giao dịch phải lớn hơn 0
    valid_volume = table["volume"] > 0

    # Điều kiện 2: Cả bốn mức giá mở, cao, thấp, đóng đều phải dương
    positive_prices = (
        (table["open"] > 0)
        & (table["high"] > 0)
        & (table["low"] > 0)
        & (table["close"] > 0)
    )

    # Điều kiện 3: Giá cao nhất phải lớn hơn hoặc bằng open, low và close
    valid_high = (
        (table["high"] >= table["open"])
        & (table["high"] >= table["low"])
        & (table["high"] >= table["close"])
    )

    # Điều kiện 4: Giá thấp nhất phải nhỏ hơn hoặc bằng open, high và close
    valid_low = (
        (table["low"] <= table["open"])
        & (table["low"] <= table["high"])
        & (table["low"] <= table["close"])
    )

    # Kết hợp đồng thời cả 4 điều kiện bằng phép VÀ (&) theo từng dòng
    condition = valid_volume & positive_prices & valid_high & valid_low
    return table[condition]


def calculate_price_range(table: pd.DataFrame) -> pd.DataFrame:
    """Tinh range_pct bang 100 nhan (high - low) chia open cho tung phien.

    Tham so:
        table: DataFrame can xu ly.

    Tra ve:
        DataFrame ket qua.

    Ngoai le:
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
        TypeError: Kieu du lieu khong phu hop phep bien doi.
    """
    table = table.copy()  # Sao chép bảng để không thêm cột vào bảng đầu vào

    # Biên độ giá trong phiên tính theo % so với giá mở cửa
    table["range_pct"] = (table["high"] - table["low"]) / table["open"] * 100

    return table


def collect_removed_rows(
    before: pd.DataFrame, after: pd.DataFrame, reason: str
) -> pd.DataFrame:
    """Tim cac phien bi loai giua hai bang va gan ly do.

    Tham so:
        before: Du lieu truoc xu ly.
        after: Du lieu sau xu ly.
        reason: Ly do loai phien.

    Tra ve:
        DataFrame ket qua.

    Ngoai le:
        Khong co ngoai le rieng.
    """
    # Tìm những dòng có index trong bảng before nhưng không còn trong after (dấu ~ là phủ định)
    condition = ~before.index.isin(after.index)
    table = before[condition].copy()
    table["ly_do"] = reason  # Gắn thêm cột ghi nhãn lý do bị loại

    return table


class CatalogRules:
    """Quan ly quy tac loc san, nhan nganh va phan nhom tai chinh theo cau hinh.

    Tham so:
        config: Quy tac chon san, khoang ngay va nhan tai chinh.

    Tra ve:
        Doi tuong CatalogRules.

    Ngoai le:
        KeyError: Thieu khoa quy tac bat buoc.
    """

    def __init__(self, config: dict) -> None:
        """Luu nhan tai chinh, san va khoang ngay tu cau hinh.

        Tham so:
            config: Dict cau hinh.

        Tra ve:
            None.

        Ngoai le:
            KeyError: Thieu cot hoac khoa cau hinh bat buoc.
        """
        # Đọc toàn bộ quy tắc lọc từ mục phan_tich trong cau_hinh.yaml
        self.date_format = config["dinh_dang_ngay"]
        self.start_date = config["tu_ngay"]
        self.end_date = config["den_truoc"]
        self.markets = config["thi_truong"]
        self.finance_industries = config["nganh_tai_chinh"]
        self.finance_sector = config["sector_tai_chinh"]

    def filter_stocks(self, table: pd.DataFrame) -> pd.DataFrame:
        """Loc phien co hai nhan nganh day du va hai san trung nhau, hop le.

        Tham so:
            table: DataFrame can xu ly.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            KeyError: Thieu cot hoac khoa cau hinh bat buoc.
        """
        table = table.replace("", pd.NA)  # Phòng trường hợp nếu gọi hàm riêng mà vẫn còn chuỗi rỗng
        # Điều kiện 1: Hai nguồn Mendeley và API phải ghi cùng một sàn giao dịch
        same_market = table["market_history"] == table["market_api"]

        # Điều kiện 2: Sàn phải nằm trong danh sách cấu hình (HOSE, HNX, UPCOM)
        valid_market = table["market_history"].isin(self.markets)

        # Điều kiện 3: Cả hai nguồn đều phải có nhãn ngành (không thiếu)
        has_industry = table["industry"].notna() & table["sector"].notna()

        condition = same_market & valid_market & has_industry
        return table[condition]

    def classify_stocks(self, table: pd.DataFrame) -> pd.DataFrame:
        """Chi giu ma tai chinh o it nhat mot nguon, gan group va subgroup.

        Tham so:
            table: DataFrame can xu ly.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            KeyError: Thieu cot hoac khoa cau hinh bat buoc.
        """
        table = table.copy()

        # Mendeley có 4 nhãn ngành tài chính nên dùng .isin(); API chỉ có 1 nhãn nên dùng ==
        finance_mendeley = table["industry"].isin(self.finance_industries)
        finance_api = table["sector"] == self.finance_sector

        table["group"] = pd.NA
        table["subgroup"] = pd.NA

        both_sources = finance_mendeley & finance_api  # Cả hai nguồn đều xếp tài chính
        mendeley_only = finance_mendeley & ~finance_api  # Chỉ Mendeley xếp tài chính
        api_only = ~finance_mendeley & finance_api  # Chỉ API (Hugging Face) xếp tài chính

        table.loc[both_sources, "group"] = "ca_hai"
        table.loc[mendeley_only | api_only, "group"] = "chi_mot"

        # Gán nhãn chi tiết cột subgroup để biết chính xác nguồn nào xếp tài chính
        table.loc[both_sources, "subgroup"] = "ca_hai"
        table.loc[mendeley_only, "subgroup"] = "chi_mendeley"
        table.loc[api_only, "subgroup"] = "chi_hugging_face"

        # Hai cột sàn đã lọc khớp nhau ở bước trước nên lấy bên nào cũng cho cùng kết quả
        table["market"] = table["market_history"]

        # Loại các mã không thuộc ngành tài chính ở cả hai nguồn (cột group vẫn là NA)
        return table.dropna(subset=["group"])
