"""Ingest ZIP price archives, CSV catalogs, and REST API pages."""
import re
import shutil
from html.parser import HTMLParser
from http.client import HTTPException, HTTPResponse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from urllib.request import urlopen

import pandas as pd

from .cau_hinh import load_config
from .doc_nguon import CatalogCsvSource, PaginatedApiSource, ZipPriceSource
from .lop_co_so import DataSource, ProjectError, file_hash, validate_columns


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
