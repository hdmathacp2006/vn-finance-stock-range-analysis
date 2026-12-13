"""Fingerprint the actual inputs and rules used by the cleaning pipeline."""

import hashlib
import json
from pathlib import Path


def file_hash(path: Path) -> str:
    """Return a SHA-256 digest without loading the price archive into memory.

    Tham so:
        path: Input file.
    Tra ve:
        Lowercase hexadecimal digest.
    Ngoai le:
        OSError: Cannot open input.
    """
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rules_hash(config: dict) -> str:
    """Identify only settings that affect the shared clean sample.

    Tham so:
        config: Validated pipeline settings.
    Tra ve:
        Stable SHA-256 digest.
    Ngoai le:
        KeyError: Missing configuration section.
    """
    rules = {key: config[key] for key in ("gia", "mendeley", "api")}
    rules["phan_tich"] = {
        key: value
        for key, value in config["phan_tich"].items()
        if key not in {"nguong_phien", "ridge_alpha", "nhan_thi_truong"}
    }
    return hashlib.sha256(json.dumps(rules, sort_keys=True).encode()).hexdigest()


def input_hashes(config: dict) -> dict[str, str]:
    """Record all sources read by DataLoader.

    Tham so:
        config: Validated pipeline settings.
    Tra ve:
        Relative file names and SHA-256 digests.
    Ngoai le:
        OSError: Cannot read an input.
    """
    files = [Path(config[key]["duong_dan"]) for key in ("gia", "mendeley")]
    files.append(Path(config["api"]["doi_chieu"]))
    files.extend(sorted(Path(config["api"]["duong_dan"]).glob("page-*.json")))
    return {path.as_posix(): file_hash(path) for path in files}
