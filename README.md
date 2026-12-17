# Biên độ giá trong phiên của cổ phiếu tài chính Việt Nam theo hai danh mục phân ngành

**Cùng dữ liệu giá, hai danh mục cho kết quả lệch nhiều nhất trên HOSE: 0,5327 điểm phần trăm.** Trong 85 mã chỉ danh mục đăng trên Hugging Face xếp vào tài chính, 63 mã có nhãn bất động sản hoặc phát triển bất động sản trong danh mục đăng trên Mendeley Data.

[Báo cáo](tai_lieu/BAO_CAO.pdf) · [Slide](tai_lieu/SLIDE.pdf) · [Từ điển dữ liệu](tai_lieu/tu_dien_du_lieu.md)

## Cau hoi phan tich

Từ tháng 7/2021 đến hết tháng 12/2022, khi dùng hai danh mục phân ngành để xác định cổ phiếu tài chính, biên độ giá trong phiên điển hình chênh bao nhiêu điểm phần trăm trên từng sàn HOSE, HNX và UPCoM, và nhóm mã bất đồng nào nên được rà soát trước khi công bố kết quả?

## Nguon du lieu

| Nguồn | Quy mô gốc | Vai trò | Giấy phép theo nguồn |
|---|---|---|---|
| Kaggle v2 | 3.821.415 dòng, 7 cột trong 1.612 CSV | Giá và khối lượng từng mã theo ngày | Apache 2.0 |
| Mendeley v1 | 3.161 dòng, 5 cột | Mã, sàn và nhãn ngành tháng 4/2021 | CC BY 4.0 |
| Hugging Face | 1.322 dòng, 4 cột trong 14 trang JSON | Nhãn ngành và sàn tháng 9/2025 | CC0 1.0 |

Hai danh mục ghép với giá theo mã (`ticker` và `Code`). Nhóm đối chiếu các trang API với `data/external/vietnam.csv`. Bản CSV này kiểm tra nội dung cùng nguồn. Xem đường dẫn, dung lượng và SHA-256 tại [drive.manifest][manifest].

