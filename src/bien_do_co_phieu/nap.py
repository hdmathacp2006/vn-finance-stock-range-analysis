"""Ingest ZIP price archives, CSV catalogs, and REST API pages."""
import json
import re
import shutil
from html.parser import HTMLParser
from http.client import HTTPException, HTTPResponse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import DataSource, ProjectError, file_hash, validate_columns


class ZipPriceSource(DataSource):
    """Read daily OHLCV CSV members directly from a ZIP archive.

    Tham so:
        config: ZIP member, date and column settings.
    Tra ve:
        ZipPriceSource instance.
    Ngoai le:
        KeyError: Missing source setting.
    """

    def __init__(self, config: dict) -> None:
        self.price_cfg = config["gia"]
        self.analysis_cfg = config["phan_tich"]

    @staticmethod
    def count_outside_defects(outside: pd.DataFrame) -> tuple[int, int]:
        """Count missing and non-numeric OHLCV cells outside window.

        Tham so:
            outside: Subset of rows outside the analysis date range.
        Tra ve:
            Tuple of (missing_count, type_error_count).
        Ngoai le:
            None.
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
        """Filter rows inside date window and collect raw counts.

        Tham so:
            df: Standardized single-ticker price DataFrame.
        Tra ve:
            Tuple of filtered DataFrame and raw diagnostic counts.
        Ngoai le:
            None.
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
        """Read one CSV member from the ZIP and validate ticker name.

        Tham so:
            archive: Open ZipFile handle.
            member: Member path inside the ZIP archive.
            file_path: Archive path for error reporting.
        Tra ve:
            Tuple of filtered DataFrame and raw diagnostic counts.
        Ngoai le:
            ProjectError: If columns are missing or ticker mismatches.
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
        """Read all price CSVs in the ZIP and store raw audit counts.

        Tham so:
            file_path: Path to the OHLC ZIP archive.
        Tra ve:
            Combined price DataFrame with audit counts in `attrs`.
        Ngoai le:
            ProjectError: If ZIP is invalid or has no price CSVs.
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
            OSError, BadZipFile, pd.errors.ParserError, pd.errors.EmptyDataError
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
    """Read historical stock catalog CSV and map column names.

    Tham so:
        col_map: Mapping from source fields to canonical names.
    Tra ve:
        CatalogCsvSource instance.
    Ngoai le:
        None.
    """

    def __init__(self, col_map: dict) -> None:
        self.col_map = col_map

    def read(self, file_path: Path) -> pd.DataFrame:
        """Read the CSV catalog and standardize its columns.

        Tham so:
            file_path: Path to the catalog CSV file.
        Tra ve:
            Catalog DataFrame tagged with `nguon="mendeley"`.
        Ngoai le:
            ProjectError: If CSV is unreadable, empty, or missing cols.
        """
        try:
            df = pd.read_csv(file_path, dtype="string", keep_default_na=False)
        except (
            OSError, pd.errors.ParserError, pd.errors.EmptyDataError
        ) as exc:
            raise ProjectError(
                f"{file_path}: failed to read CSV ({exc})"
            ) from exc
        validate_columns(df, self.col_map, str(file_path))
        mapped = df[list(self.col_map)].rename(columns=self.col_map)
        return mapped.assign(nguon="mendeley")


