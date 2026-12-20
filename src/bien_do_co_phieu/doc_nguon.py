"""Doc gia tu ZIP, danh muc CSV va snapshot API phan trang."""

import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import pandas as pd

from .lop_co_so import DataSource, ProjectError, validate_columns

API_PAGE_PATTERN = "page-*.json"


class ZipPriceSource(DataSource):
    """Doc truc tiep cac tep CSV OHLCV trong ZIP, khong giai nen toan bo.

    Tham so:
        config: Anh xa cot gia va khoang ngay can doc.

    Tra ve:
        Doi tuong ZipPriceSource.

    Ngoai le:
        KeyError: Thieu muc gia hoac phan_tich.
    """

    def __init__(self, config: dict) -> None:
        """Luu cau hinh bo doc ZIP va khoang ngay.

        Tham so:
            config: Dict cau hinh.

        Tra ve:
            None.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        self.price_cfg = config["gia"]
        self.analysis_cfg = config["phan_tich"]

    @staticmethod
    def count_outside_defects(outside: pd.DataFrame) -> tuple[int, int]:
        """Dem o thieu va o OHLCV sai kieu o ngoai khoang ngay.

        Tham so:
            outside: Phien nam ngoai khoang ngay.

        Tra ve:
            Tuple hai so dem.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        missing_out = 0
        type_err_out = 0
        for col in ("open", "high", "low", "close", "volume"):
            blank = outside[col].str.strip().eq("")
            missing_out += int(blank.sum())
            bad = pd.to_numeric(outside[col], errors="coerce").isna()
            type_err_out += int((bad & ~blank).sum())
        return missing_out, type_err_out

    def filter_window(
        self, df: pd.DataFrame
    ) -> tuple[pd.DataFrame, dict[str, int]]:
        """Giu phien trong khoang ngay, giu ngay loi de kiem toan, ghi so dem goc.

        Tham so:
            df: DataFrame dau vao.

        Tra ve:
            tuple[pd.DataFrame, dict[str, int]].

        Ngoai le:
            Khong co ngoai le rieng.
        """
        dates = pd.to_datetime(
            df.date,
            format=self.analysis_cfg["dinh_dang_ngay"],
            errors="coerce",
        )
        keep = dates.isna() | dates.between(
            self.analysis_cfg["tu_ngay"],
            self.analysis_cfg["den_truoc"],
            inclusive="left",
        )
        missing_out, type_err_out = self.count_outside_defects(df.loc[~keep])
        counts = {
            "raw": len(df),
            "dup": int(df.duplicated().sum()),
            "missing": missing_out,
            "type_err": type_err_out,
        }
        return df.loc[keep].assign(nguon="gia"), counts

    def read_member(
        self, archive: ZipFile, member: str, file_path: Path
    ) -> tuple[pd.DataFrame, dict[str, int]]:
        """Doc mot CSV trong ZIP, kiem tra cot va ticker khop ten tep.

        Tham so:
            archive: ZipFile dang mo.
            member: Ten CSV trong ZIP.
            file_path: Duong dan tep dau vao.

        Tra ve:
            tuple[pd.DataFrame, dict[str, int]].

        Ngoai le:
            ProjectError: CSV thieu cot hoac ticker khac ten tep.
        """
        col_map = self.price_cfg["cot"]
        with archive.open(member) as handle:
            df = pd.read_csv(handle, dtype="string", keep_default_na=False)
        validate_columns(df, col_map, f"{file_path}:{member}")
        df = df[list(col_map)].rename(columns=col_map)
        stem = Path(member).stem.upper()
        if not df.ticker.str.strip().str.upper().eq(stem).all():
            raise ProjectError(
                f"{file_path}:{member}: ticker mismatches filename"
            )
        return self.filter_window(df)

    def read(self, file_path: Path) -> pd.DataFrame:
        """Doc tat ca CSV gia trong ZIP, ghi so dong va khuyet tat vao attrs.

        Tham so:
            file_path: Duong dan tep dau vao.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Tep khong doc duoc hoac khong dung luoc do nguon.
        """
        frames: list[pd.DataFrame] = []
        totals = {"raw": 0, "dup": 0, "missing": 0, "type_err": 0}
        prefix = self.price_cfg["tien_to"]
        try:
            with ZipFile(file_path) as archive:
                for member in sorted(archive.namelist()):
                    if member.startswith(prefix) and member.endswith(".csv"):
                        part, counts = self.read_member(
                            archive, member, file_path
                        )
                        frames.append(part)
                        for key in totals:
                            totals[key] += counts[key]
        except (
            OSError,
            BadZipFile,
            UnicodeDecodeError,
            pd.errors.ParserError,
            pd.errors.EmptyDataError,
        ) as exc:
            raise ProjectError(
                f"{file_path}: failed to read ZIP ({exc})"
            ) from exc
        if not frames:
            raise ProjectError(f"{file_path}: no daily price CSVs found")
        result = pd.concat(frames, ignore_index=True)
        result.attrs.update(
            so_dong_tho=totals["raw"], gia_tho_trung=totals["dup"],
            so_csv=len(frames), sai_kieu_ngoai_ky=totals["type_err"],
            thieu_ngoai_ky=totals["missing"],
        )
        return result


