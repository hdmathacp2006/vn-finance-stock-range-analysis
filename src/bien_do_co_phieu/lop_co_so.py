"""Cac kieu co so, ngoai le va tien ich kiem toan dung chung."""
import hashlib
import json
from abc import ABC, abstractmethod
from collections.abc import Iterable
from operator import index
from pathlib import Path

import pandas as pd


class ProjectError(Exception):
    """Ngoai le nghiep vu khi cau hinh, du lieu hoac trang thai phan tich sai.

    Tham so:
        args: Thong tin ve tep, cot hoac quy tac gap loi.

    Tra ve:
        Doi tuong ProjectError.

    Ngoai le:
        Khong phat sinh ngoai le rieng khi khoi tao.
    """


class DataSource(ABC):
    """Giao dien abstract cho cac lop doc nguon tho.

    Tham so:
        Khong co. Lop con cai dat read(file_path).

    Tra ve:
        Giao dien doc DataFrame cua cac lop con.

    Ngoai le:
        TypeError: Khong the khoi tao truc tiep lop truu tuong.
    """

    @abstractmethod
    def read(self, file_path: Path) -> pd.DataFrame:
        """Doc dau vao thanh DataFrame, khong ghi tep.

        Tham so:
            file_path: Duong dan tep dau vao.

        Tra ve:
            DataFrame ket qua.

        Ngoai le:
            ProjectError: Tep khong doc duoc hoac khong dung luoc do nguon.
        """


class CleaningLog:
    """Theo doi cac moc xu ly va bon bo dem khuyet tat.

    Tham so:
        Khong co.

    Tra ve:
        Doi tuong CleaningLog.

    Ngoai le:
        ProjectError: Bo dem am hoac nhan khuyet tat khong hop le.
    """

    def __init__(self) -> None:
        """Khoi tao cac moc xu ly va bon bo dem rong.

        Tham so:
            Khong co.

        Tra ve:
            None.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        self.reset()

    def reset(self) -> None:
        """Dat lai bo dem va cac moc xu ly cho mot lan lam sach moi.

        Tham so:
            Khong co (None).

        Tra ve:
            None.

        Ngoai le:
            Khong co.
        """
        self._steps: dict[str, int] = {}
        self._defects: dict[str, int] = dict(
            gia_tri_thieu=0,
            ban_ghi_trung=0,
            kieu_sai=0,
            danh_muc_chuan_hoa=0,
        )

    @staticmethod
    def parse_non_negative(count: int, label: str) -> int:
        """Kiem tra va chuyen bo dem thanh int khong am.

        Tham so:
            count: So dem can ghi.
            label: Nhan mo ta gia tri.

        Tra ve:
            So nguyen.

        Ngoai le:
            ProjectError: Gia tri la bool, so am hoac khong phai so nguyen.
        """
        if isinstance(count, bool):
            raise ProjectError(f"CleaningLog: boolean count at {label!r}")
        try:
            value = index(count)
        except TypeError as exc:
            raise ProjectError(
                f"CleaningLog: invalid count at {label!r}"
            ) from exc
        if value < 0:
            raise ProjectError(
                f"CleaningLog: negative count at {label!r}: {value}"
            )
        return value

    @property
    def steps(self) -> dict[str, int]:
        """Tra ve ban sao cac moc xu ly da ghi.

        Tham so:
            Khong co.

        Tra ve:
            dict[str, int].

        Ngoai le:
            Khong co ngoai le rieng.
        """
        return self._steps.copy()

    @property
    def stats(self) -> dict[str, int]:
        """Tra ve ban sao bon bo dem chat luong.

        Tham so:
            Khong co.

        Tra ve:
            dict[str, int].

        Ngoai le:
            Khong co ngoai le rieng.
        """
        return self._defects.copy()

    def record_defect(self, category: str, count: int) -> None:
        """Cong don so khuyet tat vao bo dem da khai bao.

        Tham so:
            category: Ten bo dem khuyet tat.
            count: So dem can ghi.

        Tra ve:
            None.

        Ngoai le:
            ProjectError: Ten khuyet tat la hoac so dem am.
        """
        if category not in self._defects:
            raise ProjectError(
                f"CleaningLog: unknown defect category {category!r}"
            )
        self._defects[category] += self.parse_non_negative(count, category)

    def record_step(self, step_name: str, count: int) -> None:
        """Ghi so dong khong am tai mot moc xu ly.

        Tham so:
            step_name: Ten moc xu ly.
            count: So dem can ghi.

        Tra ve:
            None.

        Ngoai le:
            ProjectError: So dong khong phai so nguyen khong am.
        """
        self._steps[step_name] = self.parse_non_negative(count, step_name)

    def __len__(self) -> int:
        """Tra ve so muc dang duoc doi tuong quan ly.

        Tham so:
            Khong co.

        Tra ve:
            So nguyen.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        return len(self._steps)

    def __repr__(self) -> str:
        """Tra ve chuoi bieu dien doi tuong phuc vu debug.

        Tham so:
            Khong co.

        Tra ve:
            Chuoi.

        Ngoai le:
            Khong co ngoai le rieng.
        """
        return f"{type(self).__name__}({len(self)} steps, {self.stats!r})"


