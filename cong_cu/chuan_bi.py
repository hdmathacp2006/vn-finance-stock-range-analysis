"""Prepare the frozen input directory once, outside the offline pipeline."""

import argparse
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from src.bien_do_co_phieu.dau_van_tay import file_hash

REVISION = "83c1feb17547c81414bbdb00c9fc749195d3c027"


def _prepare(price_zip: Path, root: Path) -> None:
    manifest = Path("tai_lieu/NGUON_VA_SHA256.md").read_text(encoding="utf8")
    rows = re.findall(r"`(data/[^`]+)` \| (\d+) \| `([0-9a-f]{64})`", manifest)
    if len(rows) != 17:
        raise ValueError("Thieu ma bam trong tai_lieu/NGUON_VA_SHA256.md")
    if root.exists():
        raise FileExistsError(f"Khong ghi de {root}")
    with TemporaryDirectory(dir=root.parent) as folder:
        stage = Path(folder)
        for name, size, digest in rows:
            relative = Path(name).relative_to("data")
            if ".." in relative.parts:
                raise ValueError(name)
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if name.endswith(".zip"):
                shutil.copyfile(price_zip, target)
            else:
                target.write_bytes(
                    subprocess.check_output(["git", "show", f"{REVISION}:{name}"])
                )
            if target.stat().st_size != int(size) or file_hash(target) != digest:
                raise ValueError(f"Sai kich thuoc hoac SHA-256: {name}")
        (stage / "raw/CACH_LAY_DU_LIEU.md").write_text(manifest, encoding="utf8")
        stage.rename(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("--dich", type=Path, default=Path("data"))
    args = parser.parse_args()
    try:
        _prepare(args.zip, args.dich)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
