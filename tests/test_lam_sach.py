import pandas as pd
import pytest

from src.bien_do_co_phieu.lam_sach import (
    lam_sach,
    xu_ly_du_lieu_thieu,
    thong_ke_lam_sach,
)

from src.bien_do_co_phieu.lop_co_so import ProjectError


def test_lam_sach_bang_rong() ->None:
    """Kiem tra truong hop bang du lieu rong."""
    df = pd.DataFrame(columns = ["nguon" , "ticker"])

    with pytest.raises(ProjectError):
        lam_sach(df)

def test_xu_ly_du_lieu_thieu_cot_toan_thieu() -> None:
    """Kiem tra truong hop thieu cot bat buoc . """
    df = pd.DataFrame({"nguon" :["gia"]})

    with pytest.raises(ProjectError):
        lam_sach(df)

def test_xu_ly_cot_du_lieu_thieu() ->None:
    """Kiem tra cot abt buoc toan gia tri thieu."""
    bang = pd.DataFrame({"ticker": ["VCB","VCB"],
                        "open": [None,None]})

    with pytest.raises(ProjectError):
        xu_ly_du_lieu_thieu(bang,["open"])

def tao_du_lieu_mau() -> pd.DataFrame:
    """Tao du lieu mau tu ba nguon."""

    gia = pd.DataFrame({
        "nguon": ["gia"],
        "ticker": [" vcb "],
        "date": ["2022-01-04"],
        "open": ["100"],
        "high": ["110"],
        "low": ["90"],
        "close": ["105"],
        "volume": ["1000"]
    })

    danh_muc = pd.DataFrame({
        "nguon": ["mendeley"],
        "ticker": ["VCB"],
        "company_history": ["Vietcombank"],
        "industry": ["Trung gian tín dụng và các hoạt động liên quan"],
        "market_history": ["HOSE"]
    })

    api = pd.DataFrame({
        "nguon": ["api"],
        "ticker": ["VCB"],
        "company_api": ["Vietcombank"],
        "sector": ["Finance"],
        "market_api": ["HOSE"]
    })

    return pd.concat(
        [gia, danh_muc, api],
        ignore_index=True
    )

def test_lam_sach_binh_thuong() -> None:
    """Kiem tra ket qua lam tu du lieu mau ."""
    df = tao_du_lieu_mau()
    sau = lam_sach(df)

    assert sau.shape == (1,11)
    assert sau.iloc[0]["ticker"] == "VCB"
    assert sau.iloc[0]["market"] == "HOSE"
    assert sau.iloc[0]["group"] == "ca_hai"
    assert sau.iloc[0]["subgroup"] == "ca_hai"
    assert sau.iloc[0]["range_pct"] == pytest.approx(20.0)

def tao_du_lieu_loi() -> pd.DataFrame:
    """Tao du lieu mau co cac loi lam sach."""
    df = tao_du_lieu_mau()

    dong_trung = df.iloc[[0]].copy()

    dong_thieu = df.iloc[[0]].copy()
    dong_thieu["date"] = "2022-01-05"
    dong_thieu["volume"] = None

    dong_sai = df.iloc[[0]].copy()
    dong_sai["date"] = "2022-01-06"
    dong_sai["open"] = "abc"

    return pd.concat(
        [df, dong_trung, dong_thieu, dong_sai],
        ignore_index=True
    )

@pytest.mark.parametrize("so_trung_luc_nap", [0, 1])
def test_thong_ke_lam_sach_binh_thuong(so_trung_luc_nap: int) -> None:
    """Doi chieu thong ke va tranh dem lai dong trung tu buoc nap."""
    df = pd.read_csv("tests/du_lieu_mau/lam_sach_mau.csv", dtype=str)
    df.attrs["gia_tho_trung"] = so_trung_luc_nap

    sau = lam_sach(df)

    thong_ke = thong_ke_lam_sach(df, sau)

    dap_an = {
        "gia_tri_thieu": 1,
        "ban_ghi_trung": 1,
        "kieu_sai": 1,
        "danh_muc_chuan_hoa": 4
    }

    assert thong_ke == dap_an
    assert len(sau) == 1

def test_thong_ke_lam_sach_thieu_thong_ke() -> None:
    """Kiem tra truong hop khong co thong ke"""
    df = tao_du_lieu_mau()
    sau = lam_sach(df)

    del sau.attrs["cleaning_stats"] #xoa attrs["cleaning_stats"] khoi doi tuong sau

    with pytest.raises(ProjectError):
        thong_ke_lam_sach(df,sau)

def test_lam_sach_khong_lam_thay_doi_du_lieu_goc() -> None:
    """Kiem tra du lieu goc khong bi thay doi ."""
    df = tao_du_lieu_loi()
    truoc = df.copy()

    lam_sach(df)
    pd.testing.assert_frame_equal(df, truoc ,check_exact=True) # so sanh 2 DataFrame , ko chap nhan sai so (float)

def test_lam_sach_tinh_nhat_quan() -> None:
    """Kiem tra hai lan lam sach cho cung ket qua"""
    df = tao_du_lieu_loi()

    sau_1 =lam_sach(df)
    sau_2 = lam_sach(df)

    pd.testing.assert_frame_equal(sau_1,sau_2,check_exact=True)

    assert sau_1.attrs == sau_2.attrs

