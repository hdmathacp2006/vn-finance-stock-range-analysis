"""Chay du lieu that va xuat CSV sau tung buoc lam sach."""
from pathlib import Path
import pandas as pd
from src.bien_do_co_phieu.nap import nap_du_lieu
from src.bien_do_co_phieu.lam_sach import (
    tach_nguon, chuan_hoa_chuoi, chuan_hoa_chu_hoa,
    chuyen_kieu_du_lieu, xu_ly_du_lieu_thieu, xu_ly_trung_lap,
    ghep_du_lieu, loc_co_phieu, phan_nhom, kiem_tra_gia, tinh_bien_do,
)


def tao_file_csv(bang: pd.DataFrame, ten_file: str) -> None:
    """Xuat bang du lieu trung gian thanh CSV.

    Tham so:
        bang: Bang du lieu can xuat.
        ten_file: Ten tep CSV.
    Tra ve:
        None.
    Ngoai le:
        OSError: Khi khong the tao thu muc hoac ghi tep.
    """
    thu_muc = Path("data/interim/TEST_LAM_SACH")
    thu_muc.mkdir(parents=True, exist_ok=True)  # Tạo thư mục nếu chưa có

    bang.to_csv(thu_muc / ten_file, index=False, encoding="utf-8-sig")
    print(f"{ten_file}: {len(bang)} dong")  # Xem số dòng sau mỗi bước


def kiem_tra_du_lieu(df: pd.DataFrame) -> pd.DataFrame:
    """Chay tung buoc va xuat du lieu de doi chieu.

    Tham so:
        df: Bang du lieu tho gom ba nguon.
    Tra ve:
        Bang du lieu sau khi lam sach.
    Ngoai le:
        Truyen tiep loi tu cac ham lam sach va thao tac ghi tep.
    """
    
    tao_file_csv(df, "01_du_lieu_ban_dau.csv")

    # Buoc 2: Tach nguon
    gia, danh_muc, api = tach_nguon(df)
    tao_file_csv(gia, "02a_bang_gia.csv")
    tao_file_csv(danh_muc, "02b_bang_mendeley.csv")
    tao_file_csv(api, "02c_bang_api.csv")

    # Buoc 3: Chuan hoa ticker va san
    for bang in [gia, danh_muc, api]:
        bang["ticker"] = chuan_hoa_chu_hoa(bang["ticker"])
    tao_file_csv(gia, "03a_gia_chuan_hoa_ticker.csv")
    tao_file_csv(danh_muc, "03b_mendeley_chuan_hoa_ticker.csv")
    tao_file_csv(api, "03c_api_chuan_hoa_ticker.csv")

    # Buoc 4: Chuan hoa chuoi
    for cot in ["company_history", "industry"]:
        danh_muc[cot] = chuan_hoa_chuoi(danh_muc[cot])
    for cot in ["company_api", "sector"]:
        api[cot] = chuan_hoa_chuoi(api[cot])
    tao_file_csv(danh_muc, "04a_mendeley_chuan_hoa_chuoi.csv")
    tao_file_csv(api, "04b_api_chuan_hoa_chuoi.csv")

    # Buoc 5: Chuan hoa san
    danh_muc["market_history"] = chuan_hoa_chu_hoa(danh_muc["market_history"])
    api["market_api"] = chuan_hoa_chu_hoa(api["market_api"])
    tao_file_csv(danh_muc, "05a_mendeley_chuan_hoa_san.csv")
    tao_file_csv(api, "05b_api_chuan_hoa_san.csv")

    # Buoc 6: Chuyen kieu du lieu
    gia = chuyen_kieu_du_lieu(gia)
    tao_file_csv(gia, "06_chuyen_kieu.csv")
    print(gia.dtypes)

    # Buoc 7: Xu ly du lieu thieu
    cot_bat_buoc = ["ticker", "date", "open", "high", "low", "close", "volume"]
    gia = xu_ly_du_lieu_thieu(gia, cot_bat_buoc)
    danh_muc = xu_ly_du_lieu_thieu(danh_muc, ["ticker"])
    api = xu_ly_du_lieu_thieu(api, ["ticker"])
    tao_file_csv(gia, "07a_gia_xu_ly_thieu.csv")
    tao_file_csv(danh_muc, "07b_mendeley_xu_ly_thieu.csv")
    tao_file_csv(api, "07c_api_xu_ly_thieu.csv")

    # Buoc 8: Xu ly trung lap
    gia = xu_ly_trung_lap(gia)
    danh_muc = xu_ly_trung_lap(danh_muc)
    api = xu_ly_trung_lap(api)
    tao_file_csv(gia, "08a_gia_xu_ly_trung.csv")
    tao_file_csv(danh_muc, "08b_mendeley_xu_ly_trung.csv")
    tao_file_csv(api, "08c_api_xu_ly_trung.csv")

    # Buoc 9: Ghep du lieu
    bang = ghep_du_lieu(gia, danh_muc, api)
    tao_file_csv(bang, "09_ghep_du_lieu.csv")

    # Buoc 10: Loc co phieu
    bang = loc_co_phieu(bang)
    tao_file_csv(bang, "10_loc_co_phieu.csv")

    # Buoc 11: Phan nhom
    bang = phan_nhom(bang)
    tao_file_csv(bang, "11_phan_nhom.csv")

    # Buoc 12: Kiem tra gia
    bang = kiem_tra_gia(bang)
    tao_file_csv(bang, "12_kiem_tra_gia.csv")

    # Buoc 13: Tinh bien do
    bang = tinh_bien_do(bang)
    tao_file_csv(bang, "13_tinh_bien_do.csv")

    # Buoc 14: Chon cac cot dau ra
    cot_dau_ra = ["ticker", "date", "open", "high", "low", "close", "volume", "market", "group", "subgroup", "range_pct"]
    bang = bang[cot_dau_ra]
    tao_file_csv(bang, "14_du_lieu_sach.csv")
    return bang


   
if __name__ == "__main__":
    df = nap_du_lieu("data/raw")
    bang = kiem_tra_du_lieu(df)
    print("Kich thuoc cuoi cung:", bang.shape)
    print("So ma co phieu:", bang["ticker"].nunique())
