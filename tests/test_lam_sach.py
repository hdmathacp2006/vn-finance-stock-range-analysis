"""Kiem thu lam sach va thong ke khuyet tat."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.bien_do_co_phieu.lam_sach import (
    handle_missing_data,
    lam_sach,
    thong_ke_lam_sach,
)
from src.bien_do_co_phieu.lop_co_so import ProjectError


def test_lam_sach_bang_rong() -> None:
    """Kiem tra ProjectError khi DataFrame dau vao rong."""
    df = pd.DataFrame(columns=["nguon", "ticker"])

    # pytest.raises kiểm tra hàm BẮT BUỘC phải ném ProjectError; không ném lỗi là test fail
    with pytest.raises(ProjectError):
        lam_sach(df)


def test_lam_sach_thieu_cot() -> None:
    """Kiem tra ProjectError khi thieu cot bat buoc."""
    df = pd.DataFrame({"nguon": ["gia"]})

    # pytest.raises kiểm tra hàm BẮT BUỘC phải ném ProjectError; không ném lỗi là test fail
    with pytest.raises(ProjectError):
        lam_sach(df)


def test_xu_ly_du_lieu_thieu_cot_toan_thieu() -> None:
    """Kiem tra ProjectError khi toan bo cot bat buoc bi thieu."""
    table = pd.DataFrame({"ticker": ["VCB", "VCB"], "open": [None, None]})

    with pytest.raises(ProjectError):
        handle_missing_data(table, ["open"])


def build_sample_data() -> pd.DataFrame:
    """Tao DataFrame hop le toi thieu tu ba nguon."""
    prices = pd.DataFrame(
        {
            "nguon": ["gia"],
            "ticker": [" vcb "],
            "date": ["2022-01-04"],
            "open": ["100"],
            "high": ["110"],
            "low": ["90"],
            "close": ["105"],
            "volume": ["1000"],
        }
    )

    catalog = pd.DataFrame(
        {
            "nguon": ["mendeley"],
            "ticker": ["VCB"],
            "company_history": ["Vietcombank"],
            "industry": ["Trung gian tín dụng và các hoạt động liên quan"],
            "market_history": ["HOSE"],
        }
    )

    api = pd.DataFrame(
        {
            "nguon": ["api"],
            "ticker": ["VCB"],
            "company_api": ["Vietcombank"],
            "sector": ["Finance"],
            "market_api": ["HOSE"],
        }
    )

    return pd.concat([prices, catalog, api], ignore_index=True)


def test_lam_sach_binh_thuong() -> None:
    """Kiem tra cot, nhan va range_pct cua bang sach hop le."""
    df = build_sample_data()
    cleaned = lam_sach(df)

    assert cleaned.shape == (1, 13)
    assert cleaned.iloc[0]["ticker"] == "VCB"
    assert cleaned.iloc[0]["market"] == "HOSE"
    assert cleaned.iloc[0]["group"] == "ca_hai"
    assert cleaned.iloc[0]["subgroup"] == "ca_hai"
    # approx so sánh số thực có dung sai nhỏ: (110 - 90) / 100 * 100 = 20.0%
    assert cleaned.iloc[0]["range_pct"] == pytest.approx(20.0)


def build_dirty_sample_data() -> pd.DataFrame:
    """Tao du lieu mau co dong trung, thieu va gia tri loi."""
    df = build_sample_data()

    # Dòng trùng y hệt dòng giá đầu tiên (iloc[[0]] giữ dạng DataFrame 1 dòng)
    dup_row = df.iloc[[0]].copy()

    # Dòng bị thiếu khối lượng (volume = None) ở ngày khác
    missing_row = df.iloc[[0]].copy()
    missing_row["date"] = "2022-01-05"
    missing_row["volume"] = None

    # Dòng bị sai kiểu dữ liệu (open = "abc" thay vì số)
    bad_type_row = df.iloc[[0]].copy()
    bad_type_row["date"] = "2022-01-06"
    bad_type_row["open"] = "abc"

    return pd.concat([df, dup_row, missing_row, bad_type_row], ignore_index=True)


# Chạy test này 2 lần với raw_dup_count = 0 rồi = 1 để đảm bảo không cộng trùng log lúc nạp
@pytest.mark.parametrize("raw_dup_count", [0, 1])
def test_thong_ke_lam_sach_binh_thuong(raw_dup_count: int) -> None:
    """Doi chieu bo dem tinh tay, tranh dem trung hai lan."""
    df = pd.read_csv("tests/du_lieu_mau/lam_sach_mau.csv", dtype=str)
    df.attrs["gia_tho_trung"] = raw_dup_count

    cleaned = lam_sach(df)
    stats = thong_ke_lam_sach(df, cleaned)

    expected = {
        "gia_tri_thieu": 1,
        "ban_ghi_trung": 1,
        "kieu_sai": 1,
        "danh_muc_chuan_hoa": 4,
    }

    assert stats == expected
    assert len(cleaned) == 1


def test_thong_ke_lam_sach_thieu_thong_ke() -> None:
    """Kiem tra ProjectError khi thieu cleaning_stats trong attrs."""
    df = build_sample_data()
    cleaned = lam_sach(df)

    stats = cleaned.attrs["cleaning_stats"]
    # Thử 3 kiểu làm hỏng stats: thừa khóa, số âm, và kiểu bool (True) -> đều phải báo lỗi
    for invalid in (dict(stats, extra=1), dict(stats, kieu_sai=-1), dict(stats, kieu_sai=True)):
        cleaned.attrs["cleaning_stats"] = invalid
        with pytest.raises(ProjectError):
            thong_ke_lam_sach(df, cleaned)

    # Xóa hẳn khóa cleaning_stats trong attrs -> cũng phải báo ProjectError
    del cleaned.attrs["cleaning_stats"]

    with pytest.raises(ProjectError):
        thong_ke_lam_sach(df, cleaned)


def test_lam_sach_khong_lam_thay_doi_du_lieu_goc() -> None:
    """Kiem tra lam sach khong thay doi DataFrame dau vao."""
    df = build_dirty_sample_data()
    before = df.copy()

    lam_sach(df)
    # so sanh 2 DataFrame, ko chap nhan sai so (float)
    pd.testing.assert_frame_equal(df, before, check_exact=True)


def test_lam_sach_tinh_nhat_quan() -> None:
    """Kiem tra hai lan goi lam_sach cho cung ket qua."""
    df = build_dirty_sample_data()

    cleaned_1 = lam_sach(df)
    cleaned_2 = lam_sach(df)

    pd.testing.assert_frame_equal(cleaned_1, cleaned_2, check_exact=True)
    assert cleaned_1.attrs == cleaned_2.attrs


def test_thong_ke_lam_sach_khong_cong_chan_doan_khi_nap() -> None:
    """Dem moi dong trung duoc xu ly mot lan."""
    df = pd.read_csv("tests/du_lieu_mau/lam_sach_mau.csv", dtype=str)
    # Gắn thêm thông tin chẩn đoán lúc nạp để kiểm chứng thong_ke_lam_sach không cộng lặp
    df.attrs.update(gia_tho_trung=1, thieu_ngoai_ky=2, sai_kieu_ngoai_ky=3)

    assert thong_ke_lam_sach(df, lam_sach(df)) == {
        "gia_tri_thieu": 1,
        "ban_ghi_trung": 1,
        "kieu_sai": 1,
        "danh_muc_chuan_hoa": 4,
    }


# Chạy 2 lần: gán "inf" vào cột high rồi vào cột volume để kiểm tra lọc giá trị vô hạn
@pytest.mark.parametrize("cot", ["high", "volume"])
def test_lam_sach_loai_gia_tri_vo_han(cot: str) -> None:
    df = build_sample_data()
    # **{cot: "inf"} truyền tên cột động vào assign() (high="inf" hoặc volume="inf")
    dong_loi = df.iloc[[0]].assign(date="2022-01-06", **{cot: "inf"})
    truoc = pd.concat([df, dong_loi], ignore_index=True)

    sau = lam_sach(truoc)

    # Dòng ngày 2022-01-06 chứa "inf" phải bị loại và ghi nhận đúng 1 ô kieu_sai
    assert sau["date"].max() < pd.Timestamp("2022-01-06")
    assert thong_ke_lam_sach(truoc, sau)["kieu_sai"] == 1


def test_xung_dot_khoa_va_trung_hoan_toan() -> None:
    """Dem rieng mot dong lap va hai dong xung dot."""
    base = build_sample_data()
    first = base.iloc[[0]]
    later = first.assign(date="2022-01-05")
    # Gồm: dòng gốc + 1 bản trùng y hệt (bỏ 1) + 1 bản khác close (xung đột -> bỏ cả 2) + ngày mới
    raw = pd.concat([base, first, first.assign(close="106"), later], ignore_index=True)
    result = lam_sach(raw)
    # Chỉ còn lại duy nhất ngày 2022-01-05 không bị xung đột
    assert result["date"].tolist() == [pd.Timestamp("2022-01-05")]
    steps = result.attrs["cleaning_steps"]
    assert steps["gia_sau_xu_ly_trung_trung_het"] == 1
    assert steps["gia_sau_xu_ly_trung_xung_dot"] == 2
    assert thong_ke_lam_sach(raw, result)["ban_ghi_trung"] == 3


def test_reuse_cleaner_resets_log_and_rejects_unknown_source():
    from src.bien_do_co_phieu.cau_hinh import load_config
    from src.bien_do_co_phieu.lam_sach import CatalogRules, LamSachDuLieu
    from src.bien_do_co_phieu.lop_co_so import CleaningLog

    raw = build_dirty_sample_data()
    cleaner = LamSachDuLieu(CleaningLog(), CatalogRules(load_config()["phan_tich"]))
    # Gọi process() 2 lần trên cùng đối tượng cleaner -> log.reset() giúp thống kê không bị cộng dồn
    first, second = cleaner.process(raw), cleaner.process(raw)
    pd.testing.assert_frame_equal(first, second)
    assert first.attrs["cleaning_stats"] == second.attrs["cleaning_stats"]
    # Thêm dòng có nguon="unknown" -> phải báo ProjectError chứa chữ "nguon"
    with pytest.raises(ProjectError, match="nguon"):
        cleaner.process(pd.concat([raw, raw.iloc[[0]].assign(nguon="unknown")]))


def test_lam_sach_window_and_empty_result():
    raw = build_sample_data()
    # Thêm 1 dòng năm 2020 (ngoài khoảng 07/2021-12/2022) -> bị lọc bỏ, vẫn còn 1 dòng hợp lệ
    extra = raw.iloc[[0]].assign(date="2020-01-01")
    result = lam_sach(pd.concat([raw, extra], ignore_index=True))
    assert len(result) == 1
    # Nếu toàn bộ dòng giá đều nằm ngoài khoảng ngày -> bảng rỗng, phải báo ProjectError
    outside = raw.copy()
    outside.loc[outside["nguon"].eq("gia"), "date"] = "2020-01-01"
    with pytest.raises(ProjectError, match="Khong con phien"):
        lam_sach(outside)


def test_thong_ke_lam_sach_sai_cap_bang() -> None:
    raw = build_sample_data()
    clean = lam_sach(raw)
    # Sửa bảng trước hoặc bảng sau -> mã băm SHA-256 lệch -> phải báo ProjectError
    with pytest.raises(ProjectError, match="Bang truoc"):
        thong_ke_lam_sach(raw.assign(high="200"), clean)
    with pytest.raises(ProjectError, match="Bang sach"):
        thong_ke_lam_sach(raw, clean.assign(range_pct=0.0))


def test_lam_sach_ma_na_khong_phai_gia_tri_thieu() -> None:
    # Mã cổ phiếu tên thật là chuỗi "NA" không được nhầm thành ô bị thiếu (pd.NA)
    result = lam_sach(build_sample_data().assign(ticker="NA"))
    assert result["ticker"].tolist() == ["NA"]


def test_lam_sach_lap_du_lieu_va_doi_thang_gia() -> None:
    raw = build_sample_data()
    # Nhân cả 4 cột giá lên 1.000 lần -> biên độ % phải giữ nguyên 20.0 (bất biến theo thang đo)
    for col in ["open", "high", "low", "close"]:
        raw.loc[0, col] = str(int(raw.loc[0, col]) * 1000)
    # Nhân đôi toàn bộ 3 bảng (giá, Mendeley, API) -> loại đúng 3 dòng trùng hoàn toàn
    raw = pd.concat([raw, raw], ignore_index=True)
    result = lam_sach(raw)
    assert result["range_pct"].tolist() == [20.0]
    assert thong_ke_lam_sach(raw, result)["ban_ghi_trung"] == 3


def test_catalog_joiner_join_and_audit_keeps_rows_and_flags_unmatched() -> None:
    """Kiem tra ghep giu nguyen so phien va doi soat dung co ma thieu."""
    from src.bien_do_co_phieu.ghep_danh_muc import CatalogJoiner

    prices = pd.DataFrame(
        {
            "ticker": ["VCB", "AAA", "BBB", "CCC", "CCC"],
            "date": ["2022-01-04", "2022-01-04", "2022-01-04", "2022-01-04", "2022-01-05"],
            "open": [100, 10, 20, 30, 31],
            "high": [110, 11, 22, 33, 34],
            "low": [90, 9, 18, 28, 29],
            "close": [105, 10, 21, 31, 32],
            "volume": [1000, 100, 200, 300, 350],
        }
    )
    catalog = pd.DataFrame(
        {
            "ticker": ["VCB", "BBB"],
            "company_history": ["Vietcombank", "Cong ty B"],
            "industry": ["Trung gian tín dụng và các hoạt động liên quan", "Khac"],
            "market_history": ["HOSE", "HNX"],
        }
    )
    api = pd.DataFrame(
        {
            "ticker": ["VCB", "AAA"],
            "company_api": ["Vietcombank", "Cong ty A"],
            "sector": ["Finance", "Finance"],
            "market_api": ["HOSE", "UPCOM"],
        }
    )
    prices_orig, catalog_orig, api_orig = prices.copy(), catalog.copy(), api.copy()

    merged, unmatched = CatalogJoiner().join_and_audit(prices, catalog, api)

    # Hai phep ghep trai giu nguyen so dong phien va khong sua bang dau vao
    assert len(merged) == len(prices) == 5
    pd.testing.assert_frame_equal(prices, prices_orig, check_exact=True)
    pd.testing.assert_frame_equal(catalog, catalog_orig, check_exact=True)
    pd.testing.assert_frame_equal(api, api_orig, check_exact=True)

    # Moi ma thieu (ke ca CCC co 2 phien) chi xuat hien dung 1 dong voi 2 co dung
    assert list(unmatched.columns) == ["ticker", "thieu_mendeley", "thieu_api"]
    expected_flags = {
        "AAA": (True, False),
        "BBB": (False, True),
        "CCC": (True, True),
    }
    actual_flags = {
        row["ticker"]: (bool(row["thieu_mendeley"]), bool(row["thieu_api"]))
        for _, row in unmatched.iterrows()
    }
    assert actual_flags == expected_flags


def test_catalog_joiner_rejects_duplicate_key_and_missing_columns() -> None:
    """Kiem tra trung khoa danh muc hoac thieu cot bao ProjectError."""
    from src.bien_do_co_phieu.ghep_danh_muc import CatalogJoiner

    prices = pd.DataFrame(
        {
            "ticker": ["VCB"],
            "date": ["2022-01-04"],
            "open": [100],
            "high": [110],
            "low": [90],
            "close": [105],
            "volume": [1000],
        }
    )
    catalog = pd.DataFrame(
        {
            "ticker": ["VCB"],
            "company_history": ["Vietcombank"],
            "industry": ["Finance"],
            "market_history": ["HOSE"],
        }
    )
    api = pd.DataFrame(
        {
            "ticker": ["VCB"],
            "company_api": ["Vietcombank"],
            "sector": ["Finance"],
            "market_api": ["HOSE"],
        }
    )
    joiner = CatalogJoiner()

    # Trung khoa ticker o Mendeley hoac API phai chan bang ProjectError truoc khi nhan dong
    with pytest.raises(ProjectError, match="Mendeley"):
        joiner.join_and_audit(prices, pd.concat([catalog, catalog], ignore_index=True), api)
    with pytest.raises(ProjectError, match="API"):
        joiner.join_and_audit(prices, catalog, pd.concat([api, api], ignore_index=True))

    # Thieu cot bat buoc o bang nao cung phai bao ProjectError
    with pytest.raises(ProjectError, match="Bang gia"):
        joiner.join_and_audit(prices.drop(columns=["volume"]), catalog, api)
    with pytest.raises(ProjectError, match="Mendeley"):
        joiner.join_and_audit(prices, catalog.drop(columns=["industry"]), api)
    with pytest.raises(ProjectError, match="API"):
        joiner.join_and_audit(prices, catalog, api.drop(columns=["sector"]))


def test_lam_sach_du_lieu_uses_injected_catalog_joiner() -> None:
    """Kiem tra LamSachDuLieu thuc su goi CatalogJoiner duoc tiem qua __init__."""
    from src.bien_do_co_phieu.cau_hinh import load_config
    from src.bien_do_co_phieu.ghep_danh_muc import CatalogJoiner
    from src.bien_do_co_phieu.lam_sach import CatalogRules, LamSachDuLieu
    from src.bien_do_co_phieu.lop_co_so import CleaningLog

    # Tạo lớp con gián điệp (Spy) kế thừa CatalogJoiner để đếm số lần join_and_audit được gọi
    class SpyJoiner(CatalogJoiner):
        def __init__(self) -> None:
            self.call_count = 0

        def join_and_audit(
            self, prices: pd.DataFrame, catalog: pd.DataFrame, api: pd.DataFrame
        ) -> tuple[pd.DataFrame, pd.DataFrame]:
            self.call_count += 1
            # Gọi lại hàm join_and_audit thật của lớp cha CatalogJoiner
            return super().join_and_audit(prices, catalog, api)

    spy = SpyJoiner()
    cleaner = LamSachDuLieu(
        CleaningLog(), CatalogRules(load_config()["phan_tich"]), spy
    )
    result = cleaner.process(build_sample_data())

    # Xac nhan bo ghep duoc tiem qua composition da duoc goi dung 1 lan
    assert spy.call_count == 1
    assert len(result) == 1
    assert result.attrs["ma_khong_khop"] == []
