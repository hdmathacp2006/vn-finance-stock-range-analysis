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

**Kiểm tra tái lập.** Từ bản mã hiện tại đã kiểm tra lại toàn bộ trên Windows 11 với Python 3.12.5 hoàn tất trong 47,75 giây, sinh 52.075 dòng sạch, 16 bảng CSV và 5 hình PNG; 87 trường hợp kiểm thử (75 hàm) đều đạt. SHA-256 của cả 17 tệp đầu vào giữ nguyên.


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
| `CatalogCsvSource` | `src/bien_do_co_phieu/doc_nguon.py` | Đọc danh mục Mendeley và chuẩn hóa tên cột. |
| `PaginatedApiSource` | `src/bien_do_co_phieu/doc_nguon.py` | Kiểm tra phân trang và ghép các trang JSON thành một bảng. |
| `DataLoader` | `src/bien_do_co_phieu/nap.py` | Điều phối ba bộ đọc và đối chiếu API với CSV. |
| `CatalogJoiner` | `src/bien_do_co_phieu/ghep_danh_muc.py` | Ghép trái bảng giá với hai danh mục theo `ticker`, kiểm khóa duy nhất và lập bảng mã không khớp. |
| `CatalogRules` | `src/bien_do_co_phieu/bo_tro_lam_sach.py` | Kiểm tra kỳ phân tích, sàn, nhãn ngành và xác định nhóm tài chính. |
| `LamSachDuLieu` | `src/bien_do_co_phieu/lam_sach.py` | Điều phối làm sạch bằng quan hệ chứa với `CleaningLog`, `CatalogRules` và `CatalogJoiner`. |
| `RangeAnalyzer` | `src/bien_do_co_phieu/thong_ke.py` | Tính trung vị hai cấp và chênh lệch giữa các nhóm. |
| `RangeSensitivity` | `src/bien_do_co_phieu/do_nhay.py` | Kiểm tra độ nhạy theo cách tổng hợp, quý và khi bỏ từng mã. |
| `HfSubgroupAnalyzer` | `src/bien_do_co_phieu/phan_ra_hf.py` | Phân rã 3 nhóm con trong HF (`đồng thuận`, `BĐS chỉ HF`, `ngành khác chỉ HF`) và tóm tắt theo quý. |
| `ChartRenderer` | `src/bien_do_co_phieu/bieu_do.py` | Vẽ năm biểu đồ: so sánh, giao danh mục, độ nhạy tách 63 mã, diễn biến 6 quý và phân rã 3 nhóm con HF. |
| `PipelineRunner` | `chay.py` | Điều phối bốn giai đoạn, ghi nhật ký và xuất JSON. |
| `ReportChecks` | `src/bien_do_co_phieu/doi_chieu.py` | So sánh danh mục, lập danh sách rà và tính độ nhạy. |

Các bộ đọc cùng thực hiện `DataSource.read`. Đổi cấu trúc trang API chỉ ảnh hưởng đến bộ đọc JSON. `LamSachDuLieu` nhận quy tắc và nhật ký qua hàm khởi tạo. Khi kiểm tra độ nhạy, `RangeSensitivity` nhận `RangeAnalyzer` để dùng lại phép tính trung vị và chênh lệch. Nhật ký làm sạch gọi `CleaningLog.__repr__`, bên trong dùng `__len__` để đếm các mốc. Thuộc tính `stats` trả bản sao bộ đếm và phương thức tĩnh `parse_non_negative` kiểm tra số đếm trước khi lưu. `thong_ke_lam_sach` kiểm tra nội dung, kiểu, thứ tự và chỉ mục của cặp bảng qua dấu vết trong `attrs`. Hãy truyền thẳng kết quả `lam_sach`, vì lưu rồi đọc CSV làm mất metadata.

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

**Quyết định rà soát.** Theo quy mô số lượng, nhóm bắt đầu từ 63/85 mã chỉ Hugging Face xếp vào tài chính nhưng mang nhãn bất động sản theo Mendeley Data (`ma_can_ra_soat.csv`), kết hợp mức dịch chuyển trong B15. Tuy nhiên, phân rã `b10`/`h5` cho thấy nhóm **22 mã "Ngành khác chỉ HF"** mới có chênh lệch lớn nhất so với nhóm đồng thuận trên cả ba sàn (UPCoM `+3,57 đpt`, HOSE `+1,45 đpt`, HNX `+0,80 đpt`), nên không đẩy nhóm này xuống cuối mà rà song song theo từng sàn. Khi tạm để riêng 63 mã, kết quả theo Hugging Face trên HOSE giảm từ 3,99% xuống 3,83%, trên HNX tăng từ 4,96% lên 5,06% và trên UPCoM tăng từ 4,12% lên 4,49%. Bảng `do_nhay_danh_muc.csv` ghi cỡ mẫu trước/sau.

**Kiểm độ nhạy trực tiếp hai danh mục.** B13 so sánh cách tính theo mã, gộp phiên và ngưỡng 20/60 phiên; HOSE giữ khoảng cách tuyệt đối lớn nhất ở bốn kịch bản. B14 (`h4_chenh_lech_theo_quy.png`) cho thấy HOSE âm cả 6/6 quý (`−0,09` đến `−0,62` đpt). Trái lại, dù trung vị cả kỳ của HNX là `0,0000` đpt, hai danh mục vẫn lệch trái chiều qua từng quý (`+0,52` ở `2021Q3` và `−0,48` ở `2021Q4`, tổng cộng 3/6 quý âm), còn UPCoM đảo từ âm sâu `−1,40 đpt` (`2021Q4`) sang dương ba quý cuối 2022 (`+0,35`, `+0,10`, `+0,61 đpt`). B15 bỏ từng mã: cả 84/84 lần trên HOSE và 25/25 lần trên UPCoM vẫn có hiệu âm; khi sắp thứ tự rà soát 88 mã bất đồng, nhóm dùng `ma_can_ra_soat.csv` kết hợp mức dịch chuyển từng mã trong B15. Không dùng B2/B4/B8/B9 (nhóm Cả hai — Chỉ một) thay cho so sánh danh mục; đó là phép bổ trợ.

