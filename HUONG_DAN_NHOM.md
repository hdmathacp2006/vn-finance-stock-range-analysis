# Hướng dẫn bàn giao & triển khai phần còn lại — Đồ án MTH10605

Tài liệu này giúp các thành viên còn lại hiểu rõ **những gì đã làm xong**, **giao ước dùng chung bắt buộc**, và **từng việc cần hoàn thành** để đạt điểm tối đa (8,5–10) ở mọi tiêu chí chấm bài.

---

## 1. Hiện trạng đã hoàn thành & kiểm chứng trong `me/`

Phần nền tảng (**cấu hình, lớp cơ sở, nạp dữ liệu, dữ liệu thô, kiểm thử nạp**) đã hoàn tất và chạy xanh:

| Thành phần | Trạng thái | Vai trò & điểm cần biết |
|---|---|---|
| `cau_hinh.yaml` | Đã xong | Chứa toàn bộ đường dẫn tương đối, cột ánh xạ, mốc ngày `2021-07-01` → `2023-01-01`, danh mục ngành tài chính và `seed: 20262`. **(Cần điền `nhom` và `thanh_vien` thật trước khi nộp).** |
| `src/bien_do_co_phieu/lop_co_so.py` | Đã xong | Cung cấp `ProjectError`, lớp trừu tượng `DataSource(ABC)`, lớp kiểm toán `CleaningLog` (với `@property steps`, `@property stats`, `record_defect`, `record_step`, `__len__`, `__repr__`, `@staticmethod parse_non_negative`), và hàm `validate_columns`. |
| `src/bien_do_co_phieu/cau_hinh.py` | Đã xong | Cung cấp `load_config(config_path="cau_hinh.yaml")` kiểm tra đủ khóa, `seed`, ngày tháng, và chặn mọi đường dẫn tuyệt đối / ổ đĩa / `..` / ghi đè `data/raw/`. |
| `src/bien_do_co_phieu/nap.py` | Đã xong | Cung cấp `ZipPriceSource`, `CatalogCsvSource`, `PaginatedApiSource`, `DataLoader`, và hàm công khai `nap_du_lieu(duong_dan)`. Đọc offline cả 3 nguồn và đối chiếu khớp từng ô API với `data/external/vietnam.csv`. |
| `src/bien_do_co_phieu/__init__.py` | Tạm thời | Hiện xuất `nap_du_lieu`. **Khi ghép đủ code, bắt buộc bổ sung đủ 6 hàm theo §5.2.** |
| `data/raw/` & `data/external/` | Đã đủ | Đủ ZIP Kaggle v2 (`171.506.784` byte), `Company_list.csv`, 14 trang `hf_pages/`, `CACH_LAY_DU_LIEU.md`, và `vietnam.csv` — đã kiểm khớp SHA-256 và chạy thử `nap_du_lieu('data/raw')` ra `597.081` dòng. **Tuyệt đối không sửa tay tệp trong `data/raw/`.** |
| `tests/` | Đã có phần nạp | `conftest.py`, `du_lieu_mau/lich_su.csv`, `test_nap.py` (**9/9 test pass** offline). |

---

## 2. Giao ước bắt buộc cho cả nhóm (đọc kỹ trước khi code)

### 2.1. Tái sử dụng & cùng đóng góp cho 2 tệp nền tảng (`lop_co_so.py` & `cau_hinh.py`)
> **Lưu ý:** `src/bien_do_co_phieu/lop_co_so.py` và `src/bien_do_co_phieu/cau_hinh.py` là **2 tệp dùng chung mà mọi thành viên đều có thể / nên tham gia đóng góp qua PR** (ví dụ: bổ sung kiểm tra cấu hình cho phần làm sạch/phân tích/biểu đồ hoặc thêm helper dùng chung), miễn không làm gãy 5 giao diện hiện có (`ProjectError`, `DataSource`, `CleaningLog`, `validate_columns`, `load_config`) và giữ `pytest -q` luôn xanh.

