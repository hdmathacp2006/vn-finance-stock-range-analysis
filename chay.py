"""Diem vao CLI va bo dieu phoi pipeline phan tich bien do gia co phieu."""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

from src.bien_do_co_phieu.bieu_do import ChartRenderer
from src.bien_do_co_phieu.cau_hinh import load_config
from src.bien_do_co_phieu.lam_sach import CatalogJoiner, CatalogRules, LamSachDuLieu
from src.bien_do_co_phieu.lop_co_so import (
    CleaningLog,
    ProjectError,
    file_hash,
    read_json_mapping,
    rules_hash,
    write_json_mapping,
)
from src.bien_do_co_phieu.nap import DataLoader
from src.bien_do_co_phieu.phan_tich import (
    HfSubgroupAnalyzer,
    RangeAnalyzer,
    ReportChecks,
)
from src.bien_do_co_phieu.xac_minh_nguon import SourceSnapshotVerifier
from src.bien_do_co_phieu.xuat_ket_qua import (
    build_stage_logger,
    build_summary_payload,
    export_analysis_tables,
    invalidate_outputs,
    read_interim_table,
    valid_stage_receipt,
    write_clean_outputs,
    write_stage_receipt,
)

STAGES = ("nap", "lam-sach", "phan-tich", "bieu-do", "tat-ca")


