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
        missing = set(required_columns).difference(table.columns)
        if missing:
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
        # Kiem tra truoc khi ghep de chan loi nhan doi so dong phien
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

        # Lay rieng mot cot duoi dang DataFrame, moi ma xuat hien 1 lan.
        # Khong can copy vi drop_duplicates tra ve mot DataFrame moi.
        table = prices[["ticker"]].drop_duplicates(keep="first")

        # isin: kiem tra ma khong co o nguon danh muc
        table["thieu_mendeley"] = ~table["ticker"].isin(catalog["ticker"])
        table["thieu_api"] = ~table["ticker"].isin(api["ticker"])

        condition = table["thieu_mendeley"] | table["thieu_api"]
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
        self.check_unique_key(catalog, "Mendeley")
        self.check_unique_key(api, "API")

        # Lay nhieu cot nen dung [[]]
        price_part = prices[PRICE_JOIN_COLUMNS]
        catalog_part = catalog[MENDELEY_JOIN_COLUMNS]
        api_part = api[API_JOIN_COLUMNS]

        try:
            # Ghep bang gia voi bang danh muc Mendeley
            table = price_part.merge(
                catalog_part,  # Bang can ghep vao
                on="ticker",  # Ghep dua tren ma co phieu
                how="left",  # Giu tat ca dong cua bang gia
                validate="many_to_one",  # Nhieu phien ung voi mot ma
            )
        except (KeyError, pd.errors.MergeError) as exc:
            raise ProjectError(
                f"Mendeley: loi ghep theo khoa ticker ({exc})"
            ) from exc

        # Kiem tra so dong sau khi ghep Mendeley co thay doi khong
        if len(table) != len(price_part):
            raise ProjectError("So dong thay doi sau khi ghep Mendeley.")

        try:
            # Ghep tiep voi danh muc API
            table = table.merge(
                api_part, on="ticker", how="left", validate="many_to_one"
            )
        except (KeyError, pd.errors.MergeError) as exc:
            raise ProjectError(
                f"API: loi ghep theo khoa ticker ({exc})"
            ) from exc

        # Kiem tra so dong sau khi ghep API co thay doi khong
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
        # Chay ghep va kiem khoa truoc, roi lap bang doi soat ma thieu (B5)
        merged = self.merge_sources(prices, catalog, api)
        unmatched = self.find_unmatched(prices, catalog, api)
        return merged, unmatched
