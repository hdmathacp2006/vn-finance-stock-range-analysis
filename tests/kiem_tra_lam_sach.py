"""Chay du lieu that va xuat CSV sau tung buoc lam sach."""

from pathlib import Path
import pandas as pd
from src.bien_do_co_phieu.nap import nap_du_lieu
from src.bien_do_co_phieu.lam_sach import CatalogRules, lam_sach, thong_ke_lam_sach
from src.bien_do_co_phieu.bo_tro_lam_sach import (
    split_sources,
    normalize_text,
    normalize_uppercase,
    convert_data_types,
    handle_missing_data,
    remove_duplicates,
    merge_data,
    validate_prices,
    calculate_price_range,
)

from src.bien_do_co_phieu.cau_hinh import load_config


def tao_file_csv(bang: pd.DataFrame, ten_file: str) -> None:
    thu_muc = Path("data/interim/TEST_LAM_SACH")
    thu_muc.mkdir(parents=True, exist_ok=True)

    bang.to_csv(thu_muc / ten_file, index=False, encoding="utf-8-sig")


def kiem_tra_du_lieu(df: pd.DataFrame) -> pd.DataFrame:
    """Chay tung buoc va luu toan bo du lieu, khong lay mau."""
    tao_file_csv(df, "01_du_lieu_ban_dau.csv")
    config = load_config()["phan_tich"]
    quy_tac = CatalogRules(config)

    # Buoc 2: Tach nguon
    gia, danh_muc, api = split_sources(df)

    gia = gia.replace(r"^\s*$", pd.NA, regex=True)
    danh_muc = danh_muc.replace(r"^\s*$", pd.NA, regex=True)
    api = api.replace(r"^\s*$", pd.NA, regex=True)

    tao_file_csv(gia, "02a_bang_gia.csv")
    tao_file_csv(danh_muc, "02b_bang_mendeley.csv")
    tao_file_csv(api, "02c_bang_api.csv")

    # Buoc 3: Chuan hoa ticker va san
    for bang in [gia, danh_muc, api]:
        bang["ticker"] = normalize_uppercase(bang["ticker"])
    tao_file_csv(gia, "03a_gia_chuan_hoa_ticker.csv")
    tao_file_csv(danh_muc, "03b_mendeley_chuan_hoa_ticker.csv")
    tao_file_csv(api, "03c_api_chuan_hoa_ticker.csv")

    # Buoc 4: Chuan hoa chuoi
    for cot in ["company_history", "industry"]:
        danh_muc[cot] = normalize_text(danh_muc[cot])
    for cot in ["company_api", "sector"]:
        api[cot] = normalize_text(api[cot])
    tao_file_csv(danh_muc, "04a_mendeley_chuan_hoa_chuoi.csv")
    tao_file_csv(api, "04b_api_chuan_hoa_chuoi.csv")

    # Buoc 5: Chuan hoa san
    danh_muc["market_history"] = normalize_uppercase(danh_muc["market_history"])
    api["market_api"] = normalize_uppercase(api["market_api"])
    tao_file_csv(danh_muc, "05a_mendeley_chuan_hoa_san.csv")
    tao_file_csv(api, "05b_api_chuan_hoa_san.csv")

    # Buoc 6: Chuyen kieu du lieu
    gia = convert_data_types(gia, config["dinh_dang_ngay"])
    tao_file_csv(gia, "06_chuyen_kieu.csv")
    print(gia.dtypes)

    # Buoc 7: Xu ly du lieu thieu
    cot_bat_buoc = ["ticker", "date", "open", "high", "low", "close", "volume"]
    gia = handle_missing_data(gia, cot_bat_buoc)
    danh_muc = handle_missing_data(danh_muc, ["ticker"])
    api = handle_missing_data(api, ["ticker"])
    tao_file_csv(gia, "07a_gia_xu_ly_thieu.csv")
    tao_file_csv(danh_muc, "07b_mendeley_xu_ly_thieu.csv")
    tao_file_csv(api, "07c_api_xu_ly_thieu.csv")

    # Buoc 8: Xu ly trung lap
    gia = remove_duplicates(gia, ["ticker", "date"])
    danh_muc = remove_duplicates(danh_muc, ["ticker"])
    api = remove_duplicates(api, ["ticker"])

    tao_file_csv(gia, "08a_gia_xu_ly_trung.csv")
    tao_file_csv(danh_muc, "08b_mendeley_xu_ly_trung.csv")
    tao_file_csv(api, "08c_api_xu_ly_trung.csv")

    # Buoc 9: Ghep du lieu
    bang = merge_data(gia, danh_muc, api)
    tao_file_csv(bang, "09_ghep_du_lieu.csv")

    # Buoc 10: Loc co phieu
    bang = quy_tac.filter_stocks(bang)
    tao_file_csv(bang, "10_loc_co_phieu.csv")

    # Buoc 11: Phan nhom
    bang = quy_tac.classify_stocks(bang)
    tao_file_csv(bang, "11_phan_nhom.csv")

    # Buoc 12: Kiem tra gia
    bang = validate_prices(bang)
    tao_file_csv(bang, "12_kiem_tra_gia.csv")

    # Buoc 13: Tinh bien do
    bang = calculate_price_range(bang)
    tao_file_csv(bang, "13_tinh_bien_do.csv")

    # Buoc 14: Chon cac cot dau ra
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
    bang = bang[cot_dau_ra]
    tao_file_csv(bang, "14_du_lieu_sach.csv")
    return bang


def main() -> None:
    df = nap_du_lieu("data/raw")

    # Kiem tra tung buoc
    bang = kiem_tra_du_lieu(df)

    # Kiem tra ham lam sach chinh
    sau = lam_sach(df)
    pd.testing.assert_frame_equal(bang, sau)

    print("Kich thuoc cuoi cung:", sau.shape)
    print("So ma co phieu:", sau["ticker"].nunique())

    print("Nhat ky lam sach:")
    print(sau.attrs["cleaning_steps"])

    print("Thong ke loi:")
    print(thong_ke_lam_sach(df, sau))

    # Xuat bang ma khong khop
    ma_khong_khop = pd.DataFrame(
        sau.attrs["ma_khong_khop"], columns=["ticker", "thieu_mendeley", "thieu_api"]
    )

    tao_file_csv(ma_khong_khop, "b5_khoa_khong_khop.csv")

    # Xuat bang phien bi loai
    phien_bi_loai = pd.DataFrame(
        sau.attrs["phien_bi_loai"], columns=["ticker", "date", "ly_do"]
    )

    tao_file_csv(phien_bi_loai, "b6_phien_bi_loai.csv")
    so_phien_bi_loai = sau.attrs["cleaning_steps"]["sau_ghep"] - len(sau)

    print("So phien bi loai:", so_phien_bi_loai)
    print("So phien ghi nhan:", len(phien_bi_loai))
    assert so_phien_bi_loai == len(phien_bi_loai)


if __name__ == "__main__":
    main()
