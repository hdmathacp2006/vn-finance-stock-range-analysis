"""Ghep bang gia voi hai danh muc theo ticker va doi soat ma khong khop."""

import pandas as pd

from .lop_co_so import ProjectError

PRICE_JOIN_COLUMNS = [
    "ticker",
    "date",
    "open",
    "high",
    "low",
    "close",
    "volume",
]
MENDELEY_JOIN_COLUMNS = [
    "ticker",
    "company_history",
    "industry",
    "market_history",
]
API_JOIN_COLUMNS = ["ticker", "company_api", "sector", "market_api"]


class CatalogJoiner:
    """Ghep bang gia voi hai danh muc va lap bang ma khong khop.

    Tham so:
        Khong co.

    Tra ve:
        Doi tuong CatalogJoiner.

    Ngoai le:
        ProjectError: Khi thieu cot bat buoc, trung khoa danh muc
            hoac so dong thay doi sau khi ghep.
    """

    @staticmethod
    def validate_required_columns(
        table: pd.DataFrame, required_columns: list[str], source_name: str
    ) -> None:
        """Kiem tra bang co du cac cot bat buoc truoc khi ghep.

        Tham so:
            table: Bang du lieu can kiem tra.
            required_columns: Danh sach ten cot bat buoc.
            source_name: Ten nguon dung de ghi trong thong bao loi.

        Tra ve:
            None.

        Ngoai le:
            ProjectError: Khi bang thieu it nhat mot cot bat buoc.
        """
        # Lấy các cột nằm trong required_columns nhưng không có trong table.columns
        missing = set(required_columns).difference(table.columns)
        if missing:
            # Sắp xếp tên cột theo bảng chữ cái rồi nối bằng dấu phẩy để dễ đọc lỗi
            cols = ", ".join(sorted(missing))
            raise ProjectError(f"{source_name}: thieu cot {cols}")

    @staticmethod
    def check_unique_key(table: pd.DataFrame, source_name: str) -> None:
        """Dam bao khoa ticker la duy nhat trong bang danh muc.

        Tham so:
            table: Bang danh muc Mendeley hoac API.
            source_name: Ten nguon dung de ghi trong thong bao loi.

        Tra ve:
            None.

        Ngoai le:
            ProjectError: Khi danh muc co ma ticker bi trung lap.
        """
        # keep=False đánh dấu tất cả các dòng trùng; .any() trả True nếu có ít nhất 1 mã lặp
        if table["ticker"].duplicated(keep=False).any():
            raise ProjectError(
                f"{source_name}: khoa ticker bi trung lap truoc khi ghep."
            )

    def find_unmatched(
        self, prices: pd.DataFrame, catalog: pd.DataFrame, api: pd.DataFrame
    ) -> pd.DataFrame:
        """Tim cac ma o bang gia thieu o it nhat mot danh muc.

        Tham so:
            prices: DataFrame gia.
            catalog: DataFrame danh muc Mendeley.
            api: DataFrame danh muc API.

        Tra ve:
            DataFrame gom ba cot ticker, thieu_mendeley, thieu_api.

        Ngoai le:
            ProjectError: Khi thieu cot ticker o mot trong ba bang.
        """
        self.validate_required_columns(prices, ["ticker"], "Bang gia")
        self.validate_required_columns(catalog, ["ticker"], "Mendeley")
        self.validate_required_columns(api, ["ticker"], "API")

        # Dùng ngoặc vuông 2 lớp [["ticker"]] để giữ dạng DataFrame
        # Không cần .copy() vì drop_duplicates đã tự tạo ra một DataFrame mới.
        table = prices[["ticker"]].drop_duplicates(keep="first")

        # .isin() kiểm tra mã có nằm trong danh mục không; dấu ~ đảo ngược True/False
        table["thieu_mendeley"] = ~table["ticker"].isin(catalog["ticker"])
        table["thieu_api"] = ~table["ticker"].isin(api["ticker"])

        condition = table["thieu_mendeley"] | table["thieu_api"]
        # reset_index(drop=True) đánh lại chỉ số dòng liên tục 0, 1, 2... và bỏ chỉ số cũ
        return table[condition].reset_index(drop=True)

    def merge_sources(
        self, prices: pd.DataFrame, catalog: pd.DataFrame, api: pd.DataFrame
    ) -> pd.DataFrame:
        """Ghep trai bang gia voi hai danh muc theo ticker (many_to_one).

        Tham so:
            prices: DataFrame gia.
            catalog: DataFrame danh muc Mendeley.
            api: DataFrame danh muc API.

        Tra ve:
            DataFrame sau hai phep ghep trai, giu nguyen so phien gia.

        Ngoai le:
            ProjectError: Khi thieu cot, khoa danh muc trung hoac
                so dong thay doi sau khi ghep.
        """
        self.validate_required_columns(prices, PRICE_JOIN_COLUMNS, "Bang gia")
        self.validate_required_columns(
            catalog, MENDELEY_JOIN_COLUMNS, "Mendeley"
        )
        self.validate_required_columns(api, API_JOIN_COLUMNS, "API")
        # Chặn trùng khóa ở hai danh mục trước khi ghép để tránh nhân đôi dòng giá
        self.check_unique_key(catalog, "Mendeley")
        self.check_unique_key(api, "API")

        # Chỉ chọn đúng nhóm cột cần ghép từ mỗi bảng
        price_part = prices[PRICE_JOIN_COLUMNS]
        catalog_part = catalog[MENDELEY_JOIN_COLUMNS]
        api_part = api[API_JOIN_COLUMNS]

        try:
            # Ghép trái bảng giá với danh mục Mendeley theo mã cổ phiếu
            table = price_part.merge(
                catalog_part,  # Bảng danh mục cần ghép thêm vào bên phải
                on="ticker",  # Khóa ghép chung giữa hai bảng
                how="left",  # Giữ toàn bộ các dòng phiên của bảng giá
                validate="many_to_one",  # Nhiều phiên giá ứng với tối đa một dòng danh mục
            )
        except (KeyError, pd.errors.MergeError) as exc:
            # Gói lỗi gốc vào ProjectError nhưng dùng `from exc` để giữ dấu vết nguyên nhân
            raise ProjectError(
                f"Mendeley: loi ghep theo khoa ticker ({exc})"
            ) from exc

        # ghép trái many_to_one không được làm thay đổi số dòng giá
        if len(table) != len(price_part):
            raise ProjectError("So dong thay doi sau khi ghep Mendeley.")

        try:
            # Ghép tiếp kết quả ở trên với danh mục Hugging Face API
            table = table.merge(
                api_part, on="ticker", how="left", validate="many_to_one"
            )
        except (KeyError, pd.errors.MergeError) as exc:
            raise ProjectError(
                f"API: loi ghep theo khoa ticker ({exc})"
            ) from exc

        # số dòng sau lần ghép thứ hai vẫn phải bằng bảng giá ban đầu
        if len(table) != len(price_part):
            raise ProjectError("So dong thay doi sau khi ghep API.")
        return table

    def join_and_audit(
        self, prices: pd.DataFrame, catalog: pd.DataFrame, api: pd.DataFrame
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Ghep bang gia voi hai danh muc va tra kem bang ma khong khop.

        Tham so:
            prices: DataFrame gia sau khi chuan hoa va khu trung.
            catalog: DataFrame danh muc Mendeley co khoa ticker duy nhat.
            api: DataFrame danh muc API co khoa ticker duy nhat.

        Tra ve:
            Tuple gom (bang_da_ghep, bang_ma_khong_khop).

        Ngoai le:
            ProjectError: Khi thieu cot, trung khoa danh muc hoac
                so phien thay doi sau khi ghep.
        """
        # Chạy ghép và kiểm khóa trước, sau đó mới lập bảng đối soát mã thiếu (B5)
        merged = self.merge_sources(prices, catalog, api)
        unmatched = self.find_unmatched(prices, catalog, api)
        return merged, unmatched