**Ví dụ kiểm tra độ nhạy.** VES có 47 phiên với trung vị 9,5238%. Khi đặt ngưỡng 60 phiên, UPCoM chỉ còn 23 mã HF. Trung vị HF giảm từ 4,1222% xuống 3,7500% và hiệu Mendeley trừ HF còn −0,0768 điểm phần trăm. B7 ghi số phiên, B13 ghi hiệu từng kịch bản và B15 ghi kết quả khi bỏ VES. Ngoài ra trên UPCoM có hai mã đạt trung vị biên độ `0,0000%` là `PBT` (`118` phiên, thuộc `khac_chi_hf`) và `VNI` (`62` phiên, thuộc `bds_chi_hf`).

**Giải mã nghịch lý tách mẫu qua phân rã 3 nhóm con Hugging Face (`b10`, `h5`).** Khi tạm tách 63 mã BĐS ở `h3`, trung vị HF của HOSE giảm (`3,99% → 3,83%`) nhưng HNX (`4,96% → 5,06%`) và UPCoM (`4,12% → 4,49%`) lại tăng. Tách 144 mã HF thành 3 nhóm (`Đồng thuận ca_hai`: 59 mã, `BĐS chỉ HF`: 63 mã, `Ngành khác chỉ HF` như xây dựng/bán buôn/khai khoáng: 22 mã) cho thấy hai cơ chế khác nhau:
- Trên **HOSE**, 43 mã BĐS chiếm 51,8% danh sách HF và có trung vị **`4,20%`** (cao hơn nhóm đồng thuận `3,39%` là `+0,82 đpt`), là lực kéo chủ lực về mặt số lượng khiến trung vị HF (`3,9943%`) cao hơn Mendeley (`3,4617%`); bỏ BĐS đi làm trung vị HF giảm. Dù chỉ có 6 mã, nhóm *Ngành khác* trên HOSE vẫn đạt trung vị `4,84%` (`+1,45 đpt`).
- Trên **HNX** và **UPCoM**, nhóm BĐS không kéo hiệu dương lớn (HNX `4,44%`, thấp hơn đồng thuận `4,93%` là `−0,49 đpt`; UPCoM `3,75%`, chỉ `+0,12 đpt`), trong khi **16 mã "Ngành khác"** lại lệch mạnh nhất (**`5,73%`** trên HNX, `+0,80 đpt`; **`7,20%`** trên UPCoM, **`+3,57 đpt`**). Khi bỏ BĐS khỏi mẫu, tỷ trọng nhóm *"Ngành khác"* trên UPCoM tăng từ `33,3%` (`8/24`) lên `47,1%` (`8/17`), đẩy trung vị HF đi lên. Cần nhấn mạnh **giới hạn cỡ mẫu**: từng nhóm con trên HNX và UPCoM chỉ có `6–16` mã (riêng Ngành khác chỉ `6–8` mã/sàn) và UPCoM có các mã biên độ `0%` (`PBT`, `VNI`), nên mức độ ổn định thống kê của phân rã nhóm nhỏ còn hạn chế.

**Kiểm tính nhất quán.** Metadata trung gian gắn mẫu sạch với manifest, quy tắc và SHA-256; đầu ra phân tích và biểu đồ được xác minh theo cấu hình và hash từng tệp trước khi đưa vào JSON. Chạy lại giai đoạn trước sẽ vô hiệu hóa đầu ra phụ thuộc cũ. Với bảng sạch còn hợp lệ, đổi riêng ngưỡng số phiên chỉ cần chạy lại phân tích rồi vẽ.

**Giới hạn.** Hai danh mục được ghi nhận ở hai thời điểm khác nhau. Kết quả mô tả biên độ giá trong phiên của các mã ghép được, cùng nhãn sàn và đủ dữ liệu; khi chia theo nhóm con trên từng sàn, cỡ mẫu nhỏ (`6–8` mã ở nhóm Ngành khác) và sự có mặt của các mã có trung vị `0%` (`PBT`, `VNI` trên UPCoM) làm độ phân tán rộng. Phép tạm để riêng dùng để kiểm độ nhạy, chưa xác nhận danh mục nào đúng hoặc dự báo sinh lời.

## Moi truong

Đã kiểm tra trên Windows 11, Python 3.12.5. Dùng môi trường ảo riêng và [requirements.txt](requirements.txt). Có 75 hàm kiểm thử, 87 trường hợp sau khi tham số hóa đều đạt. Từ thư mục gốc, sau khi chạy toàn bộ pipeline, biên dịch như sau.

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

Nhóm dùng công cụ hỗ trợ sinh mã và biên tập để kiểm tra dữ liệu, sửa mã và tài liệu. Sáu commit không gộp mang hai danh tính `Trợ lý triển khai` và `Py4DS Nhóm 21` tính đến `054ee6f` được thống kê riêng. Khi kiểm tra bảng phân công, dùng `git shortlog -sn --no-merges HEAD`. Nhóm giữ tên sáu hàm công khai theo đề và các tên lớp hiện có để duy trì giao diện.

[manifest]: cau_hinh.yaml
