"""Stage a pinned Google Drive snapshot without writing to raw or external."""

from html.parser import HTMLParser
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from urllib.request import urlopen
from http.client import HTTPException

import pandas as pd
from .nap import DataLoader
from .dau_van_tay import file_hash
from .lop_co_so import ProjectError

DOWNLOAD = "https://drive.usercontent.google.com/download"


class _DownloadForm(HTMLParser):
    """Read the large-file confirmation form for the specified public ZIP."""

    def __init__(self):
        super().__init__()
        self.fields = {}
        self.active = False

    def handle_starttag(self, tag, attrs):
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

    def handle_endtag(self, tag):
        if tag == "form":
            self.active = False


class DriveSnapshot:
    """Resolve and validate the complete set before DataLoader sees any rows."""

    def __init__(self, config: dict, folder: Path | None) -> None:
        self.config = config
        self.folder = folder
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

    def _download(self, file_id: str):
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

    def _copy(self, path: Path, target: Path, size: int) -> None:
        source = (
            (self.folder / path.relative_to("data")).open("rb")
            if self.folder
            else (self._download(self.ids[path.name]))
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        with source, target.open("xb") as output:
            remaining = size
            while block := source.read(min(1024 * 1024, remaining + 1)):
                remaining -= len(block)
                if remaining < 0:
                    raise ProjectError(f"Drive: oversized file {path}")
                output.write(block)

    def stage(self, root: Path) -> dict[str, str]:
        """Copy and verify all files in an isolated staging directory.

        Tham so:
            root: Temporary directory outside the original data.
        Tra ve:
            Logical input paths and verified hashes.
        Ngoai le:
            ProjectError: Missing, modified or unavailable file.
        """
        for path, (size, digest) in sorted(
            self.files.items(), key=lambda item: -item[1][0]
        ):
            target = root / path.relative_to("data")
            try:
                self._copy(path, target, size)
                if target.stat().st_size != size or file_hash(target) != digest:
                    raise ProjectError(f"Drive: size or SHA-256 mismatch for {path}")
            except (OSError, HTTPException) as exc:
                raise ProjectError(f"Drive: {path} ({exc})") from exc
        return {p.as_posix(): digest for p, (_, digest) in self.files.items()}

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
        with TemporaryDirectory(prefix="finance-drive-") as folder:
            root = Path(folder)
            hashes = self.stage(root)
            return loader.read_all(root / "raw"), hashes