Nguồn gốc gồm [Kaggle v2](https://www.kaggle.com/api/v1/datasets/download/vuthinh/vietnam-stock-market-ohlc-price-data?datasetVersionNumber=2), [Mendeley v1](https://data.mendeley.com/datasets/44dcrr4xj9/1) và [Hugging Face](https://huggingface.co/datasets/kjhq/Vietnam-Stock-Symbols-and-Metadata/resolve/eb67067649b033e43e9ebd14ae3233a828fb2fb0/vietnam.csv).

## Cach chay

```powershell
# 1. Tạo và kích hoạt môi trường ảo
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Cài các phiên bản đã ghim
python -m pip install -r requirements.txt

# 3. Chạy kiểm thử ngoại tuyến, không cần data/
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

**Luồng chung** sau khi chọn nguồn là nạp và đối chiếu → làm sạch → phân tích → vẽ. Kiểm tra bốn dòng `[xong]`, mã thoát 0 và `ket_qua/tom_tat.json`. Các bảng chính và bảng đối chiếu nằm trong `ket_qua/bang`, biểu đồ trong `ket_qua/hinh`.

**Chuẩn bị để chạy offline.** Giải nén ZIP nộp bài hoặc sao chép hai thư mục `raw` và `external` từ [bản sao trên Drive](https://drive.google.com/drive/folders/1zf6FqsrusHPczAn9qTXy2351moCfPVEY) vào `data/`. Giữ nguyên tên tệp và cấu trúc [danh sách nguồn][manifest].

`phan_tich.dinh_dang_ngay` mô tả ngày trong tệp giá nguồn. Bảng sạch xuất ngày
dưới dạng ISO để các bước phân tích và vẽ cùng đọc được khi đổi định dạng nguồn.

Để chạy riêng, thay `tat-ca` bằng `nap`, `lam-sach`, `phan-tich` hoặc `bieu-do`. Các bước sau cần đầu ra hợp lệ của bước trước.

## Cau truc thu muc

```text
vn-finance-stock-range-analysis/
|-- chay.py, cau_hinh.yaml, requirements.txt
|-- README.md, PHAN_CONG.md, DUONG_DAN_KHO.txt
|-- data/
|   |-- raw/             # ZIP giá, Company_list.csv và hf_pages/
|   |-- external/        # vietnam.csv dùng để đối chiếu
|   |-- interim/         # Dữ liệu trung gian và thông tin kiểm tra
|   `-- processed/       # phien_sach.csv
|-- notebooks/           # 1.0-khao-sat-ban-dau.ipynb
|-- src/bien_do_co_phieu/
|-- tests/               # Kiểm thử và dữ liệu mẫu
|-- ket_qua/
|   |-- bang/            # 12 bảng CSV
|   |-- hinh/            # 3 biểu đồ PNG
|   `-- tom_tat.json, nhat_ky.log
`-- tai_lieu/            # Báo cáo, slide và từ điển dữ liệu
```

ZIP có sẵn 17 tệp đầu vào và kết quả lần chạy gần nhất. Lệnh chạy toàn bộ tạo lại bảng trung gian, bảng sạch và kết quả. Bản clone GitHub không kèm dữ liệu gốc.

## Danh sach lop

| Tên lớp | Tệp | Trách nhiệm |
|---|---|---|
| `ProjectError` | `src/bien_do_co_phieu/lop_co_so.py` | Báo lỗi cấu hình, dữ liệu hoặc phân tích. |
| `DataSource` | `src/bien_do_co_phieu/lop_co_so.py` | Quy định giao diện đọc dữ liệu cho các lớp con. |
| `CleaningLog` | `src/bien_do_co_phieu/lop_co_so.py` | Ghi số dòng qua từng bước và bốn bộ đếm chất lượng. |
| `ZipPriceSource` | `src/bien_do_co_phieu/doc_nguon.py` | Đọc các CSV trong ZIP giá và lọc theo thời gian. |
| `CatalogCsvSource` | `src/bien_do_co_phieu/doc_nguon.py` | Đọc danh mục Mendeley và chuẩn hóa tên cột. |
| `PaginatedApiSource` | `src/bien_do_co_phieu/doc_nguon.py` | Kiểm tra phân trang và ghép các trang JSON thành một bảng. |
| `DataLoader` | `src/bien_do_co_phieu/nap.py` | Điều phối ba bộ đọc và đối chiếu API với CSV. |
| `CatalogRules` | `src/bien_do_co_phieu/bo_tro_lam_sach.py` | Kiểm tra sàn, nhãn ngành và xác định nhóm. |
| `LamSachDuLieu` | `src/bien_do_co_phieu/lam_sach.py` | Làm sạch, ghép nguồn và tính biên độ từng phiên. |
| `RangeAnalyzer` | `src/bien_do_co_phieu/thong_ke.py` | Tính trung vị hai cấp, kiểm tra theo quý, trọng số và từng mã. |
| `ChartRenderer` | `src/bien_do_co_phieu/bieu_do.py` | Vẽ ba biểu đồ đối chiếu danh mục. |
| `PipelineRunner` | `chay.py` | Điều phối bốn giai đoạn, ghi nhật ký và xuất JSON. |
| `DriveSnapshot` | `src/bien_do_co_phieu/nap.py` | Kiểm tra 17 tệp, chuyển đầu vào cho DataLoader. |
| `DownloadForm` | `src/bien_do_co_phieu/nap.py` | Đọc biểu mẫu xác nhận tệp lớn của Google Drive. |
| `ReportChecks` | `src/bien_do_co_phieu/doi_chieu.py` | So sánh danh mục, lập danh sách rà và tính độ nhạy. |

## Quyet dinh lam sach du lieu

| Khuyết tật trong mẫu | Cách xử lý | Lý do và hệ quả |
|---|---|---|
| 350 ô thiếu nhãn ngành | Giữ dấu thiếu trong danh mục, chỉ xét phiên có đủ hai nhãn ngành sau ghép. | Điền nhãn suy đoán có thể chuyển mã sang nhóm khác. Không coi 350 ô là 350 phiên. |
| 149 dòng giá trùng hoàn toàn, 0 dòng xung đột | Giữ một bản nếu mọi cột giống nhau. Loại cả nhóm nếu cùng khóa nhưng khác giá trị. Khóa bảng giá là ticker và date, khóa mỗi danh mục là ticker. | Bảng giá giảm từ 592.598 xuống 592.449 dòng. Chọn tùy ý một bản xung đột có thể làm thay đổi biên độ. |
| 0 ô sai kiểu | Đếm ô mới bị thiếu sau ép ngày và số. Kiểm giá và khối lượng trước lọc sàn/ngành. 200.831 phiên bị loại tại bước này. | Giá trị đọc được thành số vẫn có thể sai quan hệ OHLC hoặc có khối lượng không dương. |
| 2.273 ô cần chuẩn hóa | Chuẩn hóa NFC và khoảng trắng, viết hoa mã và sàn. | Tránh mất khóa vì cách viết khác nhau. |

Hai phép ghép trái theo `ticker` dùng `validate="many_to_one"`, giữ nguyên 592.449 phiên. B5 đếm 365 mã thiếu ít nhất một danh mục. B6 ghi lý do loại 540.374 phiên sau ghép, còn 52.075 phiên của 147 mã. Thiếu bảng giá thì không tính được biên độ. Thiếu một trong hai danh mục thì không xác định được chênh lệch và mã bất đồng.

## Ket qua chinh

Biên độ phiên bằng \`100 × (high − low) / open\`. Lấy trung vị của từng mã qua các phiên hợp lệ, rồi lấy trung vị giữa các mã mà mỗi danh mục xếp vào tài chính. Mỗi mã góp một giá trị trong mỗi danh mục mà nó thuộc. Mẫu có 52.075 phiên của 147 mã sau lọc. HOSE là Ho Chi Minh Stock Exchange, HNX là Hanoi Stock Exchange, UPCoM là Unlisted Public Company Market.

| Sàn | Mendeley Data | Hugging Face | Mã chung | Chênh (điểm phần trăm) |
|---|---:|---:|---:|---:|
| HOSE | 3,4617% (35 mã) | 3,9943% (83 mã) | 34 | −0,5327 |
| HNX | 4,9645% (17 mã) | 4,9645% (37 mã) | 16 | 0,0000 |
| UPCoM | 3,6732% (10 mã) | 4,1222% (24 mã) | 9 | −0,4490 |

Chênh lệch bằng Mendeley Data trừ danh mục đăng trên Hugging Face, tính trước khi làm tròn. Xem \`ket_qua/bang/so_sanh_danh_muc.csv\`.

**Quyết định rà soát.** Bắt đầu từ 63/85 mã chỉ Hugging Face xếp vào tài chính nhưng mang một trong hai nhãn bất động sản theo Mendeley Data. Đối chiếu báo cáo thường niên và cơ cấu doanh thu trước khi chốt nhãn. \`ma_can_ra_soat.csv\` ghi cả hai nhãn của 88 mã bất đồng. Khi tạm để riêng 63 mã, kết quả theo Hugging Face trên HOSE giảm từ 3,99% xuống 3,83%, trên HNX tăng từ 4,96% lên 5,06% và trên UPCoM tăng từ 4,12% lên 4,49%. Bảng \`do_nhay_danh_muc.csv\` ghi cỡ mẫu trước/sau.

**Giới hạn.** Hai danh mục được ghi nhận ở hai thời điểm khác nhau. Kết quả mô tả biên độ giá trong phiên của các mã ghép được, cùng nhãn sàn và đủ dữ liệu. Phép tạm để riêng dùng để kiểm độ nhạy, chưa xác nhận danh mục nào đúng hoặc dự báo sinh lời.

## Moi truong

Nhóm đã kiểm tra trên Windows 11 với Python 3.12.5. Phiên bản NumPy, pandas, Matplotlib, PyYAML và pytest được ghim trong [requirements.txt](requirements.txt).

[manifest]: cau_hinh.yaml
