from .nap import nap_du_lieu
import pandas as pd  
from pathlib import Path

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
        errors="coerce"  # Ngày không hợp lệ thành NaT
    )

    cot_so = ["open", "high", "low", "close", "volume"]

    for cot in cot_so:
        bang[cot] = pd.to_numeric(
            bang[cot],
            errors="coerce"  # Giá trị sai thành giá trị thiếu
        )
    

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
    """

    bang = bang.replace("", pd.NA)  # Đổi chuỗi rỗng thành NA
    bang = bang.dropna(subset=cot)  # Loại dòng thiếu

    return bang


def xu_ly_trung_lap(bang: pd.DataFrame) -> pd.DataFrame:
    """Loai cac ban ghi giong nhau hoan toan, giu ban ghi dau.

    Tham so:
        bang: Bang du lieu can loai ban ghi trung lap.
    Tra ve:
        Bang da loai cac dong trung lap hoan toan.
    Ngoai le:
        Khong chu dong phat sinh ngoai le.
    """

    bang = bang.drop_duplicates(keep="first")  # Giữ bản ghi đầu

    return bang

def ghep_du_lieu(gia: pd.DataFrame, danh_muc: pd.DataFrame , api: pd.DataFrame) ->pd.DataFrame :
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
    gia = gia[["ticker","date","open","high","low","close","volume"]] # Lay nhieu cot nen dung [[]]
    danh_muc = danh_muc[["ticker", "company_history","industry", "market_history"]]
    api = api[["ticker", "company_api","sector", "market_api"]]

    #Ghep bang gia voi bang danh muc
    bang = gia.merge(
    danh_muc,  # Bảng cần ghép vào
    on="ticker",  # Ghép dựa trên mã cổ phiếu
    how="left",  # Giữ tất cả dòng của bảng gia
    validate="many_to_one"  # Nhiều phiên ứng với một mã
    )

    bang = bang.merge(api, on="ticker", how="left",validate="many_to_one")  # Ghép API

    if len(bang) != len(gia) : # kiem tra so dong co thay doi ko
        raise ProjectError("So dong thay doi sau khi ghep.")
    return bang

def loc_co_phieu(bang: pd.DataFrame) -> pd.DataFrame:
    """Loc co phieu cung san, san hop le va du thong tin nganh.

    Tham so:
        bang: Bang du lieu sau khi ghep ba nguon.
    Tra ve:
        Bang chi con cac dong thoa ca ba dieu kien loc.
    Ngoai le:
        KeyError: Khi thieu cot hoac khoa cau hinh can thiet.
        ProjectError: Khi load_config bao loi cau hinh.
    """

    config = load_config()["phan_tich"] #Doc cau hinh
    san = config["thi_truong"] #lay danh sach san hop le

    bang = bang.replace("",pd.NA) # Xu ly chuoi rong
    #Dk1 : Cung san
    cung_san = bang["market_history"] == bang["market_api"]

    #DK2 : San Hop Le
    san_hop_le = bang["market_history"].isin(san)

    #DK3 : du thong tin nganh
    du_nganh = bang["industry"].notna() & bang["sector"].notna()

    dieu_kien = cung_san & san_hop_le & du_nganh
    return bang[dieu_kien]

def phan_nhom(bang: pd.DataFrame) -> pd.DataFrame:
    """Phan nhom co phieu tai chinh theo hai nguon danh muc.

    Tham so:
        bang: Bang co phieu da loc theo san va thong tin nganh.
    Tra ve:
        Bang co them group, subgroup, market va da loai cac dong
        khong thuoc nganh tai chinh o ca hai nguon.
    Ngoai le:
        KeyError: Khi thieu cot hoac khoa cau hinh can thiet.
        ProjectError: Khi load_config bao loi cau hinh.
    """

    bang = bang.copy()
    config = load_config()["phan_tich"] # Doc cau hinh


    nganh_tai_chinh = config["nganh_tai_chinh"]
    sector_tai_chinh = config["sector_tai_chinh"]

    #kiem tra co phieu co thuoc tai chinh ko
    tai_chinh_mendeley = bang["industry"].isin(nganh_tai_chinh)
    tai_chinh_api = bang["sector"] == sector_tai_chinh

    bang["group"] = pd.NA
    bang["subgroup"]=pd.NA
    # Cả hai nguồn đều xếp vào ngành tài chính
    ca_hai = tai_chinh_mendeley & tai_chinh_api

    # Chỉ nguồn Mendeley xếp vào tài chính
    chi_mendeley = tai_chinh_mendeley & ~tai_chinh_api

    # Chỉ nguồn API xếp vào tài chính
    chi_api = ~tai_chinh_mendeley & tai_chinh_api

    #Dua vao bang group
    bang.loc[ca_hai,"group"] = "ca_hai"
    bang.loc[chi_mendeley|chi_api,"group"] = "chi_mot"

    #Dua vao bang subgroup
    bang.loc[ca_hai,"subgroup"] = "ca_hai"
    bang.loc[chi_mendeley,"subgroup"]= "chi_mendeley"
    bang.loc[chi_api,"subgroup"] = "chi_hugging_face"

    bang["market"] = bang["market_history"]

    return bang.dropna(subset=["group"]) # loai nhung cot ko co trong bang

def kiem_tra_gia(bang : pd.DataFrame) -> pd.DataFrame:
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
    #Dk 1 : Khoi luong giao dich phai duong
    khoi_luong_hop_le = bang["volume"] > 0

    #Dk2 : Tat ca gia phai duong
    gia_duong = (bang["open"]>0) & (bang["high"]>0) & (bang["low"] >0)& (bang["close"] >0 )

    #Dk3 : Gia cao nhat hop le
    gia_cao_nhat_hop_le = (bang["high"] >= bang["open"]) & (bang["high"] >= bang["low"] ) & ((bang["high"] >= bang["close"] ))

    #DK4 : Gia thap nhat hop le
    gia_thap_nhat_hop_le = (bang["low"] <= bang["open"]) & (bang["low"] <= bang["high"] ) & ((bang["low"] <= bang["close"] ))

    dieu_kien = khoi_luong_hop_le & gia_duong & gia_cao_nhat_hop_le & gia_thap_nhat_hop_le
    return bang[dieu_kien]  

def tinh_bien_do(bang: pd.DataFrame) ->pd.DataFrame:
    """Tinh phan tram bien do dao dong gia cua tung phien.

    Tham so:
        bang: Bang gia da kiem tra hop le, co gia mo cua duong.
    Tra ve:
        Bang moi co cot range_pct, tinh bang 100 * (high - low)
        chia cho open va lam tron den hai chu so thap phan.
    Ngoai le:
        KeyError: Khi thieu cot high, low hoac open.
        TypeError: Khi cac cot gia khong ho tro phep tinh.
    """

    bang = bang.copy()

    bang["range_pct"] = ((bang["high"]-bang["low"])/bang["open"]  * 100).round(2)

    return bang

def tao_file_csv(bang: pd.DataFrame, ten_file: str) -> None:
    """Xuat DataFrame thanh tep CSV trong thu muc TEST_DU_LIEU.

    Tham so:
        bang: Bang du lieu can xuat ra tep.
        ten_file: Ten tep CSV can tao.
    Tra ve:
        None.
    Ngoai le:
        OSError: Khi khong the tao thu muc hoac ghi tep.
    """

    thu_muc = Path("TEST_DU_LIEU")
    thu_muc.mkdir(exist_ok=True)

    bang.to_csv(
        thu_muc / ten_file,
        index=False,
        encoding="utf-8-sig"
    ) 

def lam_sach(df: pd.DataFrame) -> pd.DataFrame:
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
    if df.empty:
        raise ProjectError("Bang du lieu rong.")

    # Khoi tao nhat ky
    nhat_ky = CleaningLog()
    nhat_ky.record_step("du_lieu_ban_dau", len(df))
    
   

    # Buoc 1: Tach nguon
    gia, danh_muc, api = tach_nguon(df)

    nhat_ky.record_step("bang_gia", len(gia))
    nhat_ky.record_step("bang_mendeley", len(danh_muc))
    nhat_ky.record_step("bang_api", len(api))

    # Buoc 2: Chuan hoa cot de ghep bang
    for bang in [gia, danh_muc, api]:
        bang["ticker"] = chuan_hoa_chu_hoa(bang["ticker"])

    # Chuan hoa Mendeley
    for cot in ["company_history", "industry"]:
        danh_muc[cot] = chuan_hoa_chuoi(danh_muc[cot])

    # Chuan hoa API
    for cot in ["company_api", "sector"]:
        api[cot] = chuan_hoa_chuoi(api[cot])

    # Chuan hoa san giao dich
    danh_muc["market_history"] = chuan_hoa_chu_hoa(danh_muc["market_history"])
    api["market_api"] = chuan_hoa_chu_hoa(api["market_api"])

    nhat_ky.record_step("gia_sau_chuan_hoa", len(gia))
    nhat_ky.record_step("mendeley_sau_chuan_hoa", len(danh_muc))
    nhat_ky.record_step("api_sau_chuan_hoa", len(api))

    # Buoc 3: Chuyen kieu du lieu
    gia = chuyen_kieu_du_lieu(gia)
    nhat_ky.record_step("sau_chuyen_kieu", len(gia))

    # Buoc 4: Xu ly du lieu thieu
    cot_bat_buoc = ["ticker", "date", "open", "high", "low", "close", "volume"]
    gia = xu_ly_du_lieu_thieu(gia, cot_bat_buoc)
    danh_muc = xu_ly_du_lieu_thieu(danh_muc, ["ticker"])
    api = xu_ly_du_lieu_thieu(api, ["ticker"])

    nhat_ky.record_step("gia_sau_xu_ly_thieu", len(gia))
    nhat_ky.record_step("mendeley_sau_xu_ly_thieu", len(danh_muc))
    nhat_ky.record_step("api_sau_xu_ly_thieu", len(api))

    # Buoc 5: Xu ly trung lap
    gia = xu_ly_trung_lap(gia)
    danh_muc = xu_ly_trung_lap(danh_muc)
    api = xu_ly_trung_lap(api)

    nhat_ky.record_step("gia_sau_xu_ly_trung", len(gia))
    nhat_ky.record_step("mendeley_sau_xu_ly_trung", len(danh_muc))
    nhat_ky.record_step("api_sau_xu_ly_trung", len(api))

    # Buoc 6: Ghep du lieu
    bang = ghep_du_lieu(gia, danh_muc, api)
    nhat_ky.record_step("sau_ghep", len(bang))

    # Buoc 7: Loc co phieu
    bang = loc_co_phieu(bang)
    nhat_ky.record_step("sau_loc", len(bang))

    # Buoc 8: Phan nhom
    bang = phan_nhom(bang)
    nhat_ky.record_step("sau_phan_nhom", len(bang))

    # Buoc 9: Kiem tra gia
    bang = kiem_tra_gia(bang)
    nhat_ky.record_step("sau_kiem_tra_gia", len(bang))

    # Buoc 10: Tinh bien do
    bang = tinh_bien_do(bang)
    nhat_ky.record_step("sau_tinh_bien_do", len(bang))

    # Buoc 11: Chon cac cot dau ra
    cot_dau_ra = ["ticker", "date", "open", "high", "low", "close", "volume", "market", "group", "subgroup", "range_pct"]
    bang = bang[cot_dau_ra].copy()

    # Luu nhat ky lam sach
    bang.attrs["cleaning_steps"] = nhat_ky.steps

    return bang
