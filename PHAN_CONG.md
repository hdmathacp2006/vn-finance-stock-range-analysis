# Phân công nhiệm vụ — Đồ án MTH10605

Đề tài: So sánh biên độ giá trong phiên của cổ phiếu ngành tài chính Việt Nam theo hai danh mục phân ngành trên HOSE, HNX và UPCoM (07/2021–12/2022).

## 1. Bảng phân công

| MSSV | Họ tên | Mô-đun và lớp phụ trách | Số commit |
|---|---|---|---:|
| [Điền] | Đặng Phước Hùng (hdmathacp2006) | Cấu hình, lớp cơ sở, nạp dữ liệu và dữ liệu thô: `cau_hinh.yaml`, `lop_co_so.py` (`ProjectError`, `DataSource`, `CleaningLog`), `cau_hinh.py`, `nap.py` (`ZipPriceSource`, `CatalogCsvSource`, `PaginatedApiSource`, `DataLoader`), `tests/test_nap.py` | [Đối chiếu Git] |
| [Điền] | Nguyễn Phi Hùng | Làm sạch dữ liệu: `lam_sach.py`, `tai_lieu/tu_dien_du_lieu.md`, `tests/test_lam_sach.py` | [Đối chiếu Git] |
| [Điền] | Tô Quang Nhật | Phân tích: `phan_tich.py` (tổng hợp hai cấp, chênh lệch, độ nhạy), `tests/test_phan_tich.py` | [Đối chiếu Git] |
| [Điền] | Phương Thảo | Biểu đồ, điểm vào và tài liệu: `bieu_do.py`, `chay.py`, `__init__.py` (xuất đủ 6 hàm), `README.md`, `requirements.txt`, `tai_lieu/BAO_CAO.pdf`, `tai_lieu/SLIDE.pdf`, `tests/test_bieu_do.py` | [Đối chiếu Git] |

Cột "Số commit" điền lúc nộp bài bằng lệnh `git shortlog -sn --no-merges`.

## 2. Mảng việc, branch và đầu ra

| Người | Branch | Bắt đầu từ | Đầu ra cần nộp |
|---|---|---|---|
| Đặng Phước Hùng | `hung/ingestion` | `main` | Đã xong: nạp đủ 3 nguồn (`597.081` dòng), `9/9` test nạp đạt |
| Nguyễn Phi Hùng | `phi-hung/cleaning` | `main` | `lam_sach(df)` ra `52.075` dòng sạch, `147` mã; `thong_ke_lam_sach` đủ 4 khóa; từ điển dữ liệu; test |
| Tô Quang Nhật | `nhat/analysis` | `main` | `tong_hop`, `tra_loi_cau_hoi`; bảng độ nhạy; test |
| Phương Thảo | `thao/charts-pipeline` | `main` | `chay.py` chạy 4 giai đoạn; PNG; `tom_tat.json`; README; PDF |

Hướng dẫn kỹ thuật chi tiết từng phần: [HUONG_DAN_NHOM.md](HUONG_DAN_NHOM.md).

## 3. Cách bắt đầu (mỗi người làm một lần)

```powershell
git clone <URL-repo-private> vn-finance-stock-range-analysis
cd vn-finance-stock-range-analysis
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
git switch -c <ten-branch-cua-ban>
```

Tệp ZIP giá Kaggle v2 (`171.506.784` byte) không nằm trong Git. Mỗi người tự tải theo `data/raw/CACH_LAY_DU_LIEU.md` và đặt vào `data/raw/vietnam-stock-market-ohlc-price-data.zip`. Không giải nén, không sửa tay các tệp trong `data/raw/`.

## 4. Quy tắc commit (bắt buộc với mọi thành viên)

1. **Mỗi người tối thiểu 10 commit** trên phần mình phụ trách, rải đều theo tiến độ, không dồn vào cuối.
2. **Mỗi commit là một thay đổi nhỏ, tự đứng được**: một tệp hoặc một chức năng, chạy `pytest -q` vẫn qua.
3. **Thông điệp commit bằng tiếng Anh, thể mệnh lệnh, ngắn gọn nhưng nói rõ việc gì và vì sao**:
   - Dòng đầu tối đa 72 ký tự, dạng `<type>: <summary>`.
   - `type` gồm: `feat`, `fix`, `test`, `docs`, `refactor`, `chore`.
   - Thêm 1–3 dòng thân giải thích lý do khi cần.
   - Ví dụ tốt: `feat: add DataCleaner to merge catalogs on ticker` kèm thân `Left-join price rows to both catalogs with many_to_one validation so row counts stay unchanged.`
   - Ví dụ không chấp nhận: `update`, `fix bug`, `final`.
4. **Mỗi người làm trên branch riêng**, tạo Pull Request vào `main`, ít nhất một người khác xem qua trước khi merge. Không `push --force` lên `main`.
5. **Chỉ sửa phần mình phụ trách.** Cần đổi tệp của người khác thì nhắn người đó. `src/bien_do_co_phieu/__init__.py` chỉ do Phương Thảo cập nhật khi ghép nhóm.
6. **Không commit**: `.venv/`, tệp ZIP giá, `ket_qua/`, `data/interim/`, `data/processed/`, `__pycache__/`.
7. **Giao ước mã nguồn dùng chung**: mọi lỗi chủ động ném `ProjectError`; đọc tham số qua `load_config()`, không viết cứng đường dẫn hay ngưỡng; tên lớp/hàm/biến tiếng Anh `snake_case` / `CapWords`; docstring dùng nhãn `Tham so:` / `Tra ve:` / `Ngoai le:`; code ≤ 79 ký tự, docstring ≤ 72 ký tự.
8. **Mỗi người phải giải thích được từng dòng phần mình đứng tên** khi vấn đáp.

## 5. Gợi ý lộ trình ≥ 10 commit cho từng người

**Nguyễn Phi Hùng (làm sạch):** (1) khung `lam_sach.py` và lớp quy tắc chuẩn hóa; (2) chuẩn hóa Unicode, khoảng trắng, mã và sàn; (3) ghép `many_to_one` ba nguồn; (4) lọc cùng sàn và đủ phân ngành; (5) xác định nhóm `ca_hai`/`chi_mot`; (6) loại bản sao và `volume = 0`; (7) kiểm quan hệ OHLC; (8) tính `range_pct` và `thong_ke_lam_sach`; (9) test thường; (10) test ba ca biên và test bất biến; (11) từ điển dữ liệu.

**Tô Quang Nhật (phân tích):** (1) khung `phan_tich.py`; (2) trung vị theo mã; (3) trung vị cấp nhóm kèm Q1/Q3; (4) chênh lệch có dấu theo sàn; (5) `tra_loi_cau_hoi`; (6) độ nhạy trọng số; (7) ngưỡng số phiên; (8) chênh theo quý; (9) bỏ từng mã; (10) test số tính tay; (11) test ca biên.

**Phương Thảo (biểu đồ và điểm vào):** (1) khung `bieu_do.py`; (2) hình mức biên độ theo sàn; (3) hình độ nhạy; (4) hình phân bố theo mã; (5) test biểu đồ; (6) `chay.py` giai đoạn nạp; (7) giai đoạn làm sạch; (8) giai đoạn phân tích và biểu đồ; (9) log và `tom_tat.json`; (10) mở rộng `__init__.py`; (11) README; (12) báo cáo và slide.

**Đặng Phước Hùng (nạp dữ liệu, đã xong):** xem lịch sử commit trên `main`.
