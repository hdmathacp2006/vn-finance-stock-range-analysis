# Phân công nhiệm vụ — Đồ án MTH10605

Đề tài: So sánh biên độ giá trong phiên của cổ phiếu ngành tài chính Việt Nam theo hai danh mục phân ngành trên HOSE, HNX và UPCoM (07/2021–12/2022).

## 1. Bảng phân công

| MSSV | Họ tên | Mô-đun và lớp phụ trách | Số commit |
|---|---|---|---:|
| [Điền] | Đặng Phước Hùng (hdmathacp2006) | Cấu hình, lớp cơ sở, nạp dữ liệu và dữ liệu thô: `cau_hinh.yaml`, `lop_co_so.py` (`ProjectError`, `DataSource`, `CleaningLog`), `cau_hinh.py`, `nap.py` (`ZipPriceSource`, `CatalogCsvSource`, `PaginatedApiSource`, `DataLoader`), `tests/test_nap.py` | [Đối chiếu Git] |
| [Điền] | Nguyễn Phi Hùng (`phihung1992006-code`) | Làm sạch dữ liệu: `lam_sach.py`, `tai_lieu/tu_dien_du_lieu.md`, `tests/test_lam_sach.py` | [Đối chiếu Git] |
| [Điền] | Tô Quang Nhật (`Celebi-116`) | Phân tích & biểu đồ (làm xen kẽ): `phan_tich.py` (tổng hợp hai cấp, chênh lệch, `tra_loi_cau_hoi`), `bieu_do.py` (mức biên độ & độ nhạy), `tests/test_phan_tich.py`, `tai_lieu/BAO_CAO.pdf`, đóng góp `cau_hinh.py` & `lop_co_so.py` | [Đối chiếu Git] |
| [Điền] | Phương Thảo (`pthaooooone`) | Biểu đồ, phân tích độ nhạy & tích hợp (làm xen kẽ): `bieu_do.py` (phân bố & theo quý), `phan_tich.py` (theo quý, bỏ từng mã), `chay.py`, `__init__.py`, `README.md`, `requirements.txt`, `tai_lieu/SLIDE.pdf`, `tests/test_bieu_do.py`, đóng góp `cau_hinh.py` & `lop_co_so.py` | [Đối chiếu Git] |

Cột "Số commit" điền lúc nộp bài bằng lệnh `git shortlog -sn --no-merges`.

## 2. Mảng việc, branch và đầu ra

| Người | Branch | Bắt đầu từ | Đầu ra cần nộp |
|---|---|---|---|
| Đặng Phước Hùng | `hung/ingestion` | `main` | Đã xong: nạp đủ 3 nguồn (`597.081` dòng), `9/9` test nạp đạt |
| Nguyễn Phi Hùng | `phi-hung/cleaning` | `main` | `lam_sach(df)` ra `52.075` dòng sạch, `147` mã; `thong_ke_lam_sach` đủ 4 khóa; từ điển dữ liệu; test; đóng góp `lop_co_so.py`/`cau_hinh.py` |
| Tô Quang Nhật | `nhat/analysis-charts` | `main` | `tong_hop`, `tra_loi_cau_hoi`, biểu đồ mức & độ nhạy, `test_phan_tich.py`, đóng góp `lop_co_so.py`/`cau_hinh.py` |
| Phương Thảo | `thao/charts-analysis` | `main` | Biểu đồ phân bố & quý, độ nhạy quý/`leave-one-out`, `chay.py`, `__init__.py`, `README.md`, PDF, `test_bieu_do.py`, đóng góp `lop_co_so.py`/`cau_hinh.py` |

Hướng dẫn kỹ thuật chi tiết từng phần: [HUONG_DAN_NHOM.md](HUONG_DAN_NHOM.md).

## 3. Quy tắc commit (bắt buộc với mọi thành viên)

1. **Mỗi người tối thiểu 10 commit** trên phần mình phụ trách, rải đều theo tiến độ, không dồn vào cuối.
2. **Mỗi commit là một thay đổi nhỏ, tự đứng được**: một tệp hoặc một chức năng, chạy `pytest -q` vẫn qua.
3. **Thông điệp commit bằng tiếng Anh, thể mệnh lệnh, ngắn gọn nhưng nói rõ việc gì và vì sao**:
   - Dòng đầu tối đa 72 ký tự, dạng `<type>: <summary>`.
   - `type` gồm: `feat`, `fix`, `test`, `docs`, `refactor`, `chore`.
   - Thêm 1–3 dòng thân giải thích lý do khi cần.
   - Ví dụ tốt: `feat: add DataCleaner to merge catalogs on ticker` kèm thân `Left-join price rows to both catalogs with many_to_one validation so row counts stay unchanged.`
   - Ví dụ không chấp nhận: `update`, `fix bug`, `final`.
