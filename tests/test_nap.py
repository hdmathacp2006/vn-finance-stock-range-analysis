"""Kiem thu cau hinh, lop co so va nap du lieu."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.lop_co_so import (
    CleaningLog,
    DataSource,
    ProjectError,
)
from src.bien_do_co_phieu.nap import DataLoader, nap_du_lieu


def test_nap_du_lieu_csv():
    df = nap_du_lieu(Path("tests/du_lieu_mau/lich_su.csv"))
    assert df.loc[0, "ticker"] == "TST"
    assert df.loc[0, "company_history"] == "Công ty TST"


def test_nap_du_lieu_empty_table(tmp_path):
    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("Code,Name,IndustryName,Exchange\n", encoding="utf-8")
    with pytest.raises(ProjectError, match="empty table"):
        nap_du_lieu(empty_csv)


def test_nap_du_lieu_missing_column(tmp_path):
    bad_csv = tmp_path / "missing.csv"
    bad_csv.write_text("Code,Name\nTST,TST\n", encoding="utf-8")
    with pytest.raises(ProjectError, match="IndustryName"):
        nap_du_lieu(bad_csv)


def test_nap_du_lieu_giu_cot_toan_thieu(tmp_path: Path) -> None:
    input_path = tmp_path / "missing_industry.csv"
    input_path.write_text("Code,Name,IndustryName,Exchange\nTST,TST,,HOSE\n", encoding="utf-8")
    df = nap_du_lieu(input_path)
    assert df["industry"].str.strip().eq("").all()


def test_nap_du_lieu_zip(tmp_path):
    zip_path = tmp_path / "prices.zip"
    with ZipFile(zip_path, "w") as archive:
        archive.writestr(
            "OHLC_data_all_time/TST.csv",
            "time,ticker,open,high,low,close,volume\n2022-01-03,TST,1,2,1,1,3\n",
        )
        archive.writestr("README.txt", "ignored")
    original_bytes = zip_path.read_bytes()
    df = nap_du_lieu(zip_path)
    assert len(df) == df.attrs["so_dong_tho"] == 1
    assert zip_path.read_bytes() == original_bytes
    assert list(tmp_path.iterdir()) == [zip_path]


@pytest.mark.parametrize("extension", [".csv", ".zip"])
def test_nap_du_lieu_reports_bad_encoding_with_path(tmp_path, extension):
    path = tmp_path / f"bad_encoding{extension}"
    if extension == ".csv":
        path.write_bytes(b"Code,Name,IndustryName,Exchange\nTST,\xff,Finance,HOSE\n")
    else:
        with ZipFile(path, "w") as archive:
            archive.writestr(
                "OHLC_data_all_time/TST.csv",
                b"time,ticker,open,high,low,close,volume\n2022-01-03,\xff,1,2,1,1,3\n",
            )
    with pytest.raises(ProjectError, match=r"bad_encoding"):
        nap_du_lieu(path)


def test_nap_du_lieu_pagination_and_missing_page(tmp_path, monkeypatch):
    config = load_config()
    config["api"]["kich_thuoc_trang"] = 2
    (tmp_path / "cau_hinh.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    api_dir = tmp_path / "danh_muc_mau.json"
    api_dir.mkdir()
    monkeypatch.chdir(tmp_path)
    for offset, row_ids in [(0, [0, 1]), (2, [2])]:
        page = {
            "num_rows_total": 3,
            "num_rows_per_page": 2,
            "rows": [
                {
                    "row_idx": i,
                    "row": {
                        "ticker": str(i),
                        "name": "Co",
                        "market": "HOSE",
                        "sector": None,
                    },
                }
                for i in row_ids
            ],
        }
        (api_dir / f"page-{offset:04}.json").write_text(
            json.dumps(page), encoding="utf-8"
        )
    before = {path.name: path.read_bytes() for path in api_dir.iterdir()}
    df = nap_du_lieu(api_dir)
    assert df.ticker.tolist() == ["0", "1", "2"]
    assert df.attrs["api_trang"] == 2
    last_page = api_dir / "page-0002.json"
    assert nap_du_lieu(last_page).ticker.tolist() == ["2"]
    assert {path.name: path.read_bytes() for path in api_dir.iterdir()} == before
    last_page.unlink()
    with pytest.raises(ProjectError, match="missing pages"):
        nap_du_lieu(api_dir)


def test_nap_du_lieu_invalid_row_idx(tmp_path):
    bad_page = tmp_path / "page-0000.json"
    bad_page.write_text(
        json.dumps(
            {
                "num_rows_total": 1,
                "num_rows_per_page": 100,
                "rows": [{"row_idx": 4}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ProjectError, match="row_idx"):
        nap_du_lieu(bad_page)


def test_nap_du_lieu_config_blocks_raw_overwrite(tmp_path):
    cfg = load_config()
    cfg["dau_ra"]["sach"] = "data/raw/Company_list.csv"
    cfg_path = tmp_path / "cau_hinh.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ProjectError, match="dau_ra.sach"):
        load_config(cfg_path)


def test_data_loader_reads_injected_sources_with_nested_paths(tmp_path):
    cfg = load_config()
    cfg["gia"]["duong_dan"] = "data/raw/prices/sample.zip"
    cfg["mendeley"]["duong_dan"] = "data/raw/catalogs/company.csv"
    cfg["api"]["duong_dan"] = "data/raw/catalogs/pages"
    cfg["api"]["doi_chieu"] = "data/external/catalogs/reference.csv"

    paths = []
    frames = {
        "gia": pd.DataFrame({"ticker": ["A"], "nguon": ["gia"]}),
        "mendeley": pd.DataFrame({"ticker": ["A"], "nguon": ["mendeley"]}),
        "api": pd.DataFrame(
            {"ticker": ["A"], "company_api": ["Co A"], "sector": ["Finance"],
             "market_api": ["HOSE"], "nguon": ["api"]},
            dtype="string",
        ),
    }
    frames["gia"].attrs["so_dong_tho"] = 2
    frames["api"].attrs["api_trang"] = 1

    class FixtureSource(DataSource):
        def __init__(self, frame):
            self.frame = frame

        def read(self, file_path):
            paths.append(file_path)
            return self.frame

    raw = tmp_path / "raw"
    (raw / "catalogs" / "pages").mkdir(parents=True)
    (raw / "page-9999.json").write_text("{}", encoding="utf-8")
    ref = tmp_path / "external" / "catalogs" / "reference.csv"
    ref.parent.mkdir(parents=True)
    ref.write_text("ticker,name,sector,market\nA,Co A,Finance,HOSE\n", encoding="utf-8")
    loader = DataLoader(cfg, {key: FixtureSource(frame) for key, frame in frames.items()})

    received = loader.read(raw)
    assert paths == [
        raw / "prices/sample.zip", raw / "catalogs/company.csv", raw / "catalogs/pages"
    ]
    assert received["nguon"].tolist() == ["gia", "mendeley", "api"]
    assert received.attrs == {"so_dong_tho": 4, "api_trang": 1}
    ref.write_text("ticker,name,sector,market\nA,Co A,Finance,HNX\n", encoding="utf-8")
    with pytest.raises(ProjectError, match="reference.csv: API reference CSV mismatch"):
        loader.read_all(raw)


def test_load_config_rejects_non_hex_manifest_digest(tmp_path):
    cfg = load_config()
    name, record = next(iter(cfg["tep_nguon"].items()))
    record["sha256"] = "z" * 64
    cfg_path = tmp_path / "cau_hinh.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")

    with pytest.raises(ProjectError, match=f"Invalid size or SHA-256 for {name}"):
        load_config(cfg_path)


@pytest.mark.parametrize("count", [-1, 0.5, "2", float("inf")])
def test_cleaning_log_rejects_invalid_counts(count):
    with pytest.raises(ProjectError):
        CleaningLog.parse_non_negative(count, "test")


def test_cleaning_log_defensive_copies_and_errors():
    log = CleaningLog()
    log.record_step("raw", 10)
    log.record_defect("kieu_sai", 2)
    steps_copy = log.steps
    steps_copy["raw"] = 999
    assert log.steps == {"raw": 10}
    assert len(log) == 1
    with pytest.raises(ProjectError, match="boolean"):
        log.record_defect("kieu_sai", True)
    with pytest.raises(ProjectError, match="unknown"):
        log.record_defect("unknown_key", 1)
