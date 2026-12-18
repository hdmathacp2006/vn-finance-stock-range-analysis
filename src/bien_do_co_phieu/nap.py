"""Nap gia ZIP, danh muc CSV va cac trang REST API."""
from pathlib import Path
import pandas as pd

from .cau_hinh import load_config
from .doc_nguon import CatalogCsvSource, PaginatedApiSource, ZipPriceSource
from .lop_co_so import DataSource, ProjectError, file_hash, validate_columns


class DataLoader:
    """Dieu phoi bo doc nguon va doi chieu API voi CSV co dinh.

    Tham so:
        config: Cau hinh duong dan va anh xa cot.
        sources: Dict cac bo doc thay the, neu can.

    Tra ve:
        Doi tuong DataLoader.

    Ngoai le:
        ProjectError: Tep dau vao thieu hoac khong khop snapshot.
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
        """Dieu phoi doc mot tep hoac ca ba nguon trong thu muc raw.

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
        if source_key:
            return self.sources[source_key].read(path)
        if path.name == Path(self.config["api"]["duong_dan"]).name:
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
            ref_path = raw_dir.parent / ref_path.parent.name / ref_path.name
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

    def verify_snapshot(self) -> dict[str, str]:
        """Kiem tra dung luong va SHA-256 tung tep nguon trong manifest.

        Tham so:
            Khong co.

        Tra ve:
            dict[str, str].

        Ngoai le:
            ProjectError: Tep thieu, sai kich thuoc hoac sai SHA-256.
        """
        manifest = self.config["tep_nguon"]
        pages = Path(self.config["api"]["duong_dan"])
        files = {Path(self.config[key]["duong_dan"]) for key in ("gia", "mendeley")}
        files.add(Path(self.config["api"]["doi_chieu"]))
        files.update(pages.glob("page-*.json"))
        expected = {Path(name) for name in manifest}
        missing = sorted(path.as_posix() for path in expected if not path.is_file())
        if missing:
            raise ProjectError(
                f"Missing input: {', '.join(missing)}. Run git lfs pull after clone."
            )
        if files != expected:
            raise ProjectError("Input file list differs from tep_nguon in cau_hinh.yaml")
        hashes = {}
        for name, entry in manifest.items():
            path = Path(name)
            try:
                if path.stat().st_size != entry["bytes"]:
                    raise ProjectError(
                        f"{name}: invalid size. Run git lfs pull if still a pointer."
                    )
                digest = file_hash(path)
            except OSError as exc:
                raise ProjectError(f"{name}: cannot verify local input ({exc})") from exc
            if digest != entry["sha256"]:
                raise ProjectError(f"{name}: SHA-256 mismatch")
            hashes[name] = digest
        return hashes

    def read_all(self, raw_dir: Path | None = None) -> pd.DataFrame:
        """Doc ca ba nguon va doi chieu API voi CSV.

        Tham so:
            raw_dir: Thu muc du lieu tho.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Khong doc du ba nguon hoac API khac CSV.
        """
        tables = []
        for key in ("gia", "mendeley", "api"):
            cfg_path = Path(self.config[key]["duong_dan"])
            target = cfg_path if raw_dir is None else raw_dir / cfg_path.name
            tables.append(self.sources[key].read(target))
        price_df, catalog_df, api_df = tables
        self.verify_api_reference(api_df, raw_dir)
        combined = pd.concat(tables, ignore_index=True)
        combined.attrs.update(price_df.attrs | api_df.attrs)
        combined.attrs["so_dong_tho"] += len(catalog_df) + len(api_df)
        return combined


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