1. **Ngoại lệ riêng (§5.1):** Mọi lỗi do chương trình chủ động phát ra **phải** `raise ProjectError(...)` (từ `lop_co_so.py`), không để lọt `ValueError`/`KeyError` thô.
2. **Đọc cấu hình (§5.7):** Luôn gọi `load_config()` từ `cau_hinh.py` — **không** viết cứng đường dẫn, tên cột, mốc ngày, ngưỡng phiên hay tên sàn trong file `.py`.
3. **Kiểm tra bảng (§5.5):** Dùng `validate_columns(df, required_cols, source_name)` để bắt lỗi thiếu cột và bảng rỗng.
4. **Ghi nhật ký làm sạch:** Dùng `CleaningLog` (`record_step` và `record_defect` với đúng 4 khóa `gia_tri_thieu`, `ban_ghi_trung`, `kieu_sai`, `danh_muc_chuan_hoa`). Đọc lại qua `.steps` và `.stats` (trả về bản sao, không sửa trực tiếp).

### 2.2. Thống nhất quy ước viết mã (§5.6 — cực kỳ quan trọng)
- **Ngôn ngữ định danh:** 3 tệp đầu đã dùng **tiếng Anh chuẩn (`formal English`)** cho tên lớp (`CapWords`), tên hàm/phương thức/biến (`snake_case`, **không đặt dấu `_` ở đầu tên hàm/phương thức**), và nội dung docstring. Các phần còn lại cần **thống nhất tiếng Anh chuẩn tương tự** (tránh nửa repo tiếng Anh, nửa repo tiếng Việt).
- **Những tên BẮT BUỘC giữ nguyên tiếng Việt theo đề bài (§4, §5.2, §5.3, §5.4):**
  - Tên tệp: `lam_sach.py`, `phan_tich.py`, `bieu_do.py`, `chay.py`, `tu_dien_du_lieu.md`.
  - 6 hàm công khai & đúng tên tham số trong `src/bien_do_co_phieu/__init__.py`:
    - `nap_du_lieu(duong_dan: str | Path) -> pd.DataFrame`
    - `lam_sach(df: pd.DataFrame) -> pd.DataFrame`
    - `thong_ke_lam_sach(truoc: pd.DataFrame, sau: pd.DataFrame) -> dict[str, int]`
    - `tong_hop(df: pd.DataFrame, theo: list[str]) -> pd.DataFrame`
    - `tra_loi_cau_hoi(df: pd.DataFrame) -> dict[str, object]`
    - `ve_bieu_do(df: pd.DataFrame, thu_muc_ra: str | Path) -> list[Path]`
  - Nhãn mục docstring: `Tham so:`, `Tra ve:`, `Ngoai le:` (khuôn bắt buộc §5.6).
  - Tham số CLI của `chay.py` (`--giai-doan`, `--cau-hinh`) và các khóa của `tom_tat.json`.
- **PEP 8 & Độ dài:** Code **≤ 79 ký tự/dòng**, docstring **≤ 72 ký tự/dòng**, mọi phương thức nên ngắn gọn (≤ 20 dòng lệnh), có **type hints** đầy đủ, không để `print()` dò lỗi hay mã chết.

---

## 3. Đầu việc chi tiết cho các thành viên còn lại

### Nguyễn Phi Hùng (`phihung1992006-code` · Branch `phi-hung/cleaning`): `lam_sach.py` + `tu_dien_du_lieu.md` + `tests/test_lam_sach.py`
- **Đóng góp chung:** Mở PR bổ sung quy tắc kiểm tra/helper cho phần làm sạch vào `lop_co_so.py` hoặc `cau_hinh.py` (không làm gãy giao diện cũ).
- **Đầu vào từ `nap_du_lieu('data/raw')`:**
  - DataFrame gồm cột `nguon` (`'gia'`, `'mendeley'`, `'api'`) và các cột đã ánh xạ từ `cau_hinh.yaml`.
  - `df.attrs` có sẵn `so_dong_tho`, `gia_tho_trung`, `sai_kieu_ngoai_ky`, `thieu_ngoai_ky` từ `ZipPriceSource`. Nhớ cộng các giá trị này vào `CleaningLog` khi xử lý nhánh `'gia'`.
- **Thiết kế lớp đề xuất:**
  - `CatalogRules` (chứa `@staticmethod` chuẩn hóa Unicode NFC, khoảng trắng, viết hoa `ticker` và `market`).
  - `DataCleaner` (quan hệ chứa nhận `CatalogRules` qua `__init__`).