class PaginatedApiSource(DataSource):
    """Validate paginated REST JSON files and rebuild rows by index.

    Tham so:
        api_cfg: Expected page size and field mapping.
    Tra ve:
        PaginatedApiSource instance.
    Ngoai le:
        KeyError: Missing API settings.
    """

    def __init__(self, api_cfg: dict) -> None:
        self.api_cfg = api_cfg

    def validate_page_payload(
        self, payload: object, offset: int, total_rows: int | None
    ) -> int:
        """Check page metadata, offset alignment, and row list type.

        Tham so:
            payload: Parsed JSON object from one API page.
            offset: Non-negative offset parsed from the page filename.
            total_rows: Expected total row count from prior pages.
        Tra ve:
            Verified `num_rows_total` integer.
        Ngoai le:
            ValueError: If metadata, offset, or rows list is invalid.
        """
        if not isinstance(payload, dict):
            raise ValueError("page payload must be a JSON object")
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
            raise ValueError("invalid page metadata or offset")
        return n_total

    def parse_page(
        self, page_path: Path, total_rows: int | None, records: dict
    ) -> int:
        """Validate one API page JSON and populate `records`.

        Tham so:
            page_path: Path to a `page-*.json` file.
            total_rows: Expected total row count from prior pages.
            records: Mapping from `row_idx` to row dictionary.
        Tra ve:
            Verified `num_rows_total` integer from this page.
        Ngoai le:
            ProjectError: If metadata, offset, or row_idx is invalid.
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
                    raise ValueError(f"row_idx {idx} invalid or duplicated")
                if not self.api_cfg["cot"].keys() <= item["row"].keys():
                    raise ValueError(f"row_idx {idx} missing columns")
                records[idx] = item["row"]
            return n_total
        except (OSError, KeyError, TypeError, ValueError) as exc:
            raise ProjectError(
                f"{page_path}: invalid rows/row_idx ({exc})"
            ) from exc

    def read(self, file_path: Path) -> pd.DataFrame:
        """Read one JSON page or verify a full directory of pages.

        Tham so:
            file_path: Path to a JSON page or directory of pages.
        Tra ve:
            API catalog DataFrame tagged with `nguon="api"`.
        Ngoai le:
            ProjectError: If pages are missing or row_idx is incomplete.
        """
        single = file_path.suffix.lower() == ".json"
        pages = [file_path] if single else sorted(file_path.glob("page-*.json"))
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


class DataLoader:
    """Dispatch source readers and cross-check API against pinned CSV.

    Tham so:
        config: Validated input settings.
        sources: Optional source readers.
    Tra ve:
        DataLoader instance.
    Ngoai le:
        KeyError: Missing source settings.
    """

    def __init__(
        self, config: dict, sources: dict[str, DataSource] | None = None
    ) -> None:
        self.config = config
        self.sources = sources if sources is not None else {
            "gia": ZipPriceSource(config),
            "mendeley": CatalogCsvSource(config["mendeley"]["cot"]),
            "api": PaginatedApiSource(config["api"]),
        }

    def read(self, input_path: str | Path) -> pd.DataFrame:
        """Read a single source or all three sources in a raw folder.

        Tham so:
            input_path: Path to source file, API dir, or raw dir.
        Tra ve:
            Parsed DataFrame ready for cleaning.
        Ngoai le:
            ProjectError: If source or schema is invalid.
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
        """Compare reconstructed API rows against the pinned CSV snapshot.

        Tham so:
            api_df: DataFrame reconstructed from API pages.
            raw_dir: Optional custom raw directory override.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: If reference CSV cannot be read or mismatches.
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

    def read_all(self, raw_dir: Path | None = None) -> pd.DataFrame:
        """Read all three sources and verify API against reference CSV.

        Tham so:
            raw_dir: Optional directory containing the raw sources.
        Tra ve:
            Combined ingestion DataFrame across all three sources.
        Ngoai le:
            ProjectError: If reading fails or API CSV check mismatches.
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
    """Ingest a single source or the full raw data directory.

    Tham so:
        duong_dan: Path to a raw source file or raw directory.
    Tra ve:
        Standardized ingestion DataFrame.
    Ngoai le:
        ProjectError: If config, schema, or source data is invalid.
    """
    return DataLoader(load_config()).read(duong_dan)

DOWNLOAD = "https://drive.usercontent.google.com/download"


class DownloadForm(HTMLParser):
    """Read the large-file confirmation form for the specified public ZIP.

    Tham so:
        None.
    Tra ve:
        DownloadForm instance.
    Ngoai le:
        None.
    """

    def __init__(self) -> None:
        super().__init__()
        self.fields = {}
        self.active = False

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        """Collect the fields of the Google download form.

        Tham so:
            tag: Opening element name supplied by HTMLParser.
            attrs: Attributes of this element.
        Tra ve:
            None.
        Ngoai le:
            None.
        """
        fields = dict(attrs)
        if tag == "form":
            self.active = (
                fields.get("id") == "download-form" and fields.get("action") == DOWNLOAD
            )
        if (
            self.active
            and tag == "input"
            and fields.get("name") in ("id", "confirm", "uuid")
        ):
            self.fields[fields["name"]] = fields.get("value")

    def handle_endtag(self, tag: str) -> None:
        """Stop collecting fields after the form closes.

        Tham so:
            tag: Closing element name supplied by HTMLParser.
        Tra ve:
            None.
        Ngoai le:
            None.
        """
        if tag == "form":
            self.active = False


