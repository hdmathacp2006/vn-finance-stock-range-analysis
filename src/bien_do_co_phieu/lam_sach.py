"""Lam sach bang gia va hop nhat hai danh muc co phieu."""

import pandas as pd

from .cau_hinh import load_config
from .lop_co_so import CleaningLog, ProjectError, validate_columns


PRICE_COLUMNS = ["ticker", "date", "open", "high", "low", "close", "volume"]
HISTORY_COLUMNS = ["ticker", "company_history", "industry", "market_history"]
API_COLUMNS = ["ticker", "company_api", "sector", "market_api"]
OUTPUT_COLUMNS = PRICE_COLUMNS + ["market", "group", "subgroup", "range_pct"]


def tach_nguon(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Tach bang tong hop thanh ba nguon.
    Tham so:
        df: Bang co cot nguon.
    Tra ve:
        Ba bang doc lap: gia, Mendeley va API.
    Ngoai le:
        ProjectError: Khi bang rong, thieu cot hoac co nhan nguon sai.
    """
    validate_columns(df, ["nguon"], "Lam sach")
    # Báo dòng có nhãn sai để dữ liệu không bị bỏ qua khi tách bảng.
    nguon_sai = ~df["nguon"].isin(["gia", "mendeley", "api"])
    if nguon_sai.any():
        nhan = df.loc[nguon_sai, "nguon"].iloc[0]
        raise ProjectError(f"Lam sach: nhan cot nguon khong hop le: {nhan!r}.")
    gia = df.loc[df["nguon"] == "gia"].copy()
    danh_muc = df.loc[df["nguon"] == "mendeley"].copy()
    api = df.loc[df["nguon"] == "api"].copy()
    return gia, danh_muc, api


class CatalogRules:
    """Chuan hoa chuoi va ghi lai so o danh muc da doi."""

    @staticmethod
    def normalize_text(cot: pd.Series) -> pd.Series:
        """Chuan hoa NFC va khoang trang.
        Tham so:
            cot: Cot can chuan hoa.
        Tra ve:
            Cot chuoi; o rong hoac toan khoang trang thanh NA.
        Ngoai le:
            Khong chu dong phat sinh ngoai le.
        """
        cot = cot.astype("string").str.normalize("NFC")  # Giữ giá trị thiếu
        cot = cot.str.split().str.join(" ")
        return cot.replace("", pd.NA)

    def normalize(
        self, bang: pd.DataFrame, cot: str, in_hoa: bool, log: CleaningLog
    ) -> None:
        """Chuan hoa mot cot tren bang da duoc sao chep.
        Tham so:
            bang: Bang thuoc mot nguon.
            cot: Ten cot can chuan hoa.
            in_hoa: Co viet hoa ma co phieu hoac san hay khong.
            log: Nhat ky ghi so o thuc su doi.
        Tra ve:
            None.
        Ngoai le:
            Khong chu dong phat sinh ngoai le.
        """
        truoc = bang[cot].astype("string")
        sau = self.normalize_text(truoc)
        if in_hoa:
            sau = sau.str.upper()
        # Ô rỗng được tính vào lỗi thiếu, không tính hai lần.
        da_doi = sau.notna() & truoc.ne(sau).fillna(False)
        log.record_defect("danh_muc_chuan_hoa", int(da_doi.sum()))
        bang[cot] = sau


def chuan_hoa_chuoi(cot: pd.Series) -> pd.Series:
    """Chuan hoa NFC va khoang trang.
    Tham so:
        cot: Cot chuoi dau vao.
    Tra ve:
        Cot chuoi da chuan hoa.
    Ngoai le:
        Khong chu dong phat sinh ngoai le.
    """
    return CatalogRules.normalize_text(cot)


def chuan_hoa_chu_hoa(cot: pd.Series) -> pd.Series:
    """Chuan hoa chuoi va viet hoa.
    Tham so:
        cot: Cot ma co phieu hoac san.
    Tra ve:
        Cot chuoi da viet hoa.
    Ngoai le:
        Khong chu dong phat sinh ngoai le.
    """
    return chuan_hoa_chuoi(cot).str.upper()


def chuyen_kieu_du_lieu(
    bang: pd.DataFrame, config: dict | None = None
) -> pd.DataFrame:
    """Doi ngay va OHLCV sang kieu dung.
    Tham so:
        bang: Bang gia.
        config: Phan phan_tich cua cau hinh, neu da doc.
    Tra ve:
        Bang moi co ngay va so da chuyen kieu.
    Ngoai le:
        ProjectError: Khi cau hinh khong hop le.
    """
    bang = bang.copy()
    if config is None:
        config = load_config()["phan_tich"]
    bang["date"] = pd.to_datetime(
        bang["date"], format=config["dinh_dang_ngay"], errors="coerce"
    )
    for cot in PRICE_COLUMNS[2:]:
        so = pd.to_numeric(bang[cot], errors="coerce")
        # Số vô cực không phải giá hay khối lượng hợp lệ.
        bang[cot] = so.replace([float("inf"), float("-inf")], float("nan"))
    return bang


def xu_ly_du_lieu_thieu(bang: pd.DataFrame, cot: list[str]) -> pd.DataFrame:
    """Loai dong thieu o cac cot bat buoc.
    Tham so:
        bang: Bang can xu ly.
        cot: Danh sach cot bat buoc.
    Tra ve:
        Bang da bo dong thieu.
    Ngoai le:
        Khong chu dong phat sinh ngoai le.
    """
    return bang.replace("", pd.NA).dropna(subset=cot)


def xu_ly_trung_lap(bang: pd.DataFrame) -> pd.DataFrame:
    """Loai ban sao, giu dong dau tien.
    Tham so:
        bang: Bang can xu ly.
    Tra ve:
        Bang da bo dong trung lap hoan toan.
    Ngoai le:
        Khong chu dong phat sinh ngoai le.
    """
    return bang.drop_duplicates(keep="first")


def ghep_du_lieu(
    gia: pd.DataFrame, danh_muc: pd.DataFrame, api: pd.DataFrame
) -> pd.DataFrame:
    """Ghep trai bang gia voi hai danh muc theo ticker.
    Tham so:
        gia: Bang gia giao dich.
        danh_muc: Bang danh muc Mendeley.
        api: Bang danh muc API.
    Tra ve:
        Bang ghep giu nguyen so dong cua bang gia.
    Ngoai le:
        ProjectError: Khi danh muc co ma trung hoac so dong thay doi.
    """
    bang = gia[PRICE_COLUMNS]
    for nguon, bang_phai in (
        ("Mendeley", danh_muc[HISTORY_COLUMNS]), ("API", api[API_COLUMNS])
    ):
        # Hai bản ghi khác nhau cùng mã không thể chọn tùy ý.
        trung = bang_phai["ticker"].duplicated(keep=False)
        if trung.any():
            ma = bang_phai.loc[trung, "ticker"].iloc[0]
            raise ProjectError(f"{nguon}: khoa ticker {ma!r} bi trung.")
        bang = bang.merge(
            bang_phai, on="ticker", how="left", validate="many_to_one"
        )
    if len(bang) != len(gia):
        raise ProjectError("So dong thay doi sau khi ghep.")
    return bang


def loc_co_phieu(
    bang: pd.DataFrame, config: dict | None = None
) -> pd.DataFrame:
    """Loc co phieu cung san va co du thong tin nganh.
    Tham so:
        bang: Bang da ghep ba nguon.
        config: Phan phan_tich cua cau hinh, neu da doc.
    Tra ve:
        Bang chi con cac co phieu thoa dieu kien.
    Ngoai le:
        ProjectError: Khi cau hinh khong hop le.
    """
    if config is None:
        config = load_config()["phan_tich"]
    bang = bang.replace("", pd.NA)
    cung_san = bang["market_history"] == bang["market_api"]
    san_hop_le = bang["market_history"].isin(config["thi_truong"])
    du_nganh = bang["industry"].notna() & bang["sector"].notna()
    return bang[cung_san & san_hop_le & du_nganh]


def phan_nhom(bang: pd.DataFrame, config: dict | None = None) -> pd.DataFrame:
    """Phan nhom theo hai nguon xep hang nganh tai chinh.
    Tham so:
        bang: Bang co phieu da loc theo san va nganh.
        config: Phan phan_tich cua cau hinh, neu da doc.
    Tra ve:
        Bang co group, subgroup, market cua cac ma thuoc mau.
    Ngoai le:
        ProjectError: Khi cau hinh khong hop le.
    """
    bang = bang.copy()
    if config is None:
        config = load_config()["phan_tich"]
    # Báo đúng khóa cấu hình nếu quy tắc phân ngành bị bỏ sót.
    nganh = config.get("nganh_tai_chinh")
    sector = config.get("sector_tai_chinh")
    if not isinstance(nganh, list) or not nganh:
        raise ProjectError("phan_tich.nganh_tai_chinh phai la danh sach nganh.")
    if not isinstance(sector, str) or not sector.strip():
        raise ProjectError("phan_tich.sector_tai_chinh phai la chuoi co gia tri.")

    tai_chinh_mendeley = bang["industry"].isin(nganh)
    tai_chinh_api = bang["sector"] == sector

    ca_hai = tai_chinh_mendeley & tai_chinh_api
    chi_mendeley = tai_chinh_mendeley & ~tai_chinh_api
    chi_api = ~tai_chinh_mendeley & tai_chinh_api

    bang["group"] = pd.NA
    bang["subgroup"] = pd.NA
    bang.loc[ca_hai, ["group", "subgroup"]] = "ca_hai"
    bang.loc[chi_mendeley | chi_api, "group"] = "chi_mot"
    bang.loc[chi_mendeley, "subgroup"] = "chi_mendeley"
    bang.loc[chi_api, "subgroup"] = "chi_hugging_face"
    bang["market"] = bang["market_history"]
    return bang.dropna(subset=["group"])


def ly_do_loai_phien(bang: pd.DataFrame) -> pd.Series:
    """Gan ly do cho cac phien co gia hoac khoi luong khong hop le.
    Tham so:
        bang: Bang gia da chuyen kieu va loai gia tri thieu.
    Tra ve:
        Cot ly do; phien hop le nhan NA.
    Ngoai le:
        Khong chu dong phat sinh ngoai le.
    """
    gia_duong = (bang[["open", "high", "low", "close"]] > 0).all(axis=1)
    cao_hop_le = bang["high"] >= bang[["open", "low", "close"]].max(axis=1)
    thap_hop_le = bang["low"] <= bang[["open", "high", "close"]].min(axis=1)

    # Mỗi phiên ghi một lý do chính, ưu tiên khối lượng rồi tới giá.
    ly_do = pd.Series(pd.NA, index=bang.index, dtype="string")
    ly_do.loc[~(cao_hop_le & thap_hop_le)] = "ohlc_khong_hop_le"
    ly_do.loc[~gia_duong] = "gia_khong_duong"
    ly_do.loc[bang["volume"] < 0] = "khoi_luong_am"
    ly_do.loc[bang["volume"] == 0] = "khoi_luong_bang_0"
    return ly_do


def kiem_tra_gia(bang: pd.DataFrame) -> pd.DataFrame:
    """Giu cac phien co gia va khoi luong hop le.
    Tham so:
        bang: Bang gia da chuyen kieu.
    Tra ve:
        Bang chi con cac phien hop le.
    Ngoai le:
        Khong chu dong phat sinh ngoai le.
    """
    return bang[ly_do_loai_phien(bang).isna()]


def tinh_bien_do(bang: pd.DataFrame) -> pd.DataFrame:
    """Tinh bien do trong phien theo phan tram gia mo cua.
    Tham so:
        bang: Bang da kiem tra gia.
    Tra ve:
        Bang moi co them cot range_pct.
    Ngoai le:
        Khong chu dong phat sinh ngoai le.
    """
    bang = bang.copy()
    # Giữ độ chính xác cho bước tính trung vị theo mã và theo nhóm.
    bang["range_pct"] = 100 * (bang["high"] - bang["low"]) / bang["open"]
    return bang


def kiem_tra_cot_toan_thieu(
    bang: pd.DataFrame, cot_bat_buoc: list[str], nguon: str
) -> None:
    """Bao loi khi mot cot bat buoc khong co gia tri nao.
    Tham so:
        bang: Bang co cac cot da doi chuoi rong thanh NA.
        cot_bat_buoc: Cac cot phai co it nhat mot gia tri.
        nguon: Ten nguon dung trong thong bao loi.
    Tra ve:
        None.
    Ngoai le:
        ProjectError: Khi co cot bat buoc toan gia tri thieu.
    """
    for cot in cot_bat_buoc:
        if bang[cot].isna().all():
            raise ProjectError(f"{nguon}: cot {cot!r} toan gia tri thieu.")


def phien_bi_loai(
    bang: pd.DataFrame, ly_do: pd.Series
) -> list[dict[str, object]]:
    """Chuan bi dong doi soat de buoc chay co the xuat CSV.
    Tham so:
        bang: Bang gia hoac bang da ghep.
        ly_do: Cot ly do song song voi bang, NA neu giu.
    Tra ve:
        Danh sach ban ghi ticker, date va ly_do.
    Ngoai le:
        Khong chu dong phat sinh ngoai le.
    """
    bi_loai = ly_do.notna()
    audit = bang.loc[bi_loai, ["ticker", "date"]].copy()
    audit["date"] = audit["date"].astype("string")
    audit["ly_do"] = ly_do.loc[bi_loai]
    # Dùng kiểu Python để nhật ký đưa vào JSON được.
    return audit.astype(object).where(audit.notna(), None).to_dict("records")


class DataCleaner:
    """Dieu phoi lam sach, ghep bang va luu so lieu doi soat."""

    def __init__(self, rules: CatalogRules) -> None:
        self.rules = rules

    def prepare_prices(
        self, gia: pd.DataFrame, config: dict, log: CleaningLog
    ) -> tuple[pd.DataFrame, list[dict[str, object]]]:
        """Chuan hoa ma, chuyen kieu va bo cac phien thieu hoac trung.
        Tham so:
            gia: Bang gia tho.
            config: Phan phan_tich trong cau hinh.
            log: Nhat ky lam sach.
        Tra ve:
            Bang gia da xu ly va cac phien bi loai.
        Ngoai le:
            ProjectError: Khi cot bat buoc toan gia tri thieu.
        """
        gia = gia.replace(r"^\s*$", pd.NA, regex=True)
        self.rules.normalize(gia, "ticker", True, log)
        log.record_step("gia_sau_chuan_hoa", len(gia))
        kiem_tra_cot_toan_thieu(gia, PRICE_COLUMNS, "Bang gia")

        # So sánh cùng vị trí ô để phân biệt thiếu sẵn với lỗi chuyển kiểu.
        thieu = gia.isna()
        da_doi = chuyen_kieu_du_lieu(gia, config)
        sai_kieu = da_doi.isna() & ~thieu
        log.record_defect("gia_tri_thieu", int(thieu.sum().sum()))
        log.record_defect("kieu_sai", int(sai_kieu.sum().sum()))
        log.record_step("sau_chuyen_kieu", len(da_doi))

        ly_do = pd.Series(pd.NA, index=gia.index, dtype="string")
        ly_do.loc[sai_kieu.any(axis=1)] = "kieu_sai"
        ly_do.loc[thieu.any(axis=1)] = "gia_tri_thieu"
        audit = phien_bi_loai(gia, ly_do)
        da_doi = da_doi.dropna(subset=PRICE_COLUMNS)
        log.record_step("gia_sau_xu_ly_thieu", len(da_doi))

        # Cùng một bản sao chỉ bị loại và đếm một lần.
        trung = da_doi.duplicated()
        ly_do = pd.Series("trung", index=da_doi.index, dtype="string")
        audit.extend(phien_bi_loai(da_doi, ly_do.where(trung)))
        log.record_defect("ban_ghi_trung", int(trung.sum()))
        gia_sach = da_doi.loc[~trung]
        log.record_step("gia_sau_xu_ly_trung", len(gia_sach))
        return gia_sach, audit

    def prepare_catalog(
        self, bang: pd.DataFrame, nguon: str, cot: list[str], log: CleaningLog
    ) -> pd.DataFrame:
        """Chuan hoa ma, ten, nganh va san cua mot danh muc.
        Tham so:
            bang: Bang danh muc tho.
            nguon: Ten nguon de ghi nhat ky.
            cot: Cac cot theo thu tu ma, ten, nganh, san.
            log: Nhat ky lam sach.
        Tra ve:
            Bang danh muc da chuan hoa, giu NA o nganh va san.
        Ngoai le:
            ProjectError: Khi mot cot phan loai bat buoc toan thieu.
        """
        ma, ten, nganh, san = cot
        for ten_cot in cot:
            self.rules.normalize(bang, ten_cot, ten_cot in (ma, san), log)
        log.record_step(f"{nguon}_sau_chuan_hoa", len(bang))
        kiem_tra_cot_toan_thieu(bang, [ma, nganh, san], nguon)
        log.record_defect("gia_tri_thieu", int(bang[cot].isna().sum().sum()))

        # Giữ ô ngành và sàn còn thiếu để bước lọc có thể nhận diện.
        bang = xu_ly_du_lieu_thieu(bang, [ma])
        log.record_step(f"{nguon}_sau_xu_ly_thieu", len(bang))
        sach = xu_ly_trung_lap(bang)
        log.record_defect("ban_ghi_trung", len(bang) - len(sach))
        log.record_step(f"{nguon}_sau_xu_ly_trung", len(sach))
        return sach

    def clean(self, df: pd.DataFrame) -> pd.DataFrame:
        """Lam sach du lieu ba nguon va gan thong ke vao attrs.
        Tham so:
            df: Bang tong hop dau vao.
        Tra ve:
            Bang sach gom 11 cot va nhat ky, khong ghi tep.
        Ngoai le:
            ProjectError: Khi du lieu, khoa ghep hoac cau hinh sai.
        """
        gia, danh_muc, api = tach_nguon(df)
        config = load_config()["phan_tich"]
        log = CleaningLog()
        log.record_step("du_lieu_ban_dau", len(df))
        for nguon, bang, cot in (
            ("gia", gia, PRICE_COLUMNS),
            ("mendeley", danh_muc, HISTORY_COLUMNS),
            ("api", api, API_COLUMNS),
        ):
            validate_columns(bang, cot, nguon)
            log.record_step(f"bang_{nguon}", len(bang))

        # Tách cột theo nguồn trước khi đếm để không tính NA do nối bảng.
        gia = gia[PRICE_COLUMNS]
        # Bộ nạp đếm bản sao toàn lịch sử, đã gồm bản sao trong kỳ.
        trung_ngoai_ky = max(
            0, df.attrs.get("gia_tho_trung", 0) - int(gia.duplicated().sum())
        )
        log.record_defect("ban_ghi_trung", trung_ngoai_ky)
        log.record_defect("kieu_sai", df.attrs.get("sai_kieu_ngoai_ky", 0))
        log.record_defect("gia_tri_thieu", df.attrs.get("thieu_ngoai_ky", 0))
        gia, audit = self.prepare_prices(gia, config, log)
        danh_muc = self.prepare_catalog(
            danh_muc[HISTORY_COLUMNS].copy(), "mendeley", HISTORY_COLUMNS, log
        )
        api = self.prepare_catalog(
            api[API_COLUMNS].copy(), "api", API_COLUMNS, log
        )

        # Ghi mã không khớp trước khi lọc, phân biệt từng danh mục.
        bang = ghep_du_lieu(gia, danh_muc, api)
        log.record_step("sau_ghep", len(bang))
        ma_gia = gia["ticker"].drop_duplicates()
        khoa_khong_khop = [
            {"ticker": ma, "nguon_thieu": nguon}
            for nguon, bang_nguon in (("mendeley", danh_muc), ("api", api))
            for ma in ma_gia[~ma_gia.isin(bang_nguon["ticker"])]
        ]

        bang = loc_co_phieu(bang, config)
        log.record_step("sau_loc", len(bang))
        bang = phan_nhom(bang, config)
        log.record_step("sau_phan_nhom", len(bang))
        ly_do = ly_do_loai_phien(bang)
        audit.extend(phien_bi_loai(bang, ly_do))
        bang = bang.loc[ly_do.isna()]
        log.record_step("sau_kiem_tra_gia", len(bang))
        bang = tinh_bien_do(bang)[OUTPUT_COLUMNS].copy()
        log.record_step("sau_tinh_bien_do", len(bang))

        # Đề §5.2: trả nhật ký trong bộ nhớ, chay.py sẽ xuất bảng đối soát.
        bang.attrs["cleaning_steps"] = log.steps
        bang.attrs["cleaning_stats"] = log.stats
        bang.attrs["khoa_khong_khop"] = khoa_khong_khop
        bang.attrs["phien_bi_loai"] = audit
        return bang

    @staticmethod
    def statistics(truoc: pd.DataFrame, sau: pd.DataFrame) -> dict[str, int]:
        """Lay bo dem da ghi cho cap bang truoc va sau lam sach.
        Tham so:
            truoc: Bang dau vao.
            sau: Bang do clean tra ve.
        Tra ve:
            Ban sao tu dien gom dung bon bo dem khuyet tat.
        Ngoai le:
            ProjectError: Khi thieu thong ke hoac so dong dau vao lech.
        """
        stats = sau.attrs.get("cleaning_stats")
        steps = sau.attrs.get("cleaning_steps", {})
        valid_keys = CleaningLog().stats.keys()
        if not isinstance(stats, dict) or stats.keys() != valid_keys:
            raise ProjectError("Bang sau khong co du thong ke lam sach.")
        if steps.get("du_lieu_ban_dau") != len(truoc):
            raise ProjectError("So dong bang truoc khong khop nhat ky lam sach.")
        if any(type(so) is not int or so < 0 for so in stats.values()):
            raise ProjectError("Bo dem lam sach phai la so nguyen khong am.")
        return stats.copy()


def lam_sach(df: pd.DataFrame) -> pd.DataFrame:
    """Lam sach va hop nhat gia voi hai danh muc.
    Tham so:
        df: Bang du lieu tong hop tu ba nguon.
    Tra ve:
        Bang sach co nhat ky trong attrs.
    Ngoai le:
        ProjectError: Khi du lieu hoac cau hinh khong hop le.
    """
    return DataCleaner(CatalogRules()).clean(df)


def thong_ke_lam_sach(truoc: pd.DataFrame, sau: pd.DataFrame) -> dict[str, int]:
    """Tra ve bon so dem khuyet tat da xu ly.
    Tham so:
        truoc: Bang truoc khi lam sach.
        sau: Bang do lam_sach tra ve.
    Tra ve:
        Tu dien bon so dem nguyen.
    Ngoai le:
        ProjectError: Khi bang sau khong co thong ke hop le.
    """
    return DataCleaner.statistics(truoc, sau)
    