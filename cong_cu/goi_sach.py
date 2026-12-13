"""Exchange one verified snapshot via a local or synced Google Drive directory."""

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED

import pandas as pd

from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.dau_van_tay import file_hash, rules_hash
from src.bien_do_co_phieu.lop_co_so import ProjectError


class CleanPackage:
    """Validate fixed archive members before publishing or installing a sample.

    Tham so:
        config: Validated paths and cleaning rules.
    Tra ve:
        CleanPackage instance.
    Ngoai le:
        KeyError: Missing output setting.
    """

    def __init__(self, config: dict):
        self.rules = rules_hash(config)
        out = config["dau_ra"]
        self.paths = [
            Path(out[key]) for key in ("sach", "thong_tin_nap", "thong_tin_sach")
        ]
        self.paths.extend(
            Path(out["bang"]) / name
            for name in ("b5_khoa_khong_khop.csv", "b6_phien_bi_loai.csv")
        )

    def _inspect(self, root: Path) -> dict:
        clean, ingest_info, clean_info, unmatched, rejected = [
            root / p for p in self.paths
        ]
        ingest = json.loads(ingest_info.read_text(encoding="utf-8"))
        info = json.loads(clean_info.read_text(encoding="utf-8"))
        for key in ("sha256_quy_tac", "sha256_tiep_nhan", "so_dong_tho", "so_dong_nap"):
            if info[key] != ingest[key]:
                raise ValueError(f"Hai giai doan khac nhau: {key}")
        if info["sha256_quy_tac"] != self.rules or info["sha256_sach"] != file_hash(
            clean
        ):
            raise ValueError("Sai cau hinh hoac du lieu sach")
        if (
            file_hash(unmatched) != info["sha256_b5"]
            or file_hash(rejected) != info["sha256_b6"]
        ):
            raise ValueError("Sai ma bam bang doi chieu")
        table = pd.read_csv(clean)
        columns = (
            "ticker date open high low close volume market group subgroup range_pct"
        )
        if list(table) != columns.split() or table.empty or table.isna().any().any():
            raise ValueError("Sai luoc do hoac thieu du lieu")
        if (
            len(table) != info["so_dong_sach"]
            or table.duplicated(["ticker", "date"]).any()
        ):
            raise ValueError("Sai so dong hoac trung khoa")
        dates = pd.to_datetime(table["date"], format="%Y-%m-%d")
        if list(pd.read_csv(unmatched, nrows=0)) != [
            "ticker",
            "thieu_mendeley",
            "thieu_api",
        ]:
            raise ValueError("Sai bang B5")
        removed = pd.read_csv(rejected)
        if (
            list(removed) != ["ticker", "date", "ly_do"]
            or len(removed) + len(table) != info["cleaning_steps"]["sau_ghep"]
        ):
            raise ValueError("Sai bang B6")
        return {
            "schema": 1,
            "rules": self.rules,
            "inputs": ingest["sha256_nguon"],
            "rows": len(table),
            "columns": list(table),
            "types": table.dtypes.astype(str).to_dict(),
            "dates": [str(dates.min().date()), str(dates.max().date())],
            "files": {p.as_posix(): file_hash(root / p) for p in self.paths},
        }

    def publish(self, destination: Path, commit: str) -> str:
        """Create a new immutable archive and return its digest.

        Tham so:
            destination: New local ZIP or file in a synced directory.
            commit: Producer Git revision.
        Tra ve:
            SHA-256 to communicate independently.
        Ngoai le:
            ValueError, OSError: Invalid sample or unavailable output.
        """
        manifest = self._inspect(Path.cwd()) | {"commit": commit}
        destination.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(destination, "x", compression=ZIP_DEFLATED) as archive:
            for path in self.paths:
                archive.write(path, path.as_posix())
            archive.writestr("manifest.json", json.dumps(manifest, indent=2))
        return file_hash(destination)

    def receive(
        self, source: Path, digest: str, destination: Path, config: Path
    ) -> str:
        """Install verified files into a new analysis directory only.

        Tham so:
            source: Downloaded archive.
            digest: Expected SHA-256 supplied by the producer.
            destination: New working directory.
            config: Local configuration to copy for analysis.
        Tra ve:
            Producer commit.
        Ngoai le:
            ValueError, OSError, BadZipFile: Invalid or unavailable package.
        """
        if destination.exists():
            raise FileExistsError(destination)
        if file_hash(source) != digest.lower():
            raise ValueError("Sai SHA-256 cua goi")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=destination.parent) as tmp:
            root = Path(tmp) / "sample"
            with ZipFile(source) as archive:
                expected = [p.as_posix() for p in self.paths] + ["manifest.json"]
                if sorted(archive.namelist()) != sorted(expected):
                    raise ValueError("Sai danh sach tep")
                manifest = json.loads(archive.read("manifest.json"))
                for path in self.paths:
                    target = root / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with (
                        archive.open(path.as_posix()) as data,
                        target.open("xb") as out,
                    ):
                        shutil.copyfileobj(data, out)
            commit = manifest.pop("commit")
            if manifest != self._inspect(root):
                raise ValueError("Manifest khong khop du lieu")
            shutil.copyfile(config, root / "cau_hinh.yaml")
            root.rename(destination)
            return commit


def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cau-hinh", type=Path, default=Path("cau_hinh.yaml"))
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("xuat").add_argument("zip", type=Path)
    receive = actions.add_parser("nhan")
    receive.add_argument("zip", type=Path)
    receive.add_argument("sha256")
    receive.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        package = CleanPackage(load_config(args.cau_hinh))
        if args.action == "xuat":
            commit = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip()
            print(package.publish(args.zip, commit))
        else:
            print(package.receive(args.zip, args.sha256, args.output, args.cau_hinh))
    except (
        ValueError,
        OSError,
        BadZipFile,
        KeyError,
        TypeError,
        ProjectError,
        subprocess.CalledProcessError,
    ) as error:
        parser.error(str(error))


if __name__ == "__main__":
    _main()