class CatalogCsvSource(DataSource):
    """Doc danh muc lich su CSV va anh xa ten cot.

    Tham so:
        col_map: Anh xa ten cot Mendeley sang luoc do chung.

    Tra ve:
        Doi tuong CatalogCsvSource.

    Ngoai le:
        Khong co khi khoi tao.
    """

    def __init__(self, col_map: dict) -> None:
        """Luu anh xa cot danh muc CSV.

        Tham so:
            col_map: Anh xa ten cot goc sang ten chuan.

        Tra ve:
            None.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        self.col_map = col_map

    def read(self, file_path: Path) -> pd.DataFrame:
        """Doc CSV danh muc va chuan hoa ten cot.

        Tham so:
            file_path: Duong dan tep dau vao.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Tep khong doc duoc hoac khong dung luoc do nguon.
        """
        try:
            df = pd.read_csv(file_path, dtype="string", keep_default_na=False)
        except (
            OSError, UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError
        ) as exc:
            raise ProjectError(
                f"{file_path}: failed to read CSV ({exc})"
            ) from exc
        validate_columns(df, self.col_map, str(file_path))
        mapped = df[list(self.col_map)].rename(columns=self.col_map)
        return mapped.assign(nguon="mendeley")


class PaginatedApiSource(DataSource):
    """Kiem tra trang REST JSON va dung lai dong theo chi so row_idx.

    Tham so:
        api_cfg: Anh xa cot, kich thuoc trang va vi tri snapshot.

    Tra ve:
        Doi tuong PaginatedApiSource.

    Ngoai le:
        KeyError: Thieu anh xa cot hoac kich thuoc trang.
    """

    def __init__(self, api_cfg: dict) -> None:
        """Luu cau hinh trang REST API va anh xa cot.

        Tham so:
            api_cfg: Muc cau hinh API.

        Tra ve:
            None.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        self.api_cfg = api_cfg

    def validate_page_payload(
        self, payload: object, offset: int, total_rows: int | None
    ) -> int:
        """Kiem tra metadata, offset, kich thuoc trang va danh sach dong API.

        Tham so:
            payload: Dict noi dung JSON.
            offset: Chi so dong bat dau cua trang API.
            total_rows: Tong so dong API khai bao.

        Tra ve:
            So nguyen.

        Ngoai le:
            ProjectError: Offset, metadata hoac danh sach dong sai.
        """
        if not isinstance(payload, dict):
            raise ProjectError("page payload must be a JSON object")
        n_total = payload["num_rows_total"]
        page_size = self.api_cfg["kich_thuoc_trang"]
        rows = payload.get("rows")
        bad_meta = (
            isinstance(n_total, bool)
            or not isinstance(n_total, int)
            or not isinstance(rows, list)
            or offset < 0
            or n_total <= offset
            or (total_rows is not None and total_rows != n_total)
            or payload.get("partial")
            or payload["num_rows_per_page"] != page_size
            or offset % page_size
            or len(rows) != min(page_size, n_total - offset)
        )
        if bad_meta:
            raise ProjectError("invalid page metadata or offset")
        return n_total

    def parse_page(
        self, page_path: Path, total_rows: int | None, records: dict
    ) -> int:
        """Kiem tra mot trang JSON va them dong vao records theo row_idx.

        Tham so:
            page_path: Duong dan trang JSON.
            total_rows: Tong so dong API khai bao.
            records: Dict ban ghi theo row_idx.

        Tra ve:
            So nguyen.

        Ngoai le:
            ProjectError: Trang JSON loi, thieu cot hoac trung row_idx.
        """
        try:
            payload = json.loads(page_path.read_text(encoding="utf-8"))
            offset = int(page_path.stem.removeprefix("page-"))
            n_total = self.validate_page_payload(payload, offset, total_rows)
            for idx, item in enumerate(payload["rows"], offset):
                if (
                    not isinstance(item, dict)
                    or item.get("row_idx") != idx
                    or idx in records
                    or item.get("truncated_cells")
                    or not isinstance(item.get("row"), dict)
                ):
                    raise ProjectError(f"row_idx {idx} invalid or duplicated")
                if not self.api_cfg["cot"].keys() <= item["row"].keys():
                    raise ProjectError(f"row_idx {idx} missing columns")
                records[idx] = item["row"]
            return n_total
        except (OSError, KeyError, TypeError, ValueError, ProjectError) as exc:
            raise ProjectError(
                f"{page_path}: invalid rows/row_idx ({exc})"
            ) from exc

    def read(self, file_path: Path) -> pd.DataFrame:
        """Doc mot trang hoac xac minh day du thu muc cac trang JSON.

        Tham so:
            file_path: Duong dan tep dau vao.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Tep khong doc duoc hoac khong dung luoc do nguon.
        """
        single = file_path.suffix.lower() == ".json" and not file_path.is_dir()
        pages = [file_path] if single else sorted(
            path for path in file_path.glob(API_PAGE_PATTERN) if path.is_file()
        )
        if not pages:
            raise ProjectError(f"{file_path}: no REST API pages found")
        total_rows = None
        records: dict[int, dict] = {}
        for page_path in pages:
            total_rows = self.parse_page(page_path, total_rows, records)
        if not single and sorted(records) != list(range(total_rows)):
            raise ProjectError(
                f"{file_path}: missing pages or missing row_idx entries"
            )
        col_map = self.api_cfg["cot"]
        df = pd.DataFrame(records.values(), dtype="string")[list(col_map)]
        df = df.fillna("").rename(columns=col_map).assign(nguon="api")
        df.attrs.update(
            api_trang=len(pages), api_so_dong=len(df), api_tong_cong=total_rows
        )
        return df
