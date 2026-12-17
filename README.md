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

Hai danh mục ghép với giá theo mã (`ticker` và `Code`). Nhóm đối chiếu các trang API với `data/external/vietnam.csv`. Bản CSV này kiểm tra nội dung cùng nguồn. Xem đường dẫn, dung lượng và SHA-256 tại [tep_nguon][manifest].

Nguồn gốc gồm [Kaggle v2](https://www.kaggle.com/api/v1/datasets/download/vuthinh/vietnam-stock-market-ohlc-price-data?datasetVersionNumber=2), [Mendeley v1](https://data.mendeley.com/datasets/44dcrr4xj9/1) và [Hugging Face](https://huggingface.co/datasets/kjhq/Vietnam-Stock-Symbols-and-Metadata/resolve/eb67067649b033e43e9ebd14ae3233a828fb2fb0/vietnam.csv).

## Cach chay

Trên Windows, dùng Git, Git LFS và Python 3.12. Dùng tài khoản GitHub có quyền đọc kho riêng tư.

```powershell
git lfs install
git clone https://github.com/hdmathacp2006/vn-finance-stock-range-analysis.git
cd vn-finance-stock-range-analysis
git lfs pull
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe chay.py --giai-doan tat-ca
```

Git lấy 16 tệp nhỏ cùng mã nguồn. Git LFS tải ZIP giá theo đúng phiên bản đã commit vào `data/raw/`. Tải lần đầu và cài thư viện cần mạng. Khi đã có tệp và môi trường, lệnh `tat-ca` chạy được offline.

`nap.py` đọc dữ liệu từ máy, xác minh kích thước và SHA-256 của cả 17 tệp theo [cấu hình][manifest], rồi đối chiếu các trang API với CSV. Nếu ZIP giá vẫn chỉ là con trỏ Git LFS, chạy lại `git lfs pull`. Giảng viên cho phép đưa bộ dữ liệu gốc vào commit. Thư mục sinh kết quả và môi trường ảo vẫn được bỏ qua.

Để chạy riêng, thay `tat-ca` bằng `nap`, `lam-sach`, `phan-tich` hoặc `bieu-do`.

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
|   |-- bang/            # 15 bảng CSV mô tả/đối chiếu (18 khi bật học máy)
|   |-- hinh/            # 3 biểu đồ PNG (4 khi bật học máy)
|   `-- tom_tat.json, nhat_ky.log
`-- tai_lieu/            # Báo cáo, slide và từ điển dữ liệu
```

Bản clone có 17 tệp đầu vào sau khi Git LFS tải ZIP giá. Lệnh chạy toàn bộ tạo lại bảng trung gian, bảng sạch và kết quả.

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
| `ExplanatoryModeler` | `src/bien_do_co_phieu/phan_tich_hoc_may.py` | Thực hiện hồi quy kiểm soát OLS/Ridge và phân loại ưu tiên rà soát bằng Logistic Regression. |
| `ChartRenderer` | `src/bien_do_co_phieu/bieu_do.py` | Vẽ ba biểu đồ đối chiếu danh mục; biểu đồ hồi quy là tùy chọn. |
| `PipelineRunner` | `chay.py` | Điều phối bốn giai đoạn, ghi nhật ký và xuất JSON. |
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

Biên độ phiên bằng `100 × (high − low) / open`. Lấy trung vị của từng mã qua các phiên hợp lệ, rồi lấy trung vị giữa các mã mà mỗi danh mục xếp vào tài chính. Mỗi mã góp một giá trị trong mỗi danh mục mà nó thuộc. Mẫu có 52.075 phiên của 147 mã sau lọc. HOSE là Ho Chi Minh Stock Exchange, HNX là Hanoi Stock Exchange, UPCoM là Unlisted Public Company Market.

| Sàn | Mendeley Data | Hugging Face | Mã chung | Chênh (điểm phần trăm) |
|---|---:|---:|---:|---:|
| HOSE | 3,4617% (35 mã) | 3,9943% (83 mã) | 34 | −0,5327 |
| HNX | 4,9645% (17 mã) | 4,9645% (37 mã) | 16 | 0,0000 |
| UPCoM | 3,6732% (10 mã) | 4,1222% (24 mã) | 9 | −0,4490 |

Chênh lệch bằng Mendeley Data trừ danh mục đăng trên Hugging Face, tính trước khi làm tròn. Xem `ket_qua/bang/so_sanh_danh_muc.csv`.

**Quyết định rà soát.** Bắt đầu từ 63/85 mã chỉ Hugging Face xếp vào tài chính nhưng mang một trong hai nhãn bất động sản theo Mendeley Data. Đối chiếu báo cáo thường niên và cơ cấu doanh thu trước khi chốt nhãn. `ma_can_ra_soat.csv` ghi cả hai nhãn của 88 mã bất đồng. Khi tạm để riêng 63 mã, kết quả theo Hugging Face trên HOSE giảm từ 3,99% xuống 3,83%, trên HNX tăng từ 4,96% lên 5,06% và trên UPCoM tăng từ 4,12% lên 4,49%. Bảng `do_nhay_danh_muc.csv` ghi cỡ mẫu trước/sau.

**Kiểm độ nhạy trực tiếp hai danh mục.** B13 so sánh cách tính theo mã, gộp phiên và ngưỡng 20/60 phiên; HOSE giữ khoảng cách tuyệt đối lớn nhất ở bốn kịch bản. B14 theo quý cho thấy HOSE âm cả sáu quý; UPCoM đổi dấu từ 2022Q2. B15 bỏ từng mã: cả 84/84 lần trên HOSE và 25/25 lần trên UPCoM vẫn có hiệu âm. Không dùng B2/B4/B8/B9 (nhóm Cả hai — Chỉ một) thay cho so sánh danh mục; đó là phép bổ trợ.

**Phần mở rộng tùy chọn.** Mặc định `bat_hoc_may: false` để phần chính tập trung thống kê mô tả. Nếu muốn khảo sát thêm, sửa thành `true` trong YAML rồi chạy lại `phan-tich` và `bieu-do`; khi đủ điều kiện mô hình sẽ sinh B10–B12 và H4. Kết quả ML không phải bằng chứng nhãn đúng/sai, không phải dự báo giá.

**Kiểm tính nhất quán.** Metadata trung gian gắn mẫu sạch với manifest, quy tắc và SHA-256; đầu ra phân tích và biểu đồ được xác minh theo cấu hình và hash từng tệp trước khi đưa vào JSON. Chạy lại giai đoạn trước sẽ vô hiệu hóa đầu ra phụ thuộc cũ. Với bảng sạch còn hợp lệ, đổi riêng tham số độ nhạy hoặc ML chỉ cần chạy lại phân tích rồi vẽ.

**Giới hạn.** Hai danh mục được ghi nhận ở hai thời điểm khác nhau. Kết quả mô tả biên độ giá trong phiên của các mã ghép được, cùng nhãn sàn và đủ dữ liệu. Phép tạm để riêng dùng để kiểm độ nhạy, chưa xác nhận danh mục nào đúng hoặc dự báo sinh lời.

## Moi truong

Kiểm tra trên Windows 11 với Python 3.12.5. Dùng XeLaTeX (hoặc LuaLaTeX) trong `tai_lieu/` để biên dịch hai lần `BAO_CAO.tex` và `SLIDE.tex` sau khi chạy pipeline. Nếu có thêm `background.png`, báo cáo tự sử dụng ảnh nền mờ; thiếu ảnh nền không làm lỗi biên dịch. Phiên bản NumPy, pandas, Matplotlib, scikit-learn, PyYAML và pytest được ghim trong [requirements.txt](requirements.txt).

[manifest]: cau_hinh.yaml
