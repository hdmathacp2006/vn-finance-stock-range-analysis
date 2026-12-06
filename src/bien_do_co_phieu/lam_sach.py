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

    gia = df[df["nguon"] == "gia"].copy()  # Lọc bảng giá
    danh_muc = df[df["nguon"] == "mendeley"].copy()  # Lọc danh mục
    api = df[df["nguon"] == "api"].copy()  # Lọc API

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
    cot = cot.str.normalize("NFC")  # Chuẩn hóa Unicode
    cot = cot.str.split()  # Tách từ, bỏ khoảng trắng thừa
    cot = cot.str.join(" ")  # Ghép lại thành chuỗi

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

    cot = chuan_hoa_chuoi(cot)  # Chuẩn hóa chuỗi
    cot = cot.str.upper()  # Chuyển thành chữ hoa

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

    bang = bang.copy()  # Tránh thay đổi bảng gốc
    config = load_config()  # Đọc cấu hình YAML

    bang["date"] = pd.to_datetime(
        bang["date"],
        format=config["phan_tich"]["dinh_dang_ngay"],
        errors="coerce",  # Ngày không hợp lệ thành NaT
    )

    cot_so = ["open", "high", "low", "close", "volume"]

    for cot in cot_so:
        bang[cot] = pd.to_numeric(bang[cot], errors="coerce")  # Giá trị sai thành giá trị thiếu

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

    bang = bang.replace("", pd.NA)  # Đổi chuỗi rỗng thành NA

    for ten_cot in cot :
        if bang[ten_cot].isna().all(): # neu ca bang la cac gia tri NA
            raise ProjectError(f"{ten_cot} toan gia tri thieu.")
    bang = bang.dropna(subset=cot)  # Loại dòng thiếu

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
        danh_muc,  # Bảng cần ghép vào
        on="ticker",  # Ghép dựa trên mã cổ phiếu
        how="left",  # Giữ tất cả dòng của bảng gia
        validate="many_to_one",  # Nhiều phiên ứng với một mã
    )

    bang = bang.merge(api, on="ticker", how="left", validate="many_to_one")  # Ghép API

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
        # Cả hai nguồn đều xếp vào ngành tài chính
        ca_hai = tai_chinh_mendeley & tai_chinh_api

        # Chỉ nguồn Mendeley xếp vào tài chính
        chi_mendeley = tai_chinh_mendeley & ~tai_chinh_api

        # Chỉ nguồn API xếp vào tài chính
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