4. **Mỗi người làm trên branch riêng**, tạo Pull Request vào `main`, ít nhất một người khác xem qua trước khi merge. Không `push --force` lên `main`.
5. **Phân quyền tệp dùng chung và tệp riêng:**
   - **2 tệp dùng chung (`src/bien_do_co_phieu/cau_hinh.py` và `src/bien_do_co_phieu/lop_co_so.py`):** Mọi thành viên **đều phải / có thể tham gia code** qua Pull Request để bổ sung kiểm tra cấu hình hoặc helper/kiểu dữ liệu dùng chung cho phần của mình, miễn giữ nguyên giao diện hiện có (`ProjectError`, `DataSource`, `CleaningLog`, `validate_columns`, `load_config`) và đảm bảo `pytest -q` qua hết.
   - **Các tệp chuyên biệt khác:** Làm đúng phần mình phụ trách (Nhật & Thảo phối hợp xen kẽ trên `phan_tich.py` và `bieu_do.py` theo branch riêng rồi merge lần lượt qua PR để tránh xung đột). `src/bien_do_co_phieu/__init__.py` cập nhật đủ 6 hàm khi ghép nhóm.
6. **Không commit**: `.venv/`, tệp ZIP giá, `ket_qua/`, `data/interim/`, `data/processed/`, `__pycache__/`.
7. **Giao ước mã nguồn dùng chung**: mọi lỗi chủ động ném `ProjectError`; đọc tham số qua `load_config()`, không viết cứng đường dẫn hay ngưỡng; tên lớp/hàm/biến tiếng Anh `snake_case` / `CapWords`; docstring dùng nhãn `Tham so:` / `Tra ve:` / `Ngoai le:`; code ≤ 79 ký tự, docstring ≤ 72 ký tự.
8. **Mỗi người phải giải thích được từng dòng phần mình đứng tên** khi vấn đáp.

## 4. Gợi ý lộ trình ≥ 10 commit cho từng người

**Nguyễn Phi Hùng (làm sạch):** (1) khung `lam_sach.py` và lớp quy tắc chuẩn hóa; (2) chuẩn hóa Unicode, khoảng trắng, mã và sàn; (3) ghép `many_to_one` ba nguồn; (4) lọc cùng sàn và đủ phân ngành; (5) xác định nhóm `ca_hai`/`chi_mot`; (6) loại bản sao và `volume = 0`; (7) kiểm quan hệ OHLC; (8) tính `range_pct` và `thong_ke_lam_sach`; (9) test thường; (10) test ba ca biên và test bất biến; (11) từ điển dữ liệu.

**Tô Quang Nhật & Phương Thảo (phân tích + biểu đồ xen kẽ + tích hợp):**
- **Nhật (`nhat/analysis-charts`):** (1) khung `phan_tich.py`; (2) trung vị theo mã; (3) trung vị cấp nhóm kèm Q1/Q3; (4) chênh lệch có dấu theo sàn; (5) `tra_loi_cau_hoi`; (6) độ nhạy trọng số & ngưỡng; (7) vẽ biểu đồ mức theo sàn trong `bieu_do.py`; (8) vẽ biểu đồ độ nhạy; (9) bổ sung kiểm tra/helper ở `cau_hinh.py` hoặc `lop_co_so.py`; (10) `tests/test_phan_tich.py` (số tính tay + ca biên); (11) viết `BAO_CAO.pdf`.
- **Thảo (`thao/charts-analysis`):** (1) bổ sung `theo_quy` & `bo_tung_ma` trong `phan_tich.py`; (2) vẽ biểu đồ phân bố theo mã trong `bieu_do.py`; (3) vẽ biểu đồ theo quý; (4) `tests/test_bieu_do.py`; (5) bổ sung kiểm tra/helper ở `cau_hinh.py` hoặc `lop_co_so.py`; (6) `chay.py` giai đoạn nạp & làm sạch; (7) `chay.py` giai đoạn phân tích & biểu đồ; (8) log và `tom_tat.json`; (9) mở rộng `__init__.py`; (10) `README.md` & `requirements.txt`; (11) `SLIDE.pdf`.

**Đặng Phước Hùng (nạp dữ liệu, đã xong):** xem lịch sử commit trên `main`.