- **Quy tắc xử lý bắt buộc (đạt 100% Tiêu chí 3):**
  1. **Không sửa `df` truyền vào**; gọi `lam_sach(df)` 2 lần trên cùng `df` phải ra 2 kết quả bằng nhau. **Không ghi tệp** trong `lam_sach` và `thong_ke_lam_sach`.
  2. Giữ nguyên trạng thái thiếu ở `sector` (không điền bừa thành ngoài ngành), ghi nhận số lượng thiếu vào `gia_tri_thieu`.
  3. Ghép trái `many_to_one`: `gia → mendeley → api` theo `ticker`, kiểm tra số dòng không đổi trước khi lọc; thống kê các mã không khớp vào bảng đối soát (`b5_khoa_khong_khop.csv`).
  4. Lọc các mã có mặt ở cả 2 danh mục, cùng nhãn sàn sau chuẩn hóa (`HOSE`, `HNX`, `UPCOM`), đủ phân ngành ở cả 2 nguồn và thuộc ngành tài chính ở ít nhất 1 nguồn (`group` = `'ca_hai'` hoặc `'chi_mot'`, `subgroup` = `'ca_hai' | 'chi_mendeley' | 'chi_hugging_face'`).
  5. Loại bản sao (`trung`), `volume == 0`, `volume` âm/không hợp lệ, và kiểm tra quan hệ OHLC (`open, high, low, close > 0`, `high >= max(open, low, close)`, `low <= min(open, high, close)`). Lưu các dòng bị loại + lý do (`b6_phien_bi_loai.csv`).
  6. Tính `range_pct = 100 * (high - low) / open`.
- **Đầu ra kỳ vọng trên dữ liệu thật:** `52.075` dòng sạch, `147` mã; `thong_ke_lam_sach` trả đủ 4 khóa nguyên (`gia_tri_thieu`, `ban_ghi_trung`, `kieu_sai`, `danh_muc_chuan_hoa`).
- **Kiểm thử (`tests/test_lam_sach.py`):** Phủ trường hợp thường, **3 ca biên** (`rỗng`, `thiếu cột`, `toàn thiếu`), và **1 kiểm thử bất biến** (tự tạo mẫu nhỏ tính tay 4 số đếm của `thong_ke_lam_sach`).
- **Từ điển dữ liệu (`tai_lieu/tu_dien_du_lieu.md`):** Mô tả đầy đủ từng cột của bảng sạch (`ticker`, `date`, `open`, `high`, `low`, `close`, `volume`, `market`, `group`, `subgroup`, `range_pct`), kiểu dữ liệu, đơn vị (`VND`, `%`, `cổ phiếu`), và miền giá trị hợp lệ.

---

### Tô Quang Nhật (`Celebi-116` · Branch `nhat/analysis-charts`) & Phương Thảo (`pthaooooone` · Branch `thao/charts-analysis`): Làm xen kẽ `phan_tich.py` + `bieu_do.py` + tích hợp
- **Phần phân tích (`phan_tich.py` — `RangeAnalyzer`):**
  - **Nhật phụ trách chính:** Tổng hợp hai cấp (`tong_hop(df, theo)`), tính `chenh_dpt = ca_hai - chi_mot` và `tra_loi_cau_hoi(df)` (kết quả chuẩn: `UPCoM −3,095 đpt`, `HOSE −0,867 đpt`, `HNX −0,122 đpt`), độ nhạy `gop_phien` và `nguong_phien` (`20`, `60`), và viết `tests/test_phan_tich.py` (test số tính tay + 3 ca biên).
  - **Thảo bổ sung:** Phân tích theo quý (`theo_quy`: `2021Q3`–`2022Q4`) và kiểm tra bỏ từng mã (`bo_tung_ma` / `leave-one-out` tại sàn chênh lớn nhất).
  - **Quy tắc:** `tong_hop` và `tra_loi_cau_hoi` không ghi tệp, không viết cứng ngưỡng; kiểm tra cột/giá trị thiếu bằng `validate_columns` và ném `ProjectError`.