class LamSachDuLieu:
    """Dieu phoi quy trinh lam sach du lieu co phieu"""

    def __init__(self, nhat_ky: CleaningLog, quy_tac: CatalogRules) -> None:
        """Khoi tao doi tuong lam sach du lieu.

        Tham so:
            nhat_ky: Doi tuong quan ly nhat ky lam sach.
            quy_tac: Doi tuong quan ly quy tac loc co phieu.
        Tra ve:
            None.
        Ngoai le:
            Khong co ngoai le rieng.
        """

        self.nhat_ky = nhat_ky
        self.quy_tac = quy_tac

    def chuan_hoa_cot(self, bang: pd.DataFrame, cot: str, viet_hoa: bool = False) -> None:
        """Chuan hoa cot du lieu va ghi nhat ky thay doi.

        Tham so:
            bang: Bang du lieu can chuan hoa.
            cot: Ten cot can chuan hoa.
            viet_hoa: Co chuyen chuoi thanh chu hoa hay khong.
        Tra ve:
            None. Bang du lieu duoc thay doi truc tiep.
        Ngoai le:
            KeyError: Khi cot khong ton tai trong bang.
        """

        truoc = bang[cot].copy()

        if viet_hoa:
            bang[cot] = chuan_hoa_chu_hoa(bang[cot])
        else:
            bang[cot] = chuan_hoa_chuoi(bang[cot])

        so_dem = dem_chuan_hoa(truoc, bang[cot])

        self.nhat_ky.record_defect("danh_muc_chuan_hoa", so_dem)

    def xu_ly_kieu_du_lieu(self, gia: pd.DataFrame) -> pd.DataFrame:
        """Chuyen kieu du lieu va ghi nhan so gia tri sai kieu.

        Tham so:
            gia: Bang du lieu gia giao dich.
        Tra ve:
            Bang gia da duoc chuyen ve dung kieu du lieu.
        Ngoai le:
            KeyError: Khi thieu cot bat buoc.
            ProjectError: Khi cau hinh khong hop le.
        """

        cot = ["date", "open", "high", "low", "close", "volume"]

        truoc = dem_gia_tri_thieu(gia, cot)
        gia = chuyen_kieu_du_lieu(gia)
        sau = dem_gia_tri_thieu(gia, cot)

        self.nhat_ky.record_defect("kieu_sai", sau - truoc)
        self.nhat_ky.record_step("sau_chuyen_kieu", len(gia))

        return gia

    def xu_ly_thieu(self, bang: pd.DataFrame, cot: list[str], ten_buoc: str) -> pd.DataFrame:
        """Loai cac dong thieu du lieu va ghi nhat ky.

        Tham so:
            bang: Bang du lieu can xu ly.
            cot: Danh sach cot khong duoc thieu.
            ten_buoc: Ten buoc ghi vao nhat ky.
        Tra ve:
            Bang du lieu sau khi loai cac dong thieu.
        Ngoai le:
            KeyError: Khi cot bat buoc khong ton tai.
        """

        bang = xu_ly_du_lieu_thieu(bang, cot)

        self.nhat_ky.record_step(ten_buoc, len(bang))

        return bang

    def xu_ly_trung(
        self, bang: pd.DataFrame, cot: list[str], ten_buoc: str
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Xu ly ban ghi trung lap va ghi nhan xung dot.

        Tham so:
            bang: Bang du lieu can xu ly.
            cot: Danh sach cot xac dinh khoa.
            ten_buoc: Ten buoc ghi vao nhat ky.
        Tra ve:
            Tuple gom bang da loai trung va bang xung dot.
        Ngoai le:
            KeyError: Khi cot khoa khong ton tai.
        """

        truoc = len(bang)

        xung_dot = tim_xung_dot(bang, cot)

        bang = xu_ly_trung_lap(bang, cot)

        sau = len(bang)

        self.nhat_ky.record_defect("ban_ghi_trung", truoc - sau)
        self.nhat_ky.record_step(ten_buoc, sau)

        return bang, xung_dot

    def loc_du_lieu(
        self,
        bang: pd.DataFrame,
        ham_loc: Callable[[pd.DataFrame], pd.DataFrame],
        ly_do_loai: str,
        ten_buoc: str,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Loc du lieu va ghi nhan cac phien bi loai.

        Tham so:
            bang: Bang du lieu can loc.
            ham_loc: Ham xu ly du lieu, giu nguyen index.
            ly_do_loai: Ly do loai bo phien giao dich.
            ten_buoc: Ten buoc ghi vao nhat ky.
        Tra ve:
            Tuple gom bang sau loc va bang cac phien bi loai.
        Ngoai le:
            KeyError: Khi ham loc yeu cau cot khong ton tai.
            TypeError: Khi ham_loc khong goi duoc dung cach.
        """

        bang_truoc = bang.copy()
        bang_sau = ham_loc(bang)

        bang_bi_loai = ghi_phien_bi_loai(bang_truoc, bang_sau, ly_do_loai)

        self.nhat_ky.record_step(ten_buoc, len(bang_sau))
        return bang_sau, bang_bi_loai

    def lay_thong_ke(self, sau: pd.DataFrame) -> dict[str, int]:
        """Doc va kiem tra cac khoa thong ke lam sach.

        Tham so:
            sau: Bang du lieu sau khi lam sach.
        Tra ve:
            Ban sao dictionary thong ke lam sach.
        Ngoai le:
            ProjectError: Khi khong co thong ke
                hoac thieu khoa thong ke bat buoc.
        """

        if "cleaning_stats" not in sau.attrs:
            raise ProjectError("Khong tim thay thong ke lam sach.")

        thong_ke = sau.attrs["cleaning_stats"]

        for ten in self.nhat_ky.stats:
            if ten not in thong_ke:
                raise ProjectError(f"Thieu thong ke : {ten}")

        return thong_ke.copy()

    def xu_ly(self, df: pd.DataFrame) -> pd.DataFrame:
        """Lam sach va hop nhat du lieu co phieu tu ba nguon.

        Tham so:
            df: Bang du lieu tong hop tu bang gia, Mendeley va API.
        Tra ve:
            Bang du lieu sach gom 11 cot, kem nhat ky so dong
            sau moi buoc trong attrs["cleaning_steps"].
        Ngoai le:
            ProjectError: Khi cau hinh loi hoac so dong ghep thay doi.
            KeyError: Khi thieu cot hoac khoa cau hinh can thiet.
            pd.errors.MergeError: Khi khoa danh muc khong duy nhat.
            AttributeError: Khi cot chuoi khong ho tro thao tac str.
            TypeError: Khi gia tri khong ho tro phep tinh hay so sanh.
        """
        validate_columns(df, ["nguon", "ticker"], "Du lieu dau vao")

        # Khoi tao nhat ky
        nhat_ky = self.nhat_ky
        nhat_ky.record_step("du_lieu_ban_dau", len(df))
        nhat_ky.record_defect("gia_tri_thieu", df.attrs.get("thieu_ngoai_ky", 0))
        nhat_ky.record_defect("ban_ghi_trung", df.attrs.get("gia_tho_trung", 0))
        nhat_ky.record_defect("kieu_sai", df.attrs.get("sai_kieu_ngoai_ky", 0))

        # Buoc 1: Tach nguon
        gia, danh_muc, api = tach_nguon(df)
        cot_gia = ["ticker", "date", "open", "high", "low", "close", "volume"]
        cot_mendeley = ["ticker", "company_history", "industry", "market_history"]
        cot_api = ["ticker", "company_api", "sector", "market_api"]

        validate_columns(gia, cot_gia, "Bang gia")  # Kiem tra coi du so sot ko , ham cua lop co so
        validate_columns(danh_muc, cot_mendeley, "Mendeley")
        validate_columns(api, cot_api, "API")

        nhat_ky.record_step("bang_gia", len(gia))
        nhat_ky.record_step("bang_mendeley", len(danh_muc))
        nhat_ky.record_step("bang_api", len(api))

        gia = gia.replace(
            r"^\s*$", pd.NA, regex=True
        )  # chuyen cac ki tu chuoi rong , khoang trang thanh NA
        danh_muc = danh_muc.replace(r"^\s*$", pd.NA, regex=True)
        api = api.replace(r"^\s*$", pd.NA, regex=True)

        so_thieu = dem_gia_tri_thieu(gia, cot_gia)
        so_thieu += dem_gia_tri_thieu(danh_muc, cot_mendeley)
        so_thieu += dem_gia_tri_thieu(api, cot_api)

        nhat_ky.record_defect("gia_tri_thieu", so_thieu)

        # Buoc 2: Chuan hoa cot de ghep bang
        for bang in [gia, danh_muc, api]:
            self.chuan_hoa_cot(bang, "ticker", True)

        # Chuan hoa Mendeley
        for cot in ["company_history", "industry"]:
            self.chuan_hoa_cot(danh_muc, cot)

        # Chuan hoa API
        for cot in ["company_api", "sector"]:
            self.chuan_hoa_cot(api, cot)

        # Chuan hoa san giao dich
        self.chuan_hoa_cot(danh_muc, "market_history", True)

        self.chuan_hoa_cot(api, "market_api", True)

        nhat_ky.record_step("gia_sau_chuan_hoa", len(gia))
        nhat_ky.record_step("mendeley_sau_chuan_hoa", len(danh_muc))
        nhat_ky.record_step("api_sau_chuan_hoa", len(api))

        # Buoc 3: Chuyen kieu du lieu
        gia = self.xu_ly_kieu_du_lieu(gia)

        # Buoc 4: Xu ly du lieu thieu
        gia = self.xu_ly_thieu(gia, cot_gia, "gia_sau_xu_ly_thieu")
        danh_muc = self.xu_ly_thieu(danh_muc, ["ticker"], "mendeley_sau_xu_ly_thieu")
        api = self.xu_ly_thieu(api, ["ticker"], "api_sau_xu_ly_thieu")

        # Buoc 5: Xu ly trung lap
        gia, xung_dot_gia = self.xu_ly_trung(gia, ["ticker", "date"], "gia_sau_xu_ly_trung")

        danh_muc, xung_dot_mendeley = self.xu_ly_trung(
            danh_muc, ["ticker"], "mendeley_sau_xu_ly_trung"
        )

        api, xung_dot_api = self.xu_ly_trung(api, ["ticker"], "api_sau_xu_ly_trung")

        # Buoc 6: Ghep du lieu
        ma_khong_khop = doi_soat_ma(gia, danh_muc, api)

        bang = ghep_du_lieu(gia, danh_muc, api)
        nhat_ky.record_step("sau_ghep", len(bang))

        # Buoc 7 : Loc co phieu
        bang, loai_co_phieu = self.loc_du_lieu(
            bang, self.quy_tac.loc_co_phieu, "khong_dat_dieu_kien_loc", "sau_loc"
        )

        # Buoc 8 : Phan Nhom
        bang, loai_phan_nhom = self.loc_du_lieu(
            bang, self.quy_tac.phan_nhom, "khong_thuoc_tai_chinh", "sau_phan_nhom"
        )

        # Buoc 9 : Kiem tra gia
        bang, loai_gia = self.loc_du_lieu(
            bang, kiem_tra_gia, "gia_hoac_khoi_luong_khong_hop_le", "sau_kiem_tra_gia"
        )

        phien_bi_loai = pd.concat(
            [loai_co_phieu, loai_phan_nhom, loai_gia], ignore_index=True
        )  # ket noi thanh 1 dataframe , danh index lai

        phien_bi_loai = phien_bi_loai[["ticker", "date", "ly_do"]]
        # Buoc 10: Tinh bien do
        bang = tinh_bien_do(bang)
        nhat_ky.record_step("sau_tinh_bien_do", len(bang))

        # Buoc 11: Chon cac cot dau ra
        cot_dau_ra = [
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
        bang = bang[cot_dau_ra].copy()

        # Luu nhat ky lam sach
        bang.attrs["cleaning_steps"] = nhat_ky.steps
        bang.attrs["cleaning_stats"] = nhat_ky.stats
        bang.attrs["ma_khong_khop"] = ma_khong_khop.to_dict(
            "records"
        )  # chuyen dataframe thanh cac dict luu trong attrs
        bang.attrs["xung_dot_gia"] = xung_dot_gia.to_dict("records")
        bang.attrs["xung_dot_mendeley"] = xung_dot_mendeley.to_dict("records")
        bang.attrs["xung_dot_api"] = xung_dot_api.to_dict("records")
        bang.attrs["phien_bi_loai"] = phien_bi_loai.to_dict("records")
        return bang


def lam_sach(df: pd.DataFrame) -> pd.DataFrame:
    """Lam sach va hop nhat du lieu co phieu.

    Tham so:
        df: Bang du lieu tong hop tu ba nguon.
    Tra ve:
        Bang du lieu sach gom 11 cot va thong ke trong attrs.
    Ngoai le:
        ProjectError: Khi du lieu hoac cau hinh khong hop le.
        KeyError: Khi thieu cot hoac khoa cau hinh.
        pd.errors.MergeError: Khi khoa danh muc khong duy nhat.
    """

    config = load_config()["phan_tich"]
    nhat_ky = CleaningLog()
    quy_tac = CatalogRules(config)

    bo_lam_sach = LamSachDuLieu(nhat_ky, quy_tac)
    return bo_lam_sach.xu_ly(df)


def thong_ke_lam_sach(truoc: pd.DataFrame, sau: pd.DataFrame) -> dict[str, int]:
    """Lay thong ke da ghi nhan trong qua trinh lam sach.

    Tham so:
        truoc: Bang truoc lam sach, giu de dung giao dien chung.
        sau: Bang du lieu sau khi lam sach.
    Tra ve:
        Dictionary chua so luong bon loai loi du lieu.
    Ngoai le:
        ProjectError: Khi thieu thong ke hoac cau hinh loi.
        KeyError: Khi thieu khoa cau hinh bat buoc.
    """

    config = load_config()["phan_tich"]
    nhat_ky = CleaningLog()
    quy_tac = CatalogRules(config)

    bo_lam_sach = LamSachDuLieu(nhat_ky, quy_tac)

    return bo_lam_sach.lay_thong_ke(sau)