class PipelineRunner:
    """Dieu phoi cac giai doan nap, lam sach, phan tich, ve bieu do va ghi log.

    Tham so:
        config_path: Duong dan tuong doi den tep cau hinh YAML.

    Tra ve:
        Thuc the PipelineRunner da khoi tao.

    Ngoai le:
        ProjectError: Khi cau hinh khong hop le.
        OSError: Khi khong the mo tep log.
    """

    def __init__(self, config_path: str | Path = "cau_hinh.yaml") -> None:
        """Khoi tao cac thanh phan cua pipeline tu tep cau hinh YAML.

        Tham so:
            config_path: Duong dan tuong doi den tep cau hinh YAML.

        Tra ve:
            Khong co (None).

        Ngoai le:
            ProjectError: Khi tep cau hinh khong hop le.
        """
        self.config_path = Path(config_path)
        self.config = load_config(self.config_path)
        self.loader = DataLoader(self.config)
        self.snapshot_verifier = SourceSnapshotVerifier(self.config)
        self.analyzer = RangeAnalyzer(self.config)
        self.subgroup_analyzer = HfSubgroupAnalyzer(self.analyzer)
        self.renderer = ChartRenderer(self.analyzer)
        log_path = Path(self.config["dau_ra"]["log"])
        self.logger, self._handler = build_stage_logger(log_path, f"bien_do.{id(self)}")

    def close(self) -> None:
        """Dong va go bo FileHandler khoi logger mot cach an toan.

        Tham so:
            Khong co (None).

        Tra ve:
            Khong co (None).

        Ngoai le:
            Khong co (None).
        """
        self.logger.removeHandler(self._handler)
        self._handler.close()

    def log_stage(
        self,
        stage: str,
        start_ts: str,
        rows_in: int,
        rows_out: int,
        reason: str,
        output_unit: str | None = None,
    ) -> None:
        """Ghi cac chi so kiem toan chuan cua giai doan vao tep nhat ky.

        Tham so:
            stage: Chuoi dinh danh ten giai doan.
            start_ts: Moc thoi gian khi bat dau giai doan.
            rows_in: So dong dau vao cua giai doan.
            rows_out: So dong hoac so tep dau ra duoc tao.
            reason: Mo ta ngan ngon tac vu hoac ly do loc du lieu.
            output_unit: Don vi dau ra (`bang` hoac `hinh`) neu khong dem dong bi loai.

        Tra ve:
            Khong co (None).

        Ngoai le:
            Khong co (None).
        """
        if output_unit is not None:
            self.logger.info(
                "giai_doan=%s | bat_dau=%s | vao_dong=%d | ra_%s=%d | ly_do=%s",
                stage,
                start_ts,
                rows_in,
                output_unit,
                rows_out,
                reason,
            )
            return
        dropped = max(0, rows_in - rows_out)
        self.logger.info(
            "giai_doan=%s | bat_dau=%s | vao=%d | ra=%d | loai=%d | ly_do=%s",
            stage,
            start_ts,
            rows_in,
            rows_out,
            dropped,
            reason,
        )

    def write_interim(self, raw_df: pd.DataFrame) -> None:
        """Ghi bang du lieu tho da ghep ra tep CSV nen gzip.

        Tham so:
            raw_df: DataFrame du lieu tho ghep tu ca ba nguon.

        Tra ve:
            Khong co (None).

        Ngoai le:
            ProjectError: Khi khong the ghi tep CSV tam thoi.
        """
        out_csv = Path(self.config["dau_ra"]["tiep_nhan"])
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        try:
            raw_df.to_csv(out_csv, index=False, compression="gzip")
        except OSError as exc:
            raise ProjectError(
                f"{out_csv}: failed to write interim CSV ({exc})"
            ) from exc

    def run_ingest(self) -> pd.DataFrame:
        """Thuc thi buoc nap du lieu tho va ghi cac tep trung gian.

        Tham so:
            Khong co (None).

        Tra ve:
            DataFrame du lieu tho da ghep tu ca ba nguon.

        Ngoai le:
            ProjectError: Khi du lieu tho hoac viec ghi tep bi loi.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        hashes = self.snapshot_verifier.verify()
        raw_df = self.loader.read_all()
        self.logger.info("local=%d | SHA-256 OK", len(hashes))
        invalidate_outputs(self.config, "nap")
        self.write_interim(raw_df)
        raw_rows = int(raw_df.attrs.get("so_dong_tho", len(raw_df)))
        meta = {
            "sha256_nguon": hashes,
            "sha256_quy_tac": rules_hash(self.config),
            "sha256_tiep_nhan": file_hash(Path(self.config["dau_ra"]["tiep_nhan"])),
            "so_dong_tho": raw_rows,
            "so_dong_nap": int(len(raw_df)),
            "attrs": {k: int(v) if isinstance(v, int) else v for k, v in raw_df.attrs.items()},
        }
        write_json_mapping(Path(self.config["dau_ra"]["thong_tin_nap"]), meta)
        note = "Loc khung ngay cau hinh va ghep 3 nguon doc lap"
        self.log_stage("nap", start_ts, raw_rows, len(raw_df), note)
        return raw_df

    def clean_table(self, raw_df: pd.DataFrame) -> pd.DataFrame:
        """Chay `LamSachDuLieu` va boc cac loi phat sinh trong `ProjectError`.

        Tham so:
            raw_df: DataFrame du lieu tho doc tu tep trung gian.

        Tra ve:
            DataFrame da duoc lam sach.

        Ngoai le:
            ProjectError: Khi qua trinh lam sach that bai.
        """
        analysis = self.config["phan_tich"]
        rules = CatalogRules(analysis)
        cleaner = LamSachDuLieu(CleaningLog(), rules, CatalogJoiner())
        try:
            clean_df = cleaner.process(raw_df)
        except ProjectError:
            raise
        except (
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
            pd.errors.MergeError,
        ) as exc:
            raise ProjectError(f"cleaning failed ({exc})") from exc
        self.logger.info("lam-sach | %r", cleaner.log)
        return clean_df

    def run_clean(self) -> pd.DataFrame:
        """Thuc thi giai doan lam sach va ghi du lieu sach cung bang kiem toan.

        Tham so:
            Khong co (None).

        Tra ve:
            DataFrame da lam sach duoc ghi tai `dau_ra.sach`.

        Ngoai le:
            ProjectError: Khi thieu du lieu trung gian hoac lam sach loi.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        raw_df, nap_meta = read_interim_table(self.config)
        clean_df = self.clean_table(raw_df)
        invalidate_outputs(self.config, "lam-sach")
        write_clean_outputs(
            self.config, clean_df, nap_meta | {"so_dong_nap": len(raw_df)}
        )
        steps = clean_df.attrs["cleaning_steps"]
        note = (f"Phien gia: {steps['bang_gia']} | Mendeley: {steps['bang_mendeley']} | "
                f"API: {steps['bang_api']} | Sau ghep: {steps['sau_ghep']} | "
                "Loai trung, thieu, gia/volume loi, loc nganh va san")
        self.log_stage("lam-sach", start_ts, steps["bang_gia"], len(clean_df), note)
        return clean_df

    def load_clean_table(self) -> pd.DataFrame:
        """Doc bang CSV da lam sach tu `dau_ra.sach` va kiem tra SHA-256.

        Tham so:
            Khong co (None).

        Tra ve:
            DataFrame da lam sach doc tu tep CSV.

        Ngoai le:
            ProjectError: Khi tep CSV sach bi thieu, sai hash hoac loi doc.
        """
        clean_path = Path(self.config["dau_ra"]["sach"])
        if not clean_path.exists():
            raise ProjectError(
                f"{clean_path}: missing clean data; run 'lam-sach' first"
            )
        try:
            meta = read_json_mapping(Path(self.config["dau_ra"]["thong_tin_sach"]))
            nap_meta = read_json_mapping(Path(self.config["dau_ra"]["thong_tin_nap"]))
            if meta.get("sha256_sach") != file_hash(clean_path) or meta.get(
                "sha256_quy_tac"
            ) != rules_hash(self.config) or not nap_meta or (
                meta.get("sha256_tiep_nhan") != nap_meta.get("sha256_tiep_nhan")
                or nap_meta.get("sha256_quy_tac") != rules_hash(self.config)
            ):
                raise ProjectError("Clean data or rules changed; run 'lam-sach' again.")
            return pd.read_csv(clean_path, dtype={
                key: "string" for key in ("ticker", "date", "market", "group", "subgroup",
                                          "industry", "sector")
            }, keep_default_na=False)
        except (OSError, pd.errors.ParserError) as exc:
            raise ProjectError(
                f"{clean_path}: failed to read clean CSV ({exc})"
            ) from exc

    def run_analyze(self) -> dict[str, object]:
        """Thuc thi so sanh danh muc, thong ke mo ta, do nhay va phan ra nhom con HF.

        Tham so:
            Khong co (None).

        Tra ve:
            Dict cac chi so tong hop chinh de ghi vao `tom_tat.json`.

        Ngoai le:
            ProjectError: Khi thieu du lieu sach hoac phan tich that bai.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_df = self.load_clean_table()
        invalidate_outputs(self.config, "phan-tich")
        bang_dir = Path(self.config["dau_ra"]["bang"])
        tables = export_analysis_tables(
            clean_df,
            bang_dir,
            self.analyzer,
            self.subgroup_analyzer,
        )
        checks = ReportChecks(self.config["doi_chieu"])
        ket_qua = checks.write(clean_df)
        b10_key = "b10_phan_ra_nhom_con_hf.csv"
        if b10_key in tables:
            ket_qua.update(
                self.subgroup_analyzer.summary_metrics(clean_df, table=tables[b10_key])
            )
        b14_key = "b14_hai_danh_muc_theo_quy.csv"
        if b14_key in tables:
            ket_qua.update(HfSubgroupAnalyzer.quarterly_summary_metrics(tables[b14_key]))
        paths = [bang_dir / name for name in tables]
        paths.extend(bang_dir / name for name in (
            "so_sanh_danh_muc.csv", "ma_can_ra_soat.csv", "do_nhay_danh_muc.csv"
        ))
        write_stage_receipt(self.config, "thong_tin_phan_tich", paths, ket_qua)
        note = "So sanh danh muc, ma bat dong, do nhay va phan ra nhom con HF"
        n_rows = len(clean_df)
        self.log_stage("phan-tich", start_ts, n_rows, len(paths), note, output_unit="bang")
        return ket_qua

    def run_charts(self) -> list[Path]:
        """Ve va luu cac bieu do PNG vao thu muc `dau_ra.hinh`.

        Tham so:
            Khong co (None).

        Tra ve:
            Danh sach Path den cac tep anh PNG da tao.

        Ngoai le:
            ProjectError: Khi thieu du lieu sach hoac ve bieu do that bai.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_df = self.load_clean_table()
        meta = read_json_mapping(Path(self.config["dau_ra"]["thong_tin_sach"]))
        q_df: pd.DataFrame | None = None
        sub_df: pd.DataFrame | None = None
        if valid_stage_receipt(self.config, "thong_tin_phan_tich", meta):
            invalidate_outputs(self.config, "bieu-do")
            bang_dir = Path(self.config["dau_ra"]["bang"])
            b14_path = bang_dir / "b14_hai_danh_muc_theo_quy.csv"
            b10_path = bang_dir / "b10_phan_ra_nhom_con_hf.csv"
            if b14_path.is_file():
                q_df = pd.read_csv(b14_path)
            if b10_path.is_file():
                sub_df = pd.read_csv(b10_path)
        else:
            # Khong de bang phan tich cu ton tai khi quy tac da thay doi.
            invalidate_outputs(self.config, "phan-tich")
        hinh_dir = Path(self.config["dau_ra"]["hinh"])
        paths = self.renderer.render(
            clean_df, hinh_dir, quarterly=q_df, hf_subgroups=sub_df
        )
        write_stage_receipt(self.config, "thong_tin_bieu_do", paths)
        row_count = len(clean_df)
        self.log_stage(
            "bieu-do",
            start_ts,
            row_count,
            len(paths),
            f"Xuat {len(paths)} bieu do PNG do phan giai >= 150 dpi",
            output_unit="hinh",
        )
        return paths

    def write_summary(
        self,
        elapsed_sec: float,
        ket_qua: dict[str, object] | None = None,
    ) -> Path:
        """Ghi hoac cap nhat tep `ket_qua/tom_tat.json` dung chuan muc 5.4.

        Tham so:
            elapsed_sec: Tong thoi gian chay tinh bang giay cho lan goi nay.
            ket_qua: Dict ket qua phan tich moi tinh (tuy chon).

        Tra ve:
            Path den tep `tom_tat.json` da ghi.

        Ngoai le:
            ProjectError: Khi doc metadata cu hoac ghi tep JSON that bai.
        """
        summary_path = Path(self.config["dau_ra"]["tom_tat"])
        payload = build_summary_payload(self.config, elapsed_sec, ket_qua=ket_qua)
        write_json_mapping(summary_path, payload)
        return summary_path

    def run(self, stage: str) -> None:
        """Chay mot giai doan cu the hoac toan bo pipeline va ghi `tom_tat.json`.

        Tham so:
            stage: Mot trong cac gia tri `nap`, `lam-sach`, `phan-tich`,
                `bieu-do`, hoac `tat-ca`.

        Tra ve:
            Khong co (None).

        Ngoai le:
            ProjectError: Khi ten giai doan khong hop le hoac buoc chay loi.
        """
        if stage not in STAGES:
            raise ProjectError(f"Unknown stage: {stage!r}")
        if stage == "tat-ca":
            self._handler.flush()
            self._handler.stream.seek(0)
            self._handler.stream.truncate()
        t0 = time.perf_counter()
        self.logger.info("bat_dau_lan_chay=%s | yeu_cau=%s", datetime.now().isoformat(), stage)
        ket_qua: dict[str, object] | None = None
        steps = (
            ("nap", "lam-sach", "phan-tich", "bieu-do")
            if stage == "tat-ca"
            else (stage,)
        )
        for step in steps:
            if step == "nap":
                self.run_ingest()
            elif step == "lam-sach":
                self.run_clean()
            elif step == "phan-tich":
                ket_qua = self.run_analyze()
            elif step == "bieu-do":
                self.run_charts()
            print(f"[xong] {step}")
        self.write_summary(time.perf_counter() - t0, ket_qua=ket_qua)


def build_parser() -> argparse.ArgumentParser:
    """Tao bo phan tich tham so dong lenh (CLI) cho `chay.py`.

    Tham so:
        Khong co (None).

    Tra ve:
        Doi tuong `argparse.ArgumentParser` da cau hinh.

    Ngoai le:
        Khong co (None).
    """
    parser = argparse.ArgumentParser(
        description=("Chay quy trinh phan tich bien do gia co phieu tai chinh.")
    )
    parser.add_argument(
        "--giai-doan",
        required=True,
        choices=STAGES,
        help="Giai doan can chay trong quy trinh.",
    )
    parser.add_argument(
        "--cau-hinh",
        default="cau_hinh.yaml",
        help="Duong dan tuong doi den tep cau hinh YAML.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Doc tham so CLI, chay giai doan duoc yeu cau va xu ly ngoai le.

    Tham so:
        argv: Danh sach tham so tuy chon; mac dinh lay tu `sys.argv[1:]`.

    Tra ve:
        Ma thoat tien trinh (`0` neu thanh cong, `1` neu that bai).

    Ngoai le:
        Khong co (None).
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    runner: PipelineRunner | None = None
    try:
        runner = PipelineRunner(args.cau_hinh)
        runner.run(args.giai_doan)
        return 0
    except ProjectError as exc:
        if runner is not None:
            runner.logger.error("ProjectError: %s", exc)
        print(f"[loi] {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        if runner is not None:
            runner.logger.exception("UnexpectedError: %s", exc)
        print(f"[loi] Khong the hoan thanh: {exc}", file=sys.stderr)
        return 1
    finally:
        if runner is not None:
            runner.close()


if __name__ == "__main__":
    raise SystemExit(main())
