"""Cac thao tac lam sach dung chung trong pipeline."""

import numpy as np
import pandas as pd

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
    if not df["nguon"].isin(["gia", "mendeley", "api"]).all():
        raise ProjectError("Cot nguon chua nhan khong hop le.")
    # Tach va copy de khong sua du lieu dau vao.
    prices = df[df["nguon"] == "gia"].copy()
    catalog = df[df["nguon"] == "mendeley"].copy()  # Loc danh muc
    api = df[df["nguon"] == "api"].copy()  # Loc API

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
    # chuyen cot thanh kieu str de tranh truong hop ca cot la Nan
    # (python hieu la float)
    column = column.astype("string")
    column = column.str.normalize("NFC")  # Chuan hoa Unicode
    column = column.str.split()  # Tach tu, bo khoang trang thua
    column = column.str.join(" ")  # Ghep lai thanh chuoi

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
    column = normalize_text(column)  # Chuan hoa chuoi
    column = column.str.upper()  # Chuyen thanh chu hoa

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
    return int(changed.sum())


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
    table = table.copy()  # Tranh thay doi bang goc

    table["date"] = pd.to_datetime(
        table["date"],
        format=date_format,
        errors="coerce",  # Ngay khong hop le thanh NaT
    )

    numeric_columns = ["open", "high", "low", "close", "volume"]

    for column in numeric_columns:
        # Gia tri sai thanh NaN
        values = pd.to_numeric(table[column], errors="coerce")
        table[column] = values.where(np.isfinite(values)) # thay cac gia tri inf,-inf thanh NaN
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
    table = table.replace("", pd.NA)  # Doi chuoi rong thanh NA

    for column_name in columns:
        # neu ca bang la cac gia tri NA
        if table[column_name].isna().all():
            raise ProjectError(f"{column_name} toan gia tri thieu.")
    table = table.dropna(subset=columns)  # Loai dong thieu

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
    # Loai cac ban ghi trung hoan toan
    table = table.drop_duplicates(keep="first")

    # Loai toan bo cac ban ghi trung khoa con lai
    # Neu hai gia tri khac nhau cung khoa, khong tu y chon mot ban.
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
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
    """
    # lay rieng mot cot duoi dang dataFrame, xuat hien 1 lan
<<<<<<< HEAD
    # Ko can copy vi khi su dung lenh drop_duplicates thi no da tro
    # thanh mot dataFrame moi
    table = prices[["ticker"]].drop_duplicates(keep="first")
=======
    # Khong can copy vi drop_duplicates tra ve
    # mot DataFrame moi
    table = prices[["ticker"]].drop_duplicates()
>>>>>>> origin/main

    # isin: kiem tra ma khong co o nguon danh muc
    table["thieu_mendeley"] = ~table["ticker"].isin(catalog["ticker"])
    table["thieu_api"] = ~table["ticker"].isin(api["ticker"])

    condition = table["thieu_mendeley"] | table["thieu_api"]

    return table[condition]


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
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
        pd.errors.MergeError: Khoa ticker ben danh muc khong duy nhat.
        ProjectError: So phien thay doi sau khi ghep trai.
    """
    # Lay nhieu cot nen dung [[]]
    prices = prices[["ticker", "date", "open", "high", "low", "close", "volume"]]
    catalog = catalog[["ticker", "company_history", "industry", "market_history"]]
    api = api[["ticker", "company_api", "sector", "market_api"]]

    # Ghep bang gia voi bang danh muc
    table = prices.merge(
        catalog,  # Bang can ghep vao
        on="ticker",  # Ghep dua tren ma co phieu
        how="left",  # Giu tat ca dong cua bang gia
        validate="many_to_one",  # Nhieu phien ung voi mot ma
    )

    if len(table) != len(prices):
        raise ProjectError("So dong thay doi sau khi ghep Mendeley.")
    # Ghep API
    table = table.merge(api, on="ticker", how="left", validate="many_to_one")

    if len(table) != len(prices):  # kiem tra so dong co thay doi khong
        raise ProjectError("So dong thay doi sau khi ghep.")
    return table


def validate_prices(table: pd.DataFrame) -> pd.DataFrame:
    """Chi giu OHLC huu han, duong, dung quan he cao-thap va volume duong.

    Tham so:
        table: DataFrame can xu ly.

    Tra ve:
        DataFrame ket qua.

    Ngoai le:
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
        TypeError: Kieu du lieu khong phu hop phep bien doi.
    """
    # Dieu kien 1: Khoi luong giao dich phai duong.
    valid_volume = table["volume"] > 0

    # Dieu kien 2: Tat ca gia phai duong.
    positive_prices = (
        (table["open"] > 0)
        & (table["high"] > 0)
        & (table["low"] > 0)
        & (table["close"] > 0)
    )

    # Dieu kien 3: Gia cao nhat hop le.
    valid_high = (
        (table["high"] >= table["open"])
        & (table["high"] >= table["low"])
        & (table["high"] >= table["close"])
    )

    # Dieu kien 4: Gia thap nhat hop le.
    valid_low = (
        (table["low"] <= table["open"])
        & (table["low"] <= table["high"])
        & (table["low"] <= table["close"])
    )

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
    table = table.copy()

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
    # lay cac index cua truoc roi kiem tra cac index o sau co trong
    # truoc khong roi nghich dao lai de lay nhung cai bi xoa theo index
    condition = ~before.index.isin(after.index)
    table = before[condition].copy()
    table["ly_do"] = reason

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

        table = table.replace("", pd.NA)  # Xu ly chuoi rong
<<<<<<< HEAD
        # Dk1 : Cung san
        # Chi giu nhung san ma nguon medeley va api deu ghi cung mot san giao dich 
        # tai moi san co bien do san khac nhau
=======
        # Hai danh muc phai ghi cung san.
>>>>>>> origin/main
        same_market = table["market_history"] == table["market_api"]

        # Chi giu san trong cau hinh.
        valid_market = table["market_history"].isin(self.markets)

        # Ca hai nguon deu phai co nhan nganh.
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

        # kiem tra co phieu co thuoc tai chinh khong
        finance_mendeley = table["industry"].isin(self.finance_industries)
        finance_api = table["sector"] == self.finance_sector
        # Mendeley co nhieu nhan tai chinh, API dung nhan Finance.

        table["group"] = pd.NA
        table["subgroup"] = pd.NA
        # Ca hai nguon deu xep vao nganh tai chinh
        both_sources = finance_mendeley & finance_api

        # Chi nguon Mendeley xep vao tai chinh
        mendeley_only = finance_mendeley & ~finance_api

        # Chi nguon API xep vao tai chinh
        api_only = ~finance_mendeley & finance_api

        # Dua vao bang group
        table.loc[both_sources, "group"] = "ca_hai"
        table.loc[mendeley_only | api_only, "group"] = "chi_mot"

        # Dua vao bang subgroup
        table.loc[both_sources, "subgroup"] = "ca_hai"
        table.loc[mendeley_only, "subgroup"] = "chi_mendeley"
        table.loc[api_only, "subgroup"] = "chi_hugging_face"

        table["market"] = table["market_history"]  # lay = bang["market_api"] cung cho ket qua nhu nhau

        return table.dropna(subset=["group"])  # loai nhung dong khong co trong bang