- **Phần biểu đồ (`bieu_do.py` — `ChartRenderer` + `ve_bieu_do(df, thu_muc_ra)`):**
  - **Nhật vẽ:** Biểu đồ mức biên độ theo sàn (`h1`) và biểu đồ độ nhạy trọng số (`h2`).
  - **Thảo vẽ:** Biểu đồ phân bố theo mã tại sàn chênh nhất (`h3`), biểu đồ chênh lệch theo quý (`h4` từ `b8`), và viết `tests/test_bieu_do.py` (tạo PNG vào `tmp_path`, kiểm file > 0 byte, kiểm ca biên bảng rỗng).
  - **Quy tắc chung:** Chỉ `ve_bieu_do` được ghi tệp và chỉ ghi vào `thu_muc_ra`; lưu PNG **≥ 150 dpi**, **không `plt.show()`**; đủ tiêu đề, nhãn trục, đơn vị, chú giải, trục không cắt gây hiểu nhầm.
- **Đóng góp 2 tệp dùng chung (`lop_co_so.py`, `cau_hinh.py`):** Cả Nhật và Thảo mở PR bổ sung kiểm tra cấu hình hoặc helper dùng chung cho phần phân tích/biểu đồ.
- **Tích hợp & tài liệu nộp (Nhật viết `tai_lieu/BAO_CAO.pdf`; Thảo phụ trách `chay.py`, `__init__.py`, `README.md`, `requirements.txt`, `tai_lieu/SLIDE.pdf`):**
  - `src/bien_do_co_phieu/__init__.py`: Xuất đủ **6 hàm công khai** đúng tên, tham số, kiểu trả về theo §5.2 (`nap_du_lieu`, `lam_sach`, `thong_ke_lam_sach`, `tong_hop`, `tra_loi_cau_hoi`, `ve_bieu_do`).
  - `chay.py`: `argparse` nhận `--giai-doan {nap,lam-sach,phan-tich,bieu-do,tat-ca}` và `--cau-hinh`; in `[xong] <giai-doan>`, ghi `logging` vào `ket_qua/nhat_ky.log`; lỗi thì in ngắn gọn và thoát mã khác 0 (không traceback); xuất `data/interim/`, `data/processed/phien_sach.csv`, `ket_qua/bang/b1..b9.csv`, `ket_qua/hinh/*.png`, `ket_qua/tom_tat.json` UTF-8 đủ khóa §5.4.
  - `README.md`: Đúng **8 tiêu đề cấp hai** đúng chữ, đúng thứ tự theo §6.1 (`Cau hoi phan tich`, `Nguon du lieu`, `Cach chay`, `Cau truc thu muc`, `Danh sach lop`, `Quyet dinh lam sach du lieu`, `Ket qua chinh`, `Moi truong`).
  - `PHAN_CONG.md`, `.gitignore`, `requirements.txt`, `tai_lieu/BAO_CAO.pdf` (8–12 trang), `tai_lieu/SLIDE.pdf` (10–12 trang): mọi con số khớp 100% với `ket_qua/tom_tat.json`.

---

## 4. Quy trình kiểm tra trước khi nộp (tại thư mục gốc repo)

```powershell
cd vn-finance-stock-range-analysis

# 1. Chạy toàn bộ test (phải đạt >= 12 hàm, 0 lỗi, chạy offline không cần data/)
.\.venv\Scripts\python.exe -m pytest -q

# 2. Xóa thư mục sinh tự động rồi chạy lại toàn bộ bằng 1 lệnh (kiểm tra tái lập)
Remove-Item -Recurse -Force data\interim, data\processed, ket_qua -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe chay.py --giai-doan tat-ca --cau-hinh cau_hinh.yaml

# 3. Kiểm tra lại dữ liệu gốc data/raw/ không bị thay đổi bất kỳ byte nào
Get-FileHash "data\raw\vietnam-stock-market-ohlc-price-data.zip" -Algorithm SHA256
```

### Quy ước Git bắt buộc (§5.8)
- Mỗi thành viên có **từ 10 commit trở lên**, rải đều, thông điệp nói rõ việc đã làm (ví dụ: `Add DataCleaner and unit tests for OHLC range validation`), làm trên nhánh rồi merge về nhánh chính.
- Không commit `.venv/`, `data/`, `ket_qua/`, `__pycache__/`.
- Mỗi người phải nắm chắc từng dòng phần mình đứng tên để bảo vệ **vấn đáp cá nhân (15%, có quyền phủ quyết)**.