def validate_columns(
    df: pd.DataFrame,
    required_cols: Iterable[str],
    source_name: str,
) -> None:
    """Kiem tra DataFrame khong rong va co du cot bat buoc.

    Tham so:
        df: DataFrame dau vao.
        required_cols: Cac cot bat buoc.
        source_name: Ten nguon de bao loi.

    Tra ve:
        None.

    Ngoai le:
        ProjectError: Bang rong hoac thieu cot bat buoc.
    """
    missing = set(required_cols).difference(df.columns)
    if missing:
        cols = ", ".join(sorted(missing))
        raise ProjectError(f"{source_name}: missing columns {cols}")
    if df.empty:
        raise ProjectError(f"{source_name}: empty table")


def order_markets(
    present: Iterable[str], configured: Iterable[str]
) -> list[str]:
    """Sap xep ma san quan sat duoc theo thu tu cau hinh.

    Tham so:
        present: Cac ma san co trong mau.
        configured: Thu tu ma san cau hinh.

    Tra ve:
        list[str].

    Ngoai le:
        Khong co ngoai le rieng.
    """
    present_set = {str(m) for m in present}
    ordered = [str(m) for m in configured if str(m) in present_set]
    extras = sorted(present_set - set(ordered))
    return ordered + extras


def read_json_mapping(path: Path) -> dict:
    """Doc JSON object; tra dict rong neu tep chua ton tai.

    Tham so:
        path: Duong dan tep JSON hoac tep can kiem.

    Tra ve:
        Dict ket qua.

    Ngoai le:
        ProjectError: JSON bi hong hoac goc khong phai object.
    """
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ProjectError(f"{path}: failed to read JSON ({exc})") from exc
    if not isinstance(data, dict):
        raise ProjectError(f"{path}: JSON root must be an object")
    return data


def write_json_mapping(path: Path, payload: dict) -> None:
    """Ghi dict thanh JSON UTF-8 voi indent hai dau cach.

    Tham so:
        path: Duong dan tep JSON hoac tep can kiem.
        payload: Dict noi dung JSON.

    Tra ve:
        None.

    Ngoai le:
        ProjectError: Du lieu khong bieu dien duoc bang JSON hoac khong ghi duoc tep.
    """
    try:
        content = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    except (OSError, TypeError, ValueError) as exc:
        raise ProjectError(f"{path}: failed to write JSON ({exc})") from exc


def file_hash(path: Path) -> str:
    """Tinh SHA-256 cua tep ma khong tai toan bo ZIP vao bo nho.

    Tham so:
        path: Duong dan tep JSON hoac tep can kiem.

    Tra ve:
        Chuoi.

    Ngoai le:
        OSError: Khong the truy cap tep hoac thu muc.
    """
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rules_hash(config: dict) -> str:
    """Tinh SHA-256 cua cac quy tac anh huong den mau sach.

    Tham so:
        config: Dict cau hinh.

    Tra ve:
        Chuoi.

    Ngoai le:
        KeyError: Thieu cot hoac khoa cau hinh bat buoc.
    """
    rules = {key: config[key] for key in ("gia", "mendeley", "api", "tep_nguon")}
    rules["phan_tich"] = {
        key: value
        for key, value in config["phan_tich"].items()
        if key not in {"nguong_phien", "nhan_thi_truong"}
    }
    return hashlib.sha256(json.dumps(rules, sort_keys=True).encode()).hexdigest()


def analysis_hash(config: dict) -> str:
    """Tinh SHA-256 cho cac quy tac anh huong den ket qua phan tich va bieu do.

    Tham so:
        config: Cau hinh da kiem tra.

    Tra ve:
        Chuoi SHA-256 dang hex.

    Ngoai le:
        KeyError: Khi thieu muc cau hinh.
    """
    settings = {"rules": rules_hash(config), "analysis": config["phan_tich"],
                "priority": config["doi_chieu"]["nhan_uu_tien"], "seed": config["seed"]}
    return hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()
