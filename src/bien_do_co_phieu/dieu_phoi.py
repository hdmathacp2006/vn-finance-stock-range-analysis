"""Dieu phoi cac giai doan nap, lam sach, phan tich, ve bieu do va ghi nhat ky."""

import time
from datetime import datetime
from pathlib import Path

import pandas as pd

from .bieu_do import ChartRenderer
from .doi_chieu import ReportChecks
from .du_lieu_ve import prepare_chart_data
from .lam_sach import CatalogJoiner, CatalogRules, LamSachDuLieu
from .lop_co_so import (
    CleaningLog,
    ProjectError,
    file_hash,
    read_json_mapping,
    rules_hash,
    write_json_mapping,
)
from .nap import DataLoader
from .phan_tich import AnalysisResult, analyze_sessions
from .xac_minh_nguon import SourceSnapshotVerifier
from .xuat_ket_qua import (
    build_stage_logger,
    build_summary_payload,
    export_analysis_tables,
    invalidate_outputs,
    read_analysis_result,
    read_interim_table,
    valid_stage_receipt,
    write_clean_outputs,
    write_stage_receipt,
)

STAGES = ("nap", "lam-sach", "phan-tich", "bieu-do", "tat-ca")


class PipelineRunner:
    """Dieu phoi cac giai doan nap, lam sach, phan tich, ve bieu do va ghi log.

    Cac thanh phan nhan qua `__init__`; diem ghep doi tuong that nam o `chay.py`.

    Tham so:
        config: Cau hinh da kiem tra hop le.
        verifier: Bo xac minh tep nguon.
        loader: Bo nap du lieu.
        checks: Bo doi chieu dung chung.
        renderer: Bo ve bieu do.

    Tra ve:
        Thuc the PipelineRunner da khoi tao.

    Ngoai le:
        ProjectError: Khi thanh phan truyen vao khong dung kieu.
        OSError: Khi khong the mo tep log.
    """

    def __init__(
        self,
        config: dict,
        *,
        verifier: SourceSnapshotVerifier,
        loader: DataLoader,
        checks: ReportChecks,
        renderer: ChartRenderer,
    ) -> None:
        """Nhan cac thanh phan da ghep tu loi vao CLI va mo tep nhat ky.

        Tham so:
            config: Cau hinh da kiem tra hop le tu `load_config`.
            verifier: Bo xac minh tep nguon, chay truoc bo nap.
            loader: Bo nap ba nguon, tao tu cung cau hinh voi `verifier`.
            checks: Bo doi chieu (chua `RangeAnalyzer`) dung chung cho phan tich.
            renderer: Bo ve bieu do chi doc cac bang da tinh.

        Tra ve:
            Khong co (None).

        Ngoai le:
            ProjectError: Khi mot thanh phan khong dung kieu.
            OSError: Khi khong the mo tep log.
        """
        for name, part, kind in (
            ("verifier", verifier, SourceSnapshotVerifier),
            ("loader", loader, DataLoader),
            ("checks", checks, ReportChecks),
            ("renderer", renderer, ChartRenderer),
        ):
            if not isinstance(part, kind):
                raise ProjectError(f"PipelineRunner: invalid {name}")
        self.config = config
        self.snapshot_verifier = verifier
        self.loader = loader
        self.checks = checks
        self.analyzer = checks.analyzer
        self.renderer = renderer
        log_path = Path(self.config["dau_ra"]["log"])
        self.logger, self.file_handler = build_stage_logger(log_path, f"bien_do.{id(self)}")

    def close(self) -> None:
        """Dong va go bo FileHandler khoi logger mot cach an toan.

        Tham so:
            Khong co (None).

        Tra ve:
            Khong co (None).

        Ngoai le:
            Khong co (None).
        """
        self.logger.removeHandler(self.file_handler)
        self.file_handler.close()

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

    def run_analyze(self) -> AnalysisResult:
        """Thuc thi so sanh danh muc, thong ke mo ta, do nhay va phan ra nhom con HF.

        Tham so:
            Khong co (None).

        Tra ve:
            Cac bang, chi so va du lieu ve cua lan tinh hien tai.

        Ngoai le:
            ProjectError: Khi thieu du lieu sach hoac phan tich that bai.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_df = self.load_clean_table()
        invalidate_outputs(self.config, "phan-tich")
        bang_dir = Path(self.config["dau_ra"]["bang"])
        result = analyze_sessions(clean_df, self.checks)
        tables = export_analysis_tables(result, bang_dir)
        ket_qua = result.metrics
        paths = [bang_dir / name for name in tables]
        write_stage_receipt(self.config, "thong_tin_phan_tich", paths, ket_qua)
        note = "So sanh danh muc, ma bat dong, do nhay va phan ra nhom con HF"
        n_rows = len(clean_df)
        self.log_stage("phan-tich", start_ts, n_rows, len(paths), note, output_unit="bang")
        return result

    def run_charts(self, result: AnalysisResult | None = None) -> list[Path]:
        """Ve va luu cac bieu do PNG vao thu muc dau_ra.hinh.

        Tham so:
            result: Ket qua cua buoc phan tich khi chay tat-ca.

        Tra ve:
            Danh sach Path den cac tep anh PNG da tao.

        Ngoai le:
            ProjectError: Khi thieu du lieu sach hoac ve bieu do that bai.
        """
        start_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        clean_df = self.load_clean_table()
        meta = read_json_mapping(Path(self.config["dau_ra"]["thong_tin_sach"]))
        receipt = valid_stage_receipt(self.config, "thong_tin_phan_tich", meta)
        if receipt and result is None:
            result = read_analysis_result(receipt, clean_df, self.checks)
        if receipt and result is not None:
            invalidate_outputs(self.config, "bieu-do")
        else:
            invalidate_outputs(self.config, "phan-tich")
            result = None
        hinh_dir = Path(self.config["dau_ra"]["hinh"])
        data = prepare_chart_data(clean_df, self.checks, result=result)
        paths = self.renderer.render(data, hinh_dir)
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
            self.file_handler.flush()
            self.file_handler.stream.seek(0)
            self.file_handler.stream.truncate()
        t0 = time.perf_counter()
        self.logger.info("bat_dau_lan_chay=%s | yeu_cau=%s", datetime.now().isoformat(), stage)
        ket_qua: dict[str, object] | None = None
        result = None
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
                result = self.run_analyze()
                ket_qua = result.metrics
            elif step == "bieu-do":
                self.run_charts(result)
            print(f"[xong] {step}")
        self.write_summary(time.perf_counter() - t0, ket_qua=ket_qua)
