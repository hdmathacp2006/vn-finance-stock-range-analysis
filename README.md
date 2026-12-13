# So sanh bien do gia trong phien cua co phieu nganh tai chinh Viet Nam theo hai danh muc phan nganh (07/2021-12/2022)

## Cau hoi phan tich

Tu thang 7/2021 den het thang 12/2022, trong mau co phieu Viet Nam co mat o ca hai danh muc va co cung nhan thi truong sau chuan hoa, bien do gia trong phien dien hinh cua nhom duoc ca hai danh muc xep vao tai chinh chenh bao nhieu diem phan tram so voi nhom chi duoc mot danh muc xep vao tai chinh, va chenh lech tuyet doi lon nhat o HOSE, HNX hay UPCoM?

## Nguon du lieu

Chuong trinh ket hop ba nguon du lieu doc lap va doi chieu cheo theo khoa `ticker`:

1. **Du lieu gia OHLCV theo ngay (Kaggle):** `data/raw/vietnam-stock-market-ohlc-price-data.zip` (chua cac tep CSV theo tung ma trong `OHLC_data_all_time/`).
2. **Danh muc co phieu lich su (Mendeley):** `data/raw/Company_list.csv` (ma co phieu, ten cong ty, nganh theo chuan lich su, san giao dich).
3. **Danh muc phan nganh REST API (Hugging Face):** `data/raw/hf_pages/page-0000.json` den `page-1300.json` (du lieu phan trang gom 100 dong/trang, doi chieu khop tung o voi `data/external/vietnam.csv`).

Giay phep theo cong bo cua tung nguon: Kaggle v2 Apache 2.0, Mendeley CC BY 4.0 va Hugging Face CC0 1.0. Xem chi tiet duong dan tai va ma bam SHA-256 trong [hướng dẫn lấy dữ liệu][manifest].

## Cach chay

```powershell
# 1. Tao va kich hoat moi truong ao
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Cai dat phu thuoc da ghim phien ban
python -m pip install -r requirements.txt

# 3. Chay toan bo kiem thu don vi va ca bien (offline, khong can data/)
python -m pytest -q

```

**Một lệnh cho cả ZIP nộp bài và bản clone GitHub**

```powershell
python chay.py --giai-doan tat-ca
```

Toàn bộ cấu hình nằm trong [cau_hinh.yaml](cau_hinh.yaml). Lệnh trên tương đương với việc thêm `--cau-hinh cau_hinh.yaml`. Chỉ bước nạp chọn nguồn theo `nguon_du_lieu.che_do`.

| Chế độ | Hành vi |
|---|---|
| `auto` (mặc định) | Kiểm tra những tệp có sẵn trước. Đủ 17 tệp thì chạy offline. Nếu thiếu, chỉ tải các tệp thiếu. |
| `local` | Chỉ đọc tệp có sẵn, báo lỗi nếu thiếu. |
| `drive` | Đọc toàn bộ 17 tệp từ Drive, bỏ qua bản cục bộ. |

Danh sách gồm ZIP giá, danh mục Mendeley, 14 trang JSON và CSV kiểm tra chéo. Mỗi tệp phải khớp kích thước và SHA-256 trong [danh sách nguồn][manifest]. Nếu tệp cục bộ sai mã băm ở chế độ auto hoặc local, chương trình dừng, không sửa hoặc tải đè. Xem số tệp theo nguồn trong `ket_qua/nhat_ky.log`.

