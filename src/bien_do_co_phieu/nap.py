"""Nap gia ZIP, danh muc CSV va cac trang REST API."""
from pathlib import Path

import pandas as pd

from .cau_hinh import load_config
from .doc_nguon import API_PAGE_PATTERN, CatalogCsvSource, PaginatedApiSource, ZipPriceSource
from .lop_co_so import DataSource, ProjectError, validate_columns


class DataLoader:
    """Dieu phoi bo doc nguon va doi chieu API voi CSV co dinh.

    Tham so:
        config: Cau hinh duong dan va anh xa cot.
        sources: Dict cac bo doc thay the, neu can.

    Tra ve:
        Doi tuong DataLoader.

    Ngoai le:
        ProjectError: Nguon khong doc duoc hoac API khac CSV doi chieu.
    """

    def __init__(
        self, config: dict, sources: dict[str, DataSource] | None = None
    ) -> None:
        """Khoi tao cau hinh va cac bo doc nguon co the thay the.

        Tham so:
            config: Dict cau hinh.
            sources: Cac bo doc nguon tuy chon.

        Tra ve:
            None.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        self.config = config
        self.sources = sources if sources is not None else {
            "gia": ZipPriceSource(config),
            "mendeley": CatalogCsvSource(config["mendeley"]["cot"]),
            "api": PaginatedApiSource(config["api"]),
        }

    def read(self, input_path: str | Path) -> pd.DataFrame:
        """Doc mot tep, thu muc trang API hoac thu muc du ba nguon.

        Tham so:
            input_path: Duong dan nguon dau vao.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Tep khong doc duoc hoac khong dung luoc do nguon.
        """
        path = Path(input_path)
        ext_map = {".zip": "gia", ".csv": "mendeley", ".json": "api"}
        source_key = ext_map.get(path.suffix.lower())
        if source_key and not path.is_dir():
            return self.sources[source_key].read(path)

        api_path = Path(self.config["api"]["duong_dan"])
        nested_api = path / api_path.relative_to("data/raw")
        if path.name == api_path.name or (
            not nested_api.is_dir()
            and any(page.is_file() for page in path.glob(API_PAGE_PATTERN))
        ):
            return self.sources["api"].read(path)
        return self.read_all(path)

    def verify_api_reference(
        self, api_df: pd.DataFrame, raw_dir: Path | None
    ) -> None:
        """Doi chieu noi dung API da dung lai voi snapshot CSV.

        Tham so:
            api_df: DataFrame danh muc API.
            raw_dir: Thu muc du lieu tho.

        Tra ve:
            None.

        Ngoai le:
            ProjectError: Snapshot API khac CSV doi chieu.
        """
        ref_path = Path(self.config["api"]["doi_chieu"])
        if raw_dir is not None:
            ref_path = raw_dir.parent / ref_path.relative_to("data")
        try:
            col_map = self.config["api"]["cot"]
            ref_df = pd.read_csv(ref_path, dtype="string", keep_default_na=False)
            validate_columns(ref_df, col_map, str(ref_path))
            pd.testing.assert_frame_equal(
                api_df[list(col_map.values())],
                ref_df[list(col_map)].rename(columns=col_map),
            )
        except (OSError, ValueError, AssertionError) as exc:
            raise ProjectError(
                f"{ref_path}: API reference CSV mismatch ({exc})"
            ) from exc

    def read_all(self, raw_dir: Path | None = None) -> pd.DataFrame:
        """Doc ca ba nguon va doi chieu API voi CSV.

        Tham so:
            raw_dir: Thu muc du lieu tho.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Khong doc du ba nguon hoac API khac CSV.
        """
        price_df = self.read_source("gia", raw_dir)
        catalog_df = self.read_source("mendeley", raw_dir)
        api_df = self.read_source("api", raw_dir)
        self.verify_api_reference(api_df, raw_dir)
        combined = pd.concat([price_df, catalog_df, api_df], ignore_index=True)
        combined.attrs.update(price_df.attrs | api_df.attrs)
        price_count = price_df.attrs.get("so_dong_tho", len(price_df))
        combined.attrs["so_dong_tho"] = price_count + len(catalog_df) + len(api_df)
        return combined

    def read_source(self, source_key: str, raw_dir: Path | None) -> pd.DataFrame:
        """Doc mot nguon da cau hinh qua DataSource tuong ung.

        Tham so:
            source_key: Khoa gia, mendeley hoac api.
            raw_dir: Thu muc thay cho data/raw, neu co.

        Tra ve:
            DataFrame do bo doc nguon tra ve.

        Ngoai le:
            ProjectError: Tep nguon thieu hoac du lieu sai luoc do.
        """
        path = Path(self.config[source_key]["duong_dan"])
        if raw_dir is not None:
            path = raw_dir / path.relative_to("data/raw")
        return self.sources[source_key].read(path)


def nap_du_lieu(duong_dan: str | Path) -> pd.DataFrame:
    """Nap mot nguon hoac ca thu muc ba nguon tho.

    Tham so:
        duong_dan: Duong dan tep hoac thu muc nguon.

    Tra ve:
        DataFrame ket qua.

    Ngoai le:
        ProjectError: Tep thieu, sai luoc do hoac trang API khong day du.
    """
    return DataLoader(load_config()).read(duong_dan)
