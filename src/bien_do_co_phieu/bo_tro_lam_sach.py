from collections.abc import Callable
import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import ProjectError
from .lop_co_so import CleaningLog
from .lop_co_so import validate_columns  #


def tach_nguon(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Tach du lieu thanh ba nguon rieng biet.

    Tham so:
        df: Bang du lieu tong hop co cot nguon.
    Tra ve:
        Bo ba bang gia, danh muc Mendeley va API.
    Ngoai le:
        KeyError: Khi bang khong co cot nguon.
    """

    gia = df[df["nguon"] == "gia"].copy()  # Lá»c báº£ng giÃ¡
    danh_muc = df[df["nguon"] == "mendeley"].copy()  # Lá»c danh má»¥c
    api = df[df["nguon"] == "api"].copy()  # Lá»c API

    return gia, danh_muc, api


def chuan_hoa_chuoi(cot: pd.Series) -> pd.Series:
    """Chuan hoa Unicode va khoang trang trong chuoi.

    Tham so:
        cot: Cot du lieu dang chuoi can chuan hoa.
    Tra ve:
        Cot chuoi da duoc chuan hoa NFC va bo khoang trang thua.
    Ngoai le:
        AttributeError: Khi cot khong ho tro thao tac str.
    """
    cot = cot.astype(
        "string"
    )  # chuyen cot thanh kieu str de tranh truong hop ca cot la Nan (python hieu la float)
    cot = cot.str.normalize("NFC")  # Chuáº©n hÃ³a Unicode
    cot = cot.str.split()  # TÃ¡ch tá»«, bá» khoáº£ng tráº¯ng thá»«a
    cot = cot.str.join(" ")  # GhÃ©p láº¡i thÃ nh chuá»—i

    return cot


def chuan_hoa_chu_hoa(cot: pd.Series) -> pd.Series:
    """Chuan hoa chuoi va chuyen thanh chu in hoa.

    Tham so:
        cot: Cot du lieu dang chuoi can chuan hoa.
    Tra ve:
        Cot chuoi da duoc chuan hoa va viet in hoa.
    Ngoai le:
        AttributeError: Khi cot khong ho tro thao tac str.
    """

    cot = chuan_hoa_chuoi(cot)  # Chuáº©n hÃ³a chuá»—i
    cot = cot.str.upper()  # Chuyá»ƒn thÃ nh chá»¯ hoa

    return cot


def dem_chuan_hoa(truoc: pd.Series, sau: pd.Series) -> int:
    """Dem so gia tri thay doi sau khi chuan hoa.

    Tham so:
        truoc: Cot du lieu truoc khi chuan hoa.
        sau: Cot du lieu sau khi chuan hoa.
    Tra ve:
        So gia tri khong thieu bi thay doi.
    Ngoai le:
        ValueError: Khi hai Series khong cung nhan index.
    """

    hop_le = truoc.notna() & sau.notna()
    thay_doi = truoc[hop_le] != sau[hop_le]
    return int(thay_doi.sum())


def chuyen_kieu_du_lieu(bang: pd.DataFrame) -> pd.DataFrame:
    """Chuyen cot ngay va cac cot gia, khoi luong sang dung kieu.

    Tham so:
        bang: Bang gia chua cac cot date, open, high, low, close, volume.
    Tra ve:
        Bang moi da chuyen kieu; gia tri sai thanh NaT hoac NaN.
    Ngoai le:
        KeyError: Khi thieu cot hoac khoa cau hinh can thiet.
        ProjectError: Khi load_config bao loi cau hinh.
    """

    bang = bang.copy()  # TrÃ¡nh thay Ä‘á»•i báº£ng gá»‘c
    config = load_config()  # Äá»c cáº¥u hÃ¬nh YAML

    bang["date"] = pd.to_datetime(
        bang["date"],
        format=config["phan_tich"]["dinh_dang_ngay"],
        errors="coerce",  # NgÃ y khÃ´ng há»£p lá»‡ thÃ nh NaT
    )

    cot_so = ["open", "high", "low", "close", "volume"]

    for cot in cot_so:
        bang[cot] = pd.to_numeric(bang[cot], errors="coerce")  # GiÃ¡ trá»‹ sai thÃ nh giÃ¡ trá»‹ thiáº¿u

    return bang


def xu_ly_du_lieu_thieu(bang: pd.DataFrame, cot: list[str]) -> pd.DataFrame:
    """Loai cac dong thieu gia tri o nhung cot bat buoc.

    Tham so:
        bang: Bang du lieu can xu ly.
        cot: Danh sach ten cot bat buoc khong duoc thieu.
    Tra ve:
        Bang da loai cac dong thieu gia tri o cac cot bat buoc.
    Ngoai le:
        KeyError: Khi ten cot trong cot khong co trong bang.
        ProjectError: Khi cot bat buoc toan gia tri thieu.
    """

    bang = bang.replace("", pd.NA)  # Äá»•i chuá»—i rá»—ng thÃ nh NA

    for ten_cot in cot :
        if bang[ten_cot].isna().all(): # neu ca bang la cac gia tri NA
            raise ProjectError(f"{ten_cot} toan gia tri thieu.")
    bang = bang.dropna(subset=cot)  # Loáº¡i dÃ²ng thiáº¿u

    return bang


def dem_gia_tri_thieu(bang: pd.DataFrame, cot: list[str]) -> int:
    """Dem tong so gia tri thieu trong cac cot duoc chi dinh.

    Tham so:
        bang: Bang du lieu can kiem tra.
        cot: Danh sach cac cot can dem.
    Tra ve:
        Tong so o du lieu bi thieu.
    Ngoai le:
        KeyError: Khi cot khong ton tai trong bang.
    """

    return int(bang[cot].isna().sum().sum())


def xu_ly_trung_lap(bang: pd.DataFrame, cot: list[str]) -> pd.DataFrame:
    """Loai ban ghi trung lap va cac ban ghi xung dot khoa.

    Tham so:
        bang: Bang du lieu can xu ly.
        cot: Danh sach cot dung de xac dinh khoa.
    Tra ve:
        Bang du lieu da loai trung lap va xung dot.
    Ngoai le:
        KeyError: Khi cot khoa khong ton tai.
    """

    # Loai cac ban ghi trung hoan toan
    bang = bang.drop_duplicates(keep="first")

    # Loai toan bo cac ban ghi trung khoa con lai
    bang = bang.drop_duplicates(subset=cot, keep=False)

    return bang


def tim_xung_dot(bang: pd.DataFrame, cot: list[str]) -> pd.DataFrame:
    """Tim cac ban ghi trung khoa nhung khac noi dung.

    Tham so:
        bang: Bang du lieu can kiem tra.
        cot: Danh sach cot xac dinh khoa.
    Tra ve:
        Bang chua cac ban ghi xung dot.
    Ngoai le:
        KeyError: Khi cot khoa khong ton tai.
    """

    bang = bang.drop_duplicates(keep="first")
    dieu_kien = bang.duplicated(subset=cot, keep=False)
    return bang[dieu_kien].copy()


def doi_soat_ma(gia: pd.DataFrame, danh_muc: pd.DataFrame, api: pd.DataFrame) -> pd.DataFrame:
    """Tim cac ma co phieu khong khop giua cac nguon.

    Tham so:
        gia: Bang gia giao dich.
        danh_muc: Bang danh muc Mendeley.
        api: Bang danh muc API.
    Tra ve:
        Bang cac ma thieu o it nhat mot nguon danh muc.
    Ngoai le:
        KeyError: Khi thieu cot ticker.
    """

    bang = (
        gia[["ticker"]].drop_duplicates().copy()
    )  # lay rieng mot cot duoi dang dataFrame , xuat hien 1 lan

    bang["thieu_mendeley"] = ~bang["ticker"].isin(
        danh_muc["ticker"]
    )  # isin : kiem tra ma ko co o nguon danh muc
    bang["thieu_api"] = ~bang["ticker"].isin(api["ticker"])

    dieu_kien = bang["thieu_mendeley"] | bang["thieu_api"]

    return bang[dieu_kien]


def ghep_du_lieu(gia: pd.DataFrame, danh_muc: pd.DataFrame, api: pd.DataFrame) -> pd.DataFrame:
    """Ghep bang gia voi hai bang danh muc theo ticker.

    Tham so:
        gia: Bang gia giao dich cua cac co phieu.
        danh_muc: Bang thong tin co phieu tu Mendeley.
        api: Bang thong tin co phieu tu API.
    Tra ve:
        Bang ghep trai chua thong tin gia va ca hai danh muc.
    Ngoai le:
        KeyError: Khi thieu cot bat buoc trong cac bang.
        pd.errors.MergeError: Khi khoa danh muc khong duy nhat.
        ProjectError: Khi so dong thay doi sau khi ghep.
    """
    gia = gia[
        ["ticker", "date", "open", "high", "low", "close", "volume"]
    ]  # Lay nhieu cot nen dung [[]]
    danh_muc = danh_muc[["ticker", "company_history", "industry", "market_history"]]
    api = api[["ticker", "company_api", "sector", "market_api"]]

    # Ghep bang gia voi bang danh muc
    bang = gia.merge(
        danh_muc,  # Báº£ng cáº§n ghÃ©p vÃ o
        on="ticker",  # GhÃ©p dá»±a trÃªn mÃ£ cá»• phiáº¿u
        how="left",  # Giá»¯ táº¥t cáº£ dÃ²ng cá»§a báº£ng gia
        validate="many_to_one",  # Nhiá»u phiÃªn á»©ng vá»›i má»™t mÃ£
    )

    bang = bang.merge(api, on="ticker", how="left", validate="many_to_one")  # GhÃ©p API

    if len(bang) != len(gia):  # kiem tra so dong co thay doi ko
        raise ProjectError("So dong thay doi sau khi ghep.")
    return bang


class CatalogRules:
    """Quan ly quy tac loc va phan nhom co phieu tai chinh."""

    def __init__(self, config: dict) -> None:
        """Khoi tao cac quy tac tu cau hinh.

        Tham so:
            config: Dictionary chua cac quy tac phan tich.
        Tra ve:
            None.
        Ngoai le:
            KeyError: Khi thieu khoa cau hinh bat buoc.
        """

        self.san = config["thi_truong"]
        self.nganh_tai_chinh = config["nganh_tai_chinh"]
        self.sector_tai_chinh = config["sector_tai_chinh"]

    def loc_co_phieu(self, bang: pd.DataFrame) -> pd.DataFrame:
        """Loc co phieu cung san, san hop le va du thong tin nganh.

        Tham so:
            bang: Bang du lieu sau khi ghep ba nguon.
        Tra ve:
            Bang chi con cac dong thoa ca ba dieu kien loc.
        Ngoai le:
            KeyError: Khi thieu cot hoac khoa cau hinh can thiet.
        """

        bang = bang.replace("", pd.NA)  # Xu ly chuoi rong
        # Dk1 : Cung san
        cung_san = bang["market_history"] == bang["market_api"]

        # DK2 : San Hop Le
        san_hop_le = bang["market_history"].isin(self.san)

        # DK3 : du thong tin nganh
        du_nganh = bang["industry"].notna() & bang["sector"].notna()

        dieu_kien = cung_san & san_hop_le & du_nganh
        return bang[dieu_kien]

    def phan_nhom(self, bang: pd.DataFrame) -> pd.DataFrame:
        """Phan nhom co phieu tai chinh theo hai nguon danh muc.

        Tham so:
            bang: Bang co phieu da loc theo san va thong tin nganh.
        Tra ve:
            Bang co them group, subgroup, market va da loai cac dong
            khong thuoc nganh tai chinh o ca hai nguon.
        Ngoai le:
            KeyError: Khi thieu cot hoac khoa cau hinh can thiet.
        """

        bang = bang.copy()

        # kiem tra co phieu co thuoc tai chinh ko
        tai_chinh_mendeley = bang["industry"].isin(self.nganh_tai_chinh)
        tai_chinh_api = bang["sector"] == self.sector_tai_chinh

        bang["group"] = pd.NA
        bang["subgroup"] = pd.NA
        # Cáº£ hai nguá»“n Ä‘á»u xáº¿p vÃ o ngÃ nh tÃ i chÃ­nh
        ca_hai = tai_chinh_mendeley & tai_chinh_api

        # Chá»‰ nguá»“n Mendeley xáº¿p vÃ o tÃ i chÃ­nh
        chi_mendeley = tai_chinh_mendeley & ~tai_chinh_api

        # Chá»‰ nguá»“n API xáº¿p vÃ o tÃ i chÃ­nh
        chi_api = ~tai_chinh_mendeley & tai_chinh_api

        # Dua vao bang group
        bang.loc[ca_hai, "group"] = "ca_hai"
        bang.loc[chi_mendeley | chi_api, "group"] = "chi_mot"

        # Dua vao bang subgroup
        bang.loc[ca_hai, "subgroup"] = "ca_hai"
        bang.loc[chi_mendeley, "subgroup"] = "chi_mendeley"
        bang.loc[chi_api, "subgroup"] = "chi_hugging_face"

        bang["market"] = bang["market_history"]

        return bang.dropna(subset=["group"])  # loai nhung cot ko co trong bang


def kiem_tra_gia(bang: pd.DataFrame) -> pd.DataFrame:
    """Loai cac phien co gia hoac khoi luong giao dich khong hop le.

    Tham so:
        bang: Bang du lieu co cac cot gia va khoi luong dang so.
    Tra ve:
        Bang chi con cac phien co khoi luong va gia duong, dong
        thoi thoa quan he giua gia mo, cao, thap va dong cua.
    Ngoai le:
        KeyError: Khi thieu cot gia hoac khoi luong.
        TypeError: Khi gia tri khong ho tro phep so sanh.
    """
    # Dk 1 : Khoi luong giao dich phai duong
    khoi_luong_hop_le = bang["volume"] > 0

    # Dk2 : Tat ca gia phai duong
    gia_duong = (bang["open"] > 0) & (bang["high"] > 0) & (bang["low"] > 0) & (bang["close"] > 0)

    # Dk3 : Gia cao nhat hop le
    gia_cao_nhat_hop_le = (
        (bang["high"] >= bang["open"])
        & (bang["high"] >= bang["low"])
        & ((bang["high"] >= bang["close"]))
    )

    # DK4 : Gia thap nhat hop le
    gia_thap_nhat_hop_le = (
        (bang["low"] <= bang["open"])
        & (bang["low"] <= bang["high"])
        & ((bang["low"] <= bang["close"]))
    )

    dieu_kien = khoi_luong_hop_le & gia_duong & gia_cao_nhat_hop_le & gia_thap_nhat_hop_le
    return bang[dieu_kien]


def tinh_bien_do(bang: pd.DataFrame) -> pd.DataFrame:
    """Tinh phan tram bien do dao dong gia cua tung phien.

    Tham so:
        bang: Bang gia da kiem tra hop le, co gia mo cua duong.
    Tra ve:
        Bang moi co cot range_pct, tinh bang 100 * (high - low)
        chia cho open.
    Ngoai le:
        KeyError: Khi thieu cot high, low hoac open.
        TypeError: Khi cac cot gia khong ho tro phep tinh.
    """

    bang = bang.copy()

    bang["range_pct"] = (bang["high"] - bang["low"]) / bang["open"] * 100

    return bang


def ghi_phien_bi_loai(truoc: pd.DataFrame, sau: pd.DataFrame, ly_do: str) -> pd.DataFrame:
    """Xac dinh cac phien giao dich bi loai sau khi loc.

    Tham so:
        truoc: Bang du lieu truoc khi loc.
        sau: Bang du lieu sau khi loc, giu nguyen index.
        ly_do: Ly do loai bo phien giao dich.
    Tra ve:
        Bang cac phien bi loai kem cot ly_do.
    Ngoai le:
        Khong co ngoai le rieng.
    """

    dieu_kien = ~truoc.index.isin(
        sau.index
    )  # lay cac index cua cua truoc roi kiem tra cac index o sau co trong truoc ko roi
    # roi nghich dao lai de lay nhung cai bi xoa theo index
    bang = truoc[dieu_kien].copy()
    bang["ly_do"] = ly_do

    return bang