Khi cần Drive, `drive.thu_muc: null` dùng ID tệp của [bản sao dữ liệu gốc](https://drive.google.com/drive/folders/1zf6FqsrusHPczAn9qTXy2351moCfPVEY) trong YAML. Có thể đặt đường dẫn tương đối đến thư mục đồng bộ chứa `raw` và `external`. Chương trình kiểm tra dữ liệu trong vùng tạm rồi dọn vùng này sau khi nạp. Tệp thiếu sẽ được tải lại trong lần chạy sau. Việc tải cần mạng và thời gian phụ thuộc đường truyền. Khi chấm, giải nén ZIP đủ nguồn để chạy offline theo đề §4.1 và §5.3.

**Luồng chung** sau khi chọn nguồn là nạp và đối chiếu → làm sạch → phân tích → vẽ. Kiểm tra bốn dòng `[xong]`, mã thoát 0 và `ket_qua/tom_tat.json`. Các bảng, hình và đối soát lần lượt ở `ket_qua/bang`, `ket_qua/hinh` và `ket_qua/doi_chieu`. Khi cần chia sẻ dữ liệu sạch, xem lệnh xuất gói bên dưới.

**Chuẩn bị dữ liệu ngoại tuyến từ bản clone đầy đủ**. Nếu cần giữ bản thô để chạy lại khi không có mạng, dùng [ZIP giá từ Drive](https://drive.google.com/drive/folders/1DU0OGzdOiKPL4XDhHEfCOs65lF8yl2wr) trên một bản clone chưa có thư mục data. Công cụ riêng lấy 16 tệp còn lại từ lịch sử Git và kiểm tra mã băm trước khi bàn giao cho lệnh trên.

```powershell
python -m cong_cu.chuan_bi "$HOME/Downloads/vietnam-stock-market-ohlc-price-data.zip"
```

`phan_tich.dinh_dang_ngay` mô tả ngày trong tệp giá nguồn. Bảng sạch xuất ngày
dưới dạng ISO để các bước phân tích và vẽ cùng đọc được khi đổi định dạng nguồn.

Co the chay tung giai doan rieng le qua `--giai-doan` voi cac gia tri `nap`, `lam-sach`, `phan-tich`, `bieu-do`, hoac `tat-ca`.

**Chia sẻ nội bộ qua Drive** sau khi chạy đầy đủ. Chọn tên gói mới mỗi lần phát hành. Có thể thay đường dẫn ZIP bằng đường dẫn thư mục Drive đã đồng bộ. Nếu dùng trình duyệt, tải gói lên Drive và gửi riêng SHA-256 cho người nhận.

```powershell
python -m cong_cu.goi_sach xuat ../phien-v2.zip
```

Người nhận đặt ZIP cạnh thư mục repo, chạy từ gốc repo sau khi kích hoạt venv. Nhập mã do người tạo gửi. Thư mục đích phải mới. Gói chỉ gồm dữ liệu sạch, hai tệp thông tin, B5, B6 và manifest. Chạy lệnh từ thư mục riêng để không trộn kết quả.

```powershell
$sha = Read-Host "SHA-256"
python -m cong_cu.goi_sach nhan ../phien-v2.zip $sha ../phan-tich-v2
if ($LASTEXITCODE -ne 0) { throw "Goi khong hop le" }
$cli = (Resolve-Path chay.py).Path
Push-Location ../phan-tich-v2
try {
    python $cli --giai-doan phan-tich
    if ($LASTEXITCODE -ne 0) { throw "Phan tich that bai" }
    python $cli --giai-doan bieu-do
} finally { Pop-Location }
```

## Cau truc thu muc

```text
vn-finance-stock-range-analysis/
|-- README.md
|-- PHAN_CONG.md
|-- DUONG_DAN_KHO.txt
|-- requirements.txt
|-- cau_hinh.yaml
|-- chay.py
|-- .gitignore
|-- data/
|   |-- raw/                  # Du lieu goc, chi doc
|   |-- external/             # Bang doi chieu API vietnam.csv
|   |-- interim/              # Du lieu trung gian sinh ra tu ma
|   `-- processed/            # Du lieu sach phien_sach.csv
|-- cong_cu/                  # Chuẩn bị dữ liệu và chuyển gói sạch
|-- notebooks/
|   `-- 1.0-khao-sat-ban-dau.ipynb
|-- src/
|   `-- bien_do_co_phieu/
|       |-- __init__.py       # Xuat du 6 ham giao dien cong khai
|       |-- cau_hinh.py       # Doc va kiem tra cau_hinh.yaml
|       |-- lop_co_so.py      # Lop truu tuong, ngoai le, kiem toan, helper chung
|       |-- nap.py            # Cac lop doc ZIP, CSV, REST API
|       |-- nguon_drive.py    # Chọn nguồn local hoặc Drive theo cấu hình
|       |-- dau_van_tay.py    # SHA-256 của tệp và cấu hình
|       |-- doi_chieu.py      # Đối chiếu số liệu báo cáo
|       |-- bo_tro_lam_sach.py # Hàm hỗ trợ làm sạch
|       |-- lam_sach.py       # Lam sach va hop nhat 3 nguon
|       |-- phan_tich.py      # Thong ke mo ta hai cap, do nhay, theo quy, LOO
|       |-- phan_tich_hoc_may.py # Hoi quy OLS/Ridge kiem soat nhieu va phan loai ML
|       |-- bieu_do.py        # Ve 5 bieu do PNG do phan giai >= 150 dpi
|       `-- bo_tro_chay.py    # Ham bo tro CLI, xuat CSV va tom_tat.json
|-- tests/
|   |-- conftest.py
|   |-- du_lieu_mau/
|   |-- test_nap.py
|   |-- test_lam_sach.py
|   |-- test_phan_tich.py
|   `-- test_bieu_do.py
|-- ket_qua/
|   |-- hinh/                 # Cac bieu do PNG (h1..h5)
|   |-- bang/                 # Cac bang thong ke CSV (b1..b11)
|   |-- tom_tat.json          # Tep tong hop ket qua chay
|   `-- nhat_ky.log           # Nhat ky chay tung giai doan
`-- tai_lieu/
    |-- BAO_CAO.pdf
    |-- SLIDE.pdf
    `-- tu_dien_du_lieu.md
```

## Danh sach lop

| Ten lop | Tep chua | Trach nhiem |
|---|---|---|
| `ProjectError` | `src/bien_do_co_phieu/lop_co_so.py` | Ngoai le rieng cua du an cho loi cau hinh, du lieu va phan tich. |
| `DataSource` | `src/bien_do_co_phieu/lop_co_so.py` | Lop truu tuong dinh nghia giao dien doc du lieu tho `read`. |
| `CleaningLog` | `src/bien_do_co_phieu/lop_co_so.py` | Ghi nhan so dong qua tung moc va 4 bo dem khuyet tat. |
| `ZipPriceSource` | `src/bien_do_co_phieu/nap.py` | Doc cac tep CSV gia OHLCV trong kho ZIP va loc khung ngay. |
| `CatalogCsvSource` | `src/bien_do_co_phieu/nap.py` | Doc va chuan hoa ten cot cho danh muc lich su Mendeley CSV. |
| `PaginatedApiSource` | `src/bien_do_co_phieu/nap.py` | Kiem tra va tai tao bang danh muc tu cac trang JSON REST API. |
| `DataLoader` | `src/bien_do_co_phieu/nap.py` | Dieu phoi 3 nguon doc du lieu va doi chieu API voi `vietnam.csv`. |
| `CatalogRules` | `src/bien_do_co_phieu/lam_sach.py` | Kiem tra dieu kien cung san, du phan nganh va gan nhan `ca_hai`/`chi_mot`. |
| `LamSachDuLieu` | `src/bien_do_co_phieu/lam_sach.py` | Dieu phoi quy trinh lam sach, chuan hoa, ghep bang va tinh `range_pct`. |
| `RangeAnalyzer` | `src/bien_do_co_phieu/phan_tich.py` | Tinh thong ke mo ta hai cap, do nhay, theo quy va bo tung ma (LOO). |
| `ExplanatoryModeler` | `src/bien_do_co_phieu/phan_tich_hoc_may.py` | Chay sklearn Pipeline hoi quy OLS/Ridge kiem soat nhieu va phan loai LogisticRegression. |
| `ChartRenderer` | `src/bien_do_co_phieu/bieu_do.py` | Tao va xuat cac bieu do PNG do phan giai >= 150 dpi tu ket qua phan tich. |
| `PipelineRunner` | `chay.py` | Dieu phoi 4 giai doan chay CLI, ghi log va xuat `tom_tat.json`. |
| `DriveSnapshot` | `src/bien_do_co_phieu/nguon_drive.py` | Kiểm tra 17 tệp, chuyển đầu vào cho DataLoader. |
| `_DownloadForm` | `src/bien_do_co_phieu/nguon_drive.py` | Đọc biểu mẫu xác nhận tệp lớn của Google Drive. |
| `ReportChecks` | `src/bien_do_co_phieu/doi_chieu.py` | Tái tạo các bảng kiểm tra bổ sung trong ket_qua/doi_chieu theo cấu hình YAML. |
| `CleanPackage` | `cong_cu/goi_sach.py` | Kiểm tra và bàn giao dữ liệu sạch cho người phân tích. |

## Quyet dinh lam sach du lieu

| Khuyết tật trong mẫu | Cách xử lý | Lý do và hệ quả |
|---|---|---|
| 350 ô thiếu nhãn ngành | Giữ dấu thiếu trong danh mục, chỉ xét phiên có đủ hai nhãn ngành sau ghép. | Điền nhãn suy đoán có thể chuyển mã sang nhóm khác. Không coi 350 ô là 350 phiên. |
| 149 dòng giá trùng hoàn toàn, 0 dòng xung đột | Giữ một bản nếu mọi cột giống nhau. Loại cả nhóm nếu cùng khóa nhưng khác giá trị. Khóa bảng giá là ticker và date, khóa mỗi danh mục là ticker. | Bảng giá giảm từ 592.598 xuống 592.449 dòng. Chọn tùy ý một bản xung đột có thể làm thay đổi biên độ. |
| 0 ô sai kiểu | Đếm ô mới bị thiếu sau ép ngày và số. Tách riêng 3.555 phiên có giá hoặc khối lượng không hợp lệ sau lọc ngành. | Giá trị đọc được thành số vẫn có thể sai quan hệ OHLC hoặc có khối lượng không dương. |
| 2.273 ô cần chuẩn hóa | Chuẩn hóa NFC và khoảng trắng, viết hoa mã và sàn. | Tránh mất khóa vì cách viết khác nhau. |

Hai phép ghép trái theo `ticker` dùng `validate="many_to_one"`, giữ nguyên 592.449 phiên. B5 đếm 365 mã thiếu ít nhất một danh mục. B6 ghi lý do loại 540.374 phiên sau ghép, còn 52.075 phiên của 147 mã. Thiếu bảng giá thì không tính được biên độ. Thiếu Mendeley hoặc Hugging Face thì không thể phân biệt nhóm được cả hai danh mục xếp vào tài chính với nhóm chỉ có một nguồn xếp như vậy.

## Ket qua chinh

Sau khi dat du lieu gia tho tu Kaggle vao `data/raw/` va chay `python chay.py --giai-doan tat-ca`, toan bo ket qua dinh luong duoc xuat tu dong vao `ket_qua/tom_tat.json`, `ket_qua/bang/b1..b11.csv` va 5 bieu do trong `ket_qua/hinh/`:

- **Mo ta hai cap (`52.075` phien sach, `147` ma):** Chenh lech trung vi theo san (`ca_hai - chi_mot`): **UPCoM `-3,0953` dpt** (`3,6342%` so voi `6,7294%`, chenh tuyet doi lon nhat `3,0953` dpt), **HOSE `-0,8672` dpt** (`3,3868%` so voi `4,2540%`), **HNX `-0,1222` dpt** (`4,9288%` so voi `5,0510%`).
- **Do nhay theo quy & bo tung ma (`b8`, `b9`):** Tai UPCoM, chenh lech am keo dai tu `2021Q3` den `2022Q3` (`-1,6496`; `-3,5253`; `-2,3866`; `-0,1363`; `-1,3014` dpt) va doi dau sang `+2,2139` dpt o `2022Q4`. Khi bo lan luot tung ma trong `25` ma UPCoM, ca `25/25` lan deu giu dau am (`-3,4247` den `-2,7658` dpt).
- **Hoi quy kiem soat nhieu & Phan loai ML (`b10`, `b11`, `h5`):** Tai UPCoM, uoc luong chenh lech giam tu `-2,3909` dpt (OLS chua kiem soat) xuong `-1,0755` dpt (OLS co kiem soat `log_so_phien`, `log_volume`, `log_close`) va `-0,8177` dpt voi Ridge (`alpha = 1,0`; `R2 CV = 0,3651` so voi OLS `0,3436`), trong do `log_close` tuong quan am voi bien do (`r = -0,6492`). Mo hinh `LogisticRegression` (Stratified 5-Fold tren `147` ma) dat `ROC-AUC = 0,6399` (`balanced_accuracy = 0,5698`).

### Diễn giải và giới hạn

- Kết quả toàn kỳ ở UPCoM nhạy với đơn vị tính. Khi gộp trực tiếp theo phiên, chênh lệch chỉ còn −0,7044 điểm phần trăm. Cách tính theo mã cho mỗi mã trọng số ngang nhau.
- So sánh theo quý cho thấy dấu chênh lệch có thể đổi theo thời gian. Bỏ từng mã giúp đánh giá ảnh hưởng của từng mã trong mẫu, còn khác biệt thành phần của cả nhóm vẫn có thể ảnh hưởng kết quả.
- Danh mục Mendeley công bố tháng 4/2021 và bản Hugging Face được chốt tháng 9/2025. Đây là so sánh theo hai bản danh mục trên mẫu phiên 2021–2022. Kết quả giới hạn ở các mã khớp hai danh mục, cùng nhãn sàn và đủ thông tin ngành.
- Biên độ trong phiên đo (cao nhất − thấp nhất) / mở cửa. Số liệu mô tả và hồi quy bổ sung cho thấy mối liên hệ trong mẫu. Nhóm chưa kiểm chứng quan hệ nhân quả hay hiệu quả của một chiến lược giao dịch.

*(Con so chi tiet cua lan chay chinh thuc duoc ghi day du trong `ket_qua/tom_tat.json`.)*

## Moi truong

- **He dieu hanh:** Windows 11
- **Phien ban Python:** Python 3.12.5
- **Thu vien chinh:** `numpy`, `pandas`, `matplotlib`, `scikit-learn`, `PyYAML`, `pytest` (ghim phien ban trong `requirements.txt`)

Nhóm dùng trợ lý AI để hỗ trợ tích hợp, kiểm thử, đối chiếu số liệu và cập nhật tài liệu. Thành viên cần tự kiểm tra và giải thích phần đứng tên.

[manifest]: tai_lieu/NGUON_VA_SHA256.md
