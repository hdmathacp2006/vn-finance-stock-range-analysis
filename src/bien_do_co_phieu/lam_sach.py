from collections.abc import Callable
import pandas as pd

from .bo_tro_lam_sach import (
    CatalogRules,
    chuan_hoa_chu_hoa,
    chuan_hoa_chuoi,
    chuyen_kieu_du_lieu,
    dem_chuan_hoa,
    dem_gia_tri_thieu,
    doi_soat_ma,
    ghep_du_lieu,
    ghi_phien_bi_loai,
    kiem_tra_gia,
    tach_nguon,
    tim_xung_dot,
    tinh_bien_do,
    xu_ly_du_lieu_thieu,
    xu_ly_trung_lap,
)
from .cau_hinh import load_config
from .lop_co_so import CleaningLog, ProjectError, validate_columns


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
