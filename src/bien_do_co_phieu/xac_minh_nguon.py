"""Xac minh cac tep nguon cuc bo theo manifest trong YAML."""
from pathlib import Path

from .lop_co_so import ProjectError, file_hash

LFS_POINTER_HEADER = b"version https://git-lfs.github.com/spec/v1"


class SourceSnapshotVerifier:
    """Kiem tra tap tep, dung luong va SHA-256 cua ban du lieu nguon.

    Tham so:
        config: Cau hinh duong dan nguon va manifest da kiem tra.

    Tra ve:
        Doi tuong SourceSnapshotVerifier.

    Ngoai le:
        Khong co.
    """

    def __init__(self, config: dict) -> None:
        """Luu cau hinh de xac minh tep nguon khi pipeline bat dau nap.

        Tham so:
            config: Cau hinh duong dan nguon va manifest da kiem tra.

        Tra ve:
            None.

        Ngoai le:
            Khong co.
        """
        self.config = config

    def verify(self) -> dict[str, str]:
        """Doi chieu tap tep cua ba nguon va CSV tham chieu voi manifest.

        Tham so:
            Khong co.

        Tra ve:
            Dict anh xa duong dan sang SHA-256 da xac minh.

        Ngoai le:
            ProjectError: Thieu tep, sai tap tep, sai dung luong hoac sai hash.
        """
        manifest = self.config["tep_nguon"]
        expected = {Path(name) for name in manifest}
        missing = sorted(path.as_posix() for path in expected if not path.is_file())
        if missing:
            raise ProjectError(
                f"Missing input: {', '.join(missing)}. Run git lfs pull after clone."
            )

        api = self.config["api"]
        configured = {
            Path(self.config["gia"]["duong_dan"]),
            Path(self.config["mendeley"]["duong_dan"]),
            Path(api["doi_chieu"]),
            *Path(api["duong_dan"]).glob("page-*.json"),
        }
        if configured != expected:
            differences = sorted(path.as_posix() for path in configured ^ expected)
            raise ProjectError(
                "Input file list differs from tep_nguon in cau_hinh.yaml: "
                + ", ".join(differences)
            )

        return {
            name: self.verify_file(Path(name), entry["bytes"], entry["sha256"])
            for name, entry in manifest.items()
        }

    @staticmethod
    def verify_file(path: Path, expected_size: int, expected_hash: str) -> str:
        """Kiem tra mot tep that va tra SHA-256 cua no.

        Tham so:
            path: Duong dan tep cuc bo.
            expected_size: Dung luong mong doi theo byte.
            expected_hash: SHA-256 mong doi.

        Tra ve:
            SHA-256 cua tep da xac minh.

        Ngoai le:
            ProjectError: Tep khong doc duoc, la con tro Git LFS hoac khong khop.
        """
        try:
            with path.open("rb") as handle:
                if handle.read(len(LFS_POINTER_HEADER)) == LFS_POINTER_HEADER:
                    raise ProjectError(f"{path}: Git LFS pointer. Run git lfs pull.")
            size = path.stat().st_size
            if size != expected_size:
                raise ProjectError(f"{path}: invalid size ({size}, expected {expected_size})")
            digest = file_hash(path)
        except OSError as exc:
            raise ProjectError(f"{path}: cannot verify local input ({exc})") from exc
        if digest != expected_hash:
            raise ProjectError(f"{path}: SHA-256 mismatch")
        return digest