class DriveSnapshot:
    """Resolve and validate the complete set before DataLoader sees any rows.

    Tham so:
        config: File manifest and source selection.
        folder: Optional synced folder.
    Tra ve:
        DriveSnapshot instance.
    Ngoai le:
        ProjectError: Invalid manifest in the configuration.
        ProjectError: Invalid file list or path.
    """

    def __init__(self, config: dict, folder: Path | None) -> None:
        self.config = config
        self.folder = folder
        self.mode = config.get("nguon_du_lieu", {}).get("che_do", "local")
        self.drive_count = 0
        settings = config["drive"]
        self.ids = settings["files"]
        self.timeout = settings["timeout"]
        manifest = settings["manifest"]
        self.files = {}
        for name, info in manifest.items():
            path = Path(name)
            size, digest = info["bytes"], info["sha256"]
            if path.parts[:2] not in (("data", "raw"), ("data", "external")) or ".." in path.parts:
                raise ProjectError(f"Drive: invalid path {path}")
            if not isinstance(size, int) or size < 0 or not re.fullmatch("[0-9a-f]{64}", digest):
                raise ProjectError(f"Drive: invalid metadata for {path}")
            self.files[path] = (size, digest)
        names = {path.name for path in self.files}
        if not names or names != set(self.ids) or len(names) != len(manifest):
            raise ProjectError("Drive: manifest and file list differ")

    def open_download(self, file_id: str) -> HTTPResponse:
        """Open a Drive file for streaming.

        Tham so:
            file_id: Google Drive file identifier.
        Tra ve:
            HTTP response to be closed by the caller.
        Ngoai le:
            ProjectError: Drive confirmation failed.
        """
        params = {"id": file_id, "export": "download"}
        response = urlopen(DOWNLOAD + "?" + urlencode(params), timeout=self.timeout)
        if response.headers.get_content_type() != "text/html":
            return response
        form = DownloadForm()
        with response:
            form.feed(response.read(131072).decode("utf8", errors="replace"))
        if form.fields.get("id") != file_id or not form.fields.get("confirm"):
            raise ProjectError(
                "Drive: file unavailable, check sharing or use a synced folder"
            )
        params.update(form.fields)
        return urlopen(DOWNLOAD + "?" + urlencode(params), timeout=self.timeout)

    def copy_input(self, path: Path, target: Path, size: int) -> None:
        """Copy a synced or remote input into temporary storage.

        Tham so:
            path: Input path in the manifest.
            target: Destination file.
            size: Maximum number of bytes.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: Download failed confirmation or exceeded the size limit.
        """
        target.parent.mkdir(parents=True, exist_ok=True)
        source = (
            (self.folder / path.relative_to("data")).open("rb")
            if self.folder
            else (self.open_download(self.ids[path.name]))
        )
        with source, target.open("xb") as output:
            remaining = size
            while block := source.read(min(1024 * 1024, remaining + 1)):
                remaining -= len(block)
                if remaining < 0:
                    raise ProjectError(f"Drive: oversized file {path}")
                output.write(block)

    @staticmethod
    def verify_file(path: Path, size: int, digest: str) -> None:
        """Check file size and SHA-256 against the manifest.

        Tham so:
            path: File to check.
            size: Expected byte count.
            digest: Expected SHA-256 hex digest.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: Size or digest mismatch.
        """
        if path.stat().st_size != size or file_hash(path) != digest:
            raise ProjectError(f"Size or SHA-256 mismatch: {path.name}")

    def required_downloads(self, pages: Path) -> set[Path]:
        """Identify inputs to fetch under the configured source mode.

        Tham so:
            pages: Directory of local API pages.
        Tra ve:
            Paths to retrieve from Drive.
        Ngoai le:
            ProjectError: Unexpected, invalid or required missing local input.
        """
        if self.mode == "drive":
            return set(self.files)
        extras = set(pages.glob("page-*.json")) - self.files.keys()
        if extras:
            raise ProjectError(f"Unexpected local page: {min(extras)}")
        missing = set()
        # Check every existing input before allowing any network request.
        for path, (size, digest) in self.files.items():
            if not path.exists():
                missing.add(path)
            else:
                self.verify_file(path, size, digest)
        if missing and self.mode == "local":
            raise ProjectError(f"Missing local input: {min(missing)}")
        return missing

    def stage_inputs(self, root: Path, missing: set[Path]) -> None:
        """Assemble and verify the temporary input snapshot.

        Tham so:
            root: Temporary snapshot directory.
            missing: Input paths to retrieve from Drive.
        Tra ve:
            None.
        Ngoai le:
            ProjectError: An input could not be copied or verified.
        """
        for path, (size, digest) in self.files.items():
            target = root / path.relative_to("data")
            try:
                if path in missing:
                    self.copy_input(path, target, size)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, target)
                self.verify_file(target, size, digest)
            except (OSError, HTTPException) as exc:
                raise ProjectError(f"Input {path} ({exc})") from exc

    def read(self, loader: DataLoader) -> tuple[pd.DataFrame, dict[str, str]]:
        """Use the same readers and API reconciliation as the offline flow.

        Tham so:
            loader: Configured DataLoader.
        Tra ve:
            Combined table and verified hashes.
        Ngoai le:
            ProjectError: Invalid source or input mapping.
        """
        for section, key in (
            ("gia", "duong_dan"),
            ("mendeley", "duong_dan"),
            ("api", "doi_chieu"),
        ):
            path = Path(self.config[section][key])
            if path not in self.files:
                raise ProjectError(f"Drive: unexpected source {path}")
        pages = Path(self.config["api"]["duong_dan"])
        if not any(p.parent == pages for p in self.files):
            raise ProjectError("Drive: unexpected API folder")
        missing = self.required_downloads(pages)
        self.drive_count = len(missing)
        hashes = {p.as_posix(): digest for p, (_, digest) in self.files.items()}
        if not missing:
            return loader.read_all(), hashes
        with TemporaryDirectory(prefix="finance-drive-") as folder:
            root = Path(folder)
            self.stage_inputs(root, missing)
            return loader.read_all(root / "raw"), hashes
