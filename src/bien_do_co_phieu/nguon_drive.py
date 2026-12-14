"""Stage a pinned Google Drive snapshot without writing to raw or external."""

from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from urllib.request import urlopen
from http.client import HTTPException, HTTPResponse

import pandas as pd
from .nap import DataLoader
from .dau_van_tay import file_hash
from .lop_co_so import ProjectError

DOWNLOAD = "https://drive.usercontent.google.com/download"


class _DownloadForm(HTMLParser):
    """Read the large-file confirmation form for the specified public ZIP.

    Tham so:
        None.
    Tra ve:
        _DownloadForm instance.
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
        OSError: Cannot read manifest.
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
        manifest = Path(settings["manifest"]).read_text(encoding="utf8")
        rows = re.findall(r"`(data/[^`]+)` \| (\d+) \| `([0-9a-f]{64})`", manifest)
        self.files = {Path(name): (int(size), digest) for name, size, digest in rows}
        names = {p.name for p in self.files}
        if not names or names != set(self.ids) or len(names) != len(rows):
            raise ProjectError("Drive: manifest and file list differ")
        for path in self.files:
            if ".." in path.parts or path.parts[1] not in ("raw", "external"):
                raise ProjectError(f"Drive: invalid path {path}")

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
        form = _DownloadForm()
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
