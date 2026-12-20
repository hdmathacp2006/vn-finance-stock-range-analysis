# So sánh biên độ giá trong phiên của cổ phiếu tài chính Việt Nam theo hai danh mục phân ngành

**Trên HOSE, biên độ điển hình của cổ phiếu tài chính chênh 0,5327 điểm phần trăm giữa hai danh mục.** Đây là mức chênh lớn nhất trong ba thị trường được khảo sát.

[Báo cáo](tai_lieu/BAO_CAO.pdf) · [Slide](tai_lieu/SLIDE.pdf) · [Từ điển dữ liệu](tai_lieu/tu_dien_du_lieu.md)

## Cau hoi phan tich

Từ tháng 7/2021 đến hết tháng 12/2022, khi dùng hai danh mục phân ngành để xác định cổ phiếu tài chính, biên độ giá trong phiên điển hình chênh bao nhiêu điểm phần trăm trên từng sàn HOSE, HNX và UPCoM, và nhóm mã bất đồng nào nên được rà soát trước khi công bố kết quả?

## Nguon du lieu

**Quy ước đọc bảng và biểu đồ**

- **HOSE** và **HNX** lần lượt chỉ thị trường cổ phiếu niêm yết tại Sở Giao dịch Chứng khoán Thành phố Hồ Chí Minh và Sở Giao dịch Chứng khoán Hà Nội. **UPCoM** là [thị trường cổ phiếu công ty đại chúng chưa niêm yết do HNX tổ chức](https://hnx.vn/vi-vn/chi-tiet-tin-60004988-0.html).
- **M** là [Vietnam Stock List](https://data.mendeley.com/datasets/44dcrr4xj9/1) của Duc Chung Tran trên Mendeley Data. **HF** là [Vietnam Stock Symbols and Metadata](https://huggingface.co/datasets/kjhq/Vietnam-Stock-Symbols-and-Metadata) do tài khoản kjhq đăng trên Hugging Face. Tên nền tảng trên biểu đồ là cách viết gọn để nhận diện hai danh mục.
- **Chỉ HF** nghĩa là cả hai danh mục đều có thông tin về mã đó, nhưng chỉ danh mục HF xếp mã vào tài chính. Cách đọc tương tự áp dụng cho **chỉ M**.

| Nguồn | Quy mô gốc | Vai trò | Giấy phép theo nguồn |
|---|---|---|---|
| Kaggle v2 | 3.821.415 dòng, 7 cột trong 1.612 CSV | Giá và khối lượng từng mã theo ngày | Apache 2.0 |
| M (v1) | 3.161 dòng, 5 cột | Mã, sàn và nhãn ngành tháng 4/2021 | CC BY 4.0 |
| HF | 1.322 dòng, 4 cột trong 14 trang JSON | Nhãn ngành và sàn tháng 9/2025 | CC0 1.0 |

Hai danh mục ghép với giá theo mã (`ticker` và `Code`). Nhóm đối chiếu các trang API với `data/external/vietnam.csv`. Bản CSV này kiểm tra nội dung cùng nguồn. Xem đường dẫn, dung lượng và SHA-256 tại [tep_nguon][manifest].

Nguồn gốc gồm [Kaggle v2](https://www.kaggle.com/api/v1/datasets/download/vuthinh/vietnam-stock-market-ohlc-price-data?datasetVersionNumber=2), [Mendeley v1](https://data.mendeley.com/datasets/44dcrr4xj9/1) và [Hugging Face](https://huggingface.co/datasets/kjhq/Vietnam-Stock-Symbols-and-Metadata/resolve/eb67067649b033e43e9ebd14ae3233a828fb2fb0/vietnam.csv).

## Cach chay

Với ZIP đã có đủ 17 tệp trong *raw* và *external*, mở PowerShell ở gốc kho rồi bắt đầu từ bước tạo môi trường. Nếu tải từ GitHub trên Windows, dùng Git, Git LFS và Python 3.12. Dùng tài khoản GitHub có quyền đọc kho riêng tư.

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

`nap.py` đọc dữ liệu từ máy, xác minh kích thước và SHA-256 của cả 17 tệp theo [cấu hình][manifest], rồi đối chiếu các trang API với CSV. Nếu ZIP giá vẫn chỉ là con trỏ Git LFS, chạy lại `git lfs pull`. Dữ liệu hiện nằm trong Git và Git LFS. Quy tắc /data/ trong .gitignore chỉ loại tệp mới chưa theo dõi. Thư mục sinh kết quả và môi trường ảo vẫn được bỏ qua.

Mỗi lần chạy toàn bộ khởi tạo lại nhật ký. Để chạy riêng, thay `tat-ca` bằng `nap`, `lam-sach`, `phan-tich` hoặc `bieu-do`.

**Kiểm tra tái lập.** Hai lần chạy offline trên Windows với Python 3.12.5 đều dưới 5 phút và cho cùng 52.075 dòng sạch, 16 bảng CSV và 5 hình PNG. Cả 114 ca kiểm thử (96 hàm) đều đạt trong bản sao không có thư mục data/. SHA-256 của cả 17 tệp đầu vào khớp cấu hình. [Số liệu](ket_qua/tom_tat.json) · [Nhật ký](ket_qua/nhat_ky.log)

Độ phân giải mặc định của hình là 180 DPI. Đổi giá trị `dpi_bieu_do` trong [cấu hình][manifest] để xuất ở độ phân giải khác, tối thiểu 150 DPI.


## Cau truc thu muc

```text
vn-finance-stock-range-analysis/
|-- chay.py              # Điểm vào CLI, parser và nơi ghép đối tượng
|-- cau_hinh.yaml, requirements.txt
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
|   |-- bang/            # 16 bảng CSV mô tả/đối chiếu/phân rã HF
|   |-- hinh/            # 5 biểu đồ PNG
|   `-- tom_tat.json, nhat_ky.log
`-- tai_lieu/            # Báo cáo, slide và từ điển dữ liệu
```

Bản clone có 17 tệp đầu vào sau khi Git LFS tải ZIP giá. Các tệp `.gitkeep` giữ sẵn cây thư mục đầu ra. Lệnh chạy toàn bộ tạo lại bảng trung gian, bảng sạch và kết quả. Kho kèm [bộ kết quả của lượt kiểm chứng](ket_qua), gồm bảng CSV, biểu đồ PNG, JSON tổng hợp và nhật ký.

## Danh sach lop

| Tên lớp | Tệp | Trách nhiệm |
|---|---|---|
| `ProjectError` | `src/bien_do_co_phieu/lop_co_so.py` | Báo lỗi cấu hình, dữ liệu hoặc phân tích. |
| `DataSource` | `src/bien_do_co_phieu/lop_co_so.py` | Quy định giao diện đọc dữ liệu cho các lớp con. |
| `CleaningLog` | `src/bien_do_co_phieu/lop_co_so.py` | Ghi số dòng qua từng bước và bốn bộ đếm chất lượng. |
| `ZipPriceSource` | `src/bien_do_co_phieu/doc_nguon.py` | Đọc các CSV trong ZIP giá và lọc theo thời gian. |
| `CatalogCsvSource` | `src/bien_do_co_phieu/doc_nguon.py` | Đọc danh mục M và chuẩn hóa tên cột. |
| `PaginatedApiSource` | `src/bien_do_co_phieu/doc_nguon.py` | Kiểm tra phân trang và ghép các trang JSON thành một bảng. |
| `DataLoader` | `src/bien_do_co_phieu/nap.py` | Điều phối ba bộ đọc và đối chiếu API với CSV. |
| `SourceSnapshotVerifier` | `src/bien_do_co_phieu/xac_minh_nguon.py` | Xác minh tập tệp, dung lượng và SHA-256 trước khi pipeline nạp. |
| `CatalogJoiner` | `src/bien_do_co_phieu/ghep_danh_muc.py` | Ghép trái bảng giá với hai danh mục theo `ticker`, kiểm khóa duy nhất và lập bảng mã không khớp. |
| `CatalogRules` | `src/bien_do_co_phieu/bo_tro_lam_sach.py` | Kiểm tra kỳ phân tích, sàn, nhãn ngành và xác định nhóm tài chính. |
| `LamSachDuLieu` | `src/bien_do_co_phieu/lam_sach.py` | Điều phối làm sạch bằng quan hệ chứa với `CleaningLog`, `CatalogRules` và `CatalogJoiner`. |
| `RangeAnalyzer` | `src/bien_do_co_phieu/thong_ke.py` | Tính trung vị và số phiên từng mã, sau đó lấy trung vị, Q1, Q3 và cỡ mẫu giữa các mã. |
| `RangeSensitivity` | `src/bien_do_co_phieu/do_nhay.py` | So sánh hai nhóm rời nhau và dùng ReportChecks cho phép so sánh danh mục theo quý, bỏ từng mã. |
| `HfSubgroupAnalyzer` | `src/bien_do_co_phieu/phan_ra_hf.py` | Dùng bảng cấp mã đã kiểm nhãn để phân tích ba nhóm con trong danh mục HF. |
| `ChartRenderer` | `src/bien_do_co_phieu/bieu_do.py` | Nhận nhãn sàn, thứ tự sàn, seed và DPI khi khởi tạo. `render()` chỉ đọc `ChartData` đã sẵn sàng, dựng Figure và lưu PNG; `render_sessions()` chuyển DataFrame sang `prepare_chart_data` rồi gọi `render()`. |
| `ChartData` | `src/bien_do_co_phieu/du_lieu_ve.py` | Gói bảng đầu vào của biểu đồ: baseline, bảng trước/sau, bảng theo quý, bảng nhóm con HF và điểm từng mã. `prepare_chart_data()` lấy bảng có sẵn hoặc gọi phép tính nghiệp vụ cho bảng còn thiếu. |
| `PipelineRunner` | `src/bien_do_co_phieu/dieu_phoi.py` | Nhận bộ xác minh, bộ nạp, bộ đối chiếu và bộ vẽ qua `__init__`, điều phối bốn bước, ghi nhật ký và metadata. `chay.py` ghép các đối tượng thật qua `build_runner()` và giữ parser, điểm vào. |
| `ReportChecks` | `src/bien_do_co_phieu/doi_chieu.py` | Nhận RangeAnalyzer, kiểm tra nhãn, chọn mã của hai danh mục có giao, tính hiệu M trừ HF, bảng rà soát và độ nhạy theo trọng số, ngưỡng. |
| `CatalogTables` | `src/bien_do_co_phieu/doi_chieu.py` | Bộ ba bảng so sánh gốc, mã cần rà và độ nhạy trước/sau. |
| `AnalysisResult` | `src/bien_do_co_phieu/phan_tich.py` | Gói kết quả một lần phân tích gồm bảng, chỉ số và dữ liệu vẽ từng mã. |

Các bộ đọc cùng thực hiện `DataSource.read` và được truyền vào `DataLoader` qua hàm khởi tạo. `build_runner()` trong `chay.py` tạo `SourceSnapshotVerifier` và `DataLoader` từ cùng cấu hình rồi truyền vào `PipelineRunner`; runner gọi bộ xác minh trước bộ nạp và ghi hash đã kiểm vào metadata. Khi chạy `tat-ca`, bảng của bước phân tích được chuyển thẳng cho `prepare_chart_data` và `ChartRenderer`, không tính lại; khi chạy `bieu-do` riêng, bước vẽ chỉ dùng bảng mà metadata đã xác minh liệt kê đủ và đúng lược đồ, nếu không thì tính lại từ bảng sạch. `LamSachDuLieu` nhận nhật ký, quy tắc và bộ ghép `CatalogJoiner` qua hàm khởi tạo. Khi kiểm tra độ nhạy, `RangeSensitivity` nhận `RangeAnalyzer` để dùng lại phép tính trung vị và chênh lệch. Nhật ký làm sạch gọi `CleaningLog.__repr__`, bên trong dùng `__len__` để đếm các mốc. Thuộc tính `stats` trả bản sao bộ đếm và phương thức tĩnh `parse_non_negative` kiểm tra số đếm trước khi lưu. `thong_ke_lam_sach` kiểm tra nội dung, kiểu, thứ tự và chỉ mục của cặp bảng qua dấu vết trong `attrs`. Hãy truyền thẳng kết quả `lam_sach`, vì lưu rồi đọc CSV làm mất metadata.

## Quyet dinh lam sach du lieu

| Khuyết tật trong mẫu | Cách xử lý | Lý do và hệ quả |
|---|---|---|
| 350 ô thiếu nhãn ngành | Giữ dấu thiếu trong danh mục, chỉ xét phiên có đủ hai nhãn ngành sau ghép. | Điền nhãn suy đoán có thể chuyển mã sang nhóm khác. Không coi 350 ô là 350 phiên. |
| 149 dòng giá trùng hoàn toàn, 0 dòng xung đột | Giữ một bản nếu mọi cột giống nhau. Loại cả nhóm nếu cùng khóa nhưng khác giá trị. Khóa bảng giá là ticker và date, khóa mỗi danh mục là ticker. | Bảng giá giảm từ 592.598 xuống 592.449 dòng. Chọn tùy ý một bản xung đột có thể làm thay đổi biên độ. |
| 0 ô sai kiểu | Đếm ô mới bị thiếu sau ép ngày và số. Kiểm giá và khối lượng trước lọc sàn/ngành. 200.831 phiên bị loại tại bước này. | Giá trị đọc được thành số vẫn có thể sai quan hệ OHLC hoặc có khối lượng không dương. |
| 2.273 ô cần chuẩn hóa | Chuẩn hóa NFC và khoảng trắng, viết hoa mã và sàn. | Tránh mất khóa vì cách viết khác nhau. |

Hai phép ghép trái theo `ticker` dùng `validate="many_to_one"`, giữ nguyên 592.449 phiên. B5 đếm 365 mã thiếu ít nhất một danh mục. B6 ghi lý do loại 540.374 phiên sau ghép, còn 52.075 phiên của 147 mã. Thiếu bảng giá thì không tính được biên độ. Thiếu một trong hai danh mục thì không xác định được chênh lệch và mã bất đồng.

## Ket qua chinh

Biên độ phiên bằng `100 × (high − low) / open`. Lấy trung vị của từng mã qua các phiên hợp lệ, rồi lấy trung vị giữa các mã mà mỗi danh mục xếp vào tài chính. Mỗi mã góp một giá trị trong mỗi danh mục mà nó thuộc. Mẫu có 52.075 phiên của 147 mã sau lọc.

| Thị trường | Danh mục M | Danh mục HF | Mã chung | Chênh (điểm phần trăm) |
|---|---:|---:|---:|---:|
| HOSE | 3,4617% (35 mã) | 3,9943% (83 mã) | 34 | −0,5327 |
| HNX | 4,9645% (17 mã) | 4,9645% (37 mã) | 16 | 0,0000 |
| UPCoM | 3,6732% (10 mã) | 4,1222% (24 mã) | 9 | −0,4490 |

Chênh lệch bằng trung vị của M trừ trung vị của HF, tính trước khi làm tròn. Xem `ket_qua/bang/so_sanh_danh_muc.csv`.

**Thứ tự rà soát.** Trong 85 mã chỉ HF, danh mục M xếp 63 mã vào bất động sản. Nhóm ưu tiên kiểm tra 63 mã này và rà song song 22 mã ngành khác, đặc biệt là tám mã trên UPCoM. Ba mã chỉ M cũng nằm trong danh sách 88 mã cần đối chiếu ở `ma_can_ra_soat.csv`.

**Độ ổn định của kết quả.** HOSE có mức chênh tuyệt đối lớn nhất theo cả bốn cách tính ở B13. Biên độ theo M thấp hơn theo HF trong cả sáu quý trên HOSE (B14) và cả 84 lần bỏ từng mã (B15). Trên HNX, hai trung vị cùng bằng 4,9645% khi xét cả kỳ, nhưng hiệu chuyển từ +0,52 điểm phần trăm trong quý III/2021 sang −0,48 trong quý IV/2021. Trên UPCoM, hiệu dương trong ba quý cuối năm 2022. Các bảng B2, B4, B8 và B9 so sánh hai nhóm mã đồng thuận và bất đồng, nên trả lời một câu hỏi khác.

**Ví dụ kiểm tra độ nhạy.** VES có 47 phiên với trung vị 9,5238%. Khi đặt ngưỡng 60 phiên, UPCoM chỉ còn 23 mã HF. Trung vị HF giảm từ 4,1222% xuống 3,7500% và hiệu M trừ HF còn −0,0768 điểm phần trăm. B7 ghi số phiên, B13 ghi hiệu từng kịch bản và B15 ghi kết quả khi bỏ VES. Ngoài ra trên UPCoM có hai mã đạt trung vị biên độ `0,0000%` là `PBT` (`118` phiên, thuộc `khac_chi_hf`) và `VNI` (`62` phiên, thuộc `bds_chi_hf`).

**Khi tạm tách 63 mã bất động sản.** Trung vị của danh mục HF trên HOSE giảm từ 3,99% xuống 3,83%, trên HNX tăng từ 4,96% lên 5,06% và trên UPCoM tăng từ 4,12% lên 4,49%. Bảng B10 cho thấy tám mã ngành khác trên UPCoM có trung vị 7,20%. Tỷ trọng của tám mã này tăng từ 8/24 lên 8/17 sau khi tách nhóm bất động sản. Xem cỡ mẫu từng thị trường trong `do_nhay_danh_muc.csv`.

**Kiểm tính nhất quán.** Metadata trung gian gắn mẫu sạch với manifest, quy tắc và SHA-256; đầu ra phân tích và biểu đồ được xác minh theo cấu hình và hash từng tệp trước khi đưa vào JSON. Chạy lại giai đoạn trước sẽ vô hiệu hóa đầu ra phụ thuộc cũ. Với bảng sạch còn hợp lệ, đổi riêng ngưỡng số phiên chỉ cần chạy lại phân tích rồi vẽ.

**Giới hạn.** Hai danh mục được ghi nhận ở hai thời điểm khác nhau. Kết quả mô tả biên độ giá trong phiên của các mã ghép được, cùng nhãn sàn và đủ dữ liệu; khi chia theo nhóm con trên từng sàn, cỡ mẫu nhỏ (`6–8` mã ở nhóm Ngành khác) và sự có mặt của các mã có trung vị `0%` (`PBT`, `VNI` trên UPCoM) làm độ phân tán rộng. Phép tạm để riêng dùng để kiểm độ nhạy, chưa xác nhận danh mục nào đúng hoặc dự báo sinh lời.

## Moi truong

Đã kiểm tra trên Windows 11, Python 3.12.5. Dùng môi trường ảo riêng và [requirements.txt](requirements.txt). Có 96 hàm kiểm thử, 114 trường hợp sau khi tham số hóa đều đạt. Từ thư mục gốc, sau khi chạy toàn bộ pipeline, biên dịch như sau.

```powershell
Push-Location tai_lieu
try {
    foreach ($doc in 'BAO_CAO','SLIDE') {
        foreach ($pass in 1,2) {
            xelatex -interaction=nonstopmode -halt-on-error "$doc.tex"
            if ($LASTEXITCODE -ne 0) { throw "Loi bien dich $doc" }
        }
    }
} finally { Pop-Location }
```

Giữ `background.png` và hai logo trong `tai_lieu/`. Ảnh nền đã có màu nhạt. XeLaTeX đặt ảnh nguyên độ đậm sau phần nội dung, bắt đầu ở trang sau bìa. Lần biên dịch thứ hai cập nhật tọa độ, số trang và tham chiếu.

[manifest]: cau_hinh.yaml
