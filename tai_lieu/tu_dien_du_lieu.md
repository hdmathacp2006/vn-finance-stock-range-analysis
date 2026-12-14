# Từ điển dữ liệu

**Đề tài:** Phân tích biên độ giá trong phiên của cổ phiếu tài chính Việt Nam.

## 1. Thông tin chung

- Tệp dữ liệu sạch: `data/processed/phien_sach.csv`.
- Thời gian nghiên cứu: từ ngày 01/07/2021 đến hết ngày 31/12/2022.
- Mỗi dòng tương ứng với một phiên giao dịch của một mã cổ phiếu.
- Khóa định danh: cặp (`ticker`, `date`), không được trùng lặp.
- Nguồn dữ liệu: bảng giá Kaggle, danh mục Mendeley và danh mục Hugging Face.

## 2. Mô tả các cột dữ liệu sạch

| Tên cột | Kiểu dữ liệu | Đơn vị | Ý nghĩa | Miền giá trị hợp lệ |
| --- | --- | --- | --- | --- |
| `ticker` | Chuỗi (`string`) | Không có | Mã cổ phiếu đã chuẩn hóa | Không rỗng, viết hoa, xuất hiện trong cả hai danh mục. |
| `date` | Ngày (`datetime`) | Ngày | Ngày giao dịch | Định dạng `YYYY-MM-DD`, từ `2021-07-01` đến `2022-12-31`. |
| `open` | Số | VND (*) | Giá mở cửa trong phiên | `open > 0` và `low <= open <= high`. |
| `high` | Số | VND (*) | Giá cao nhất trong phiên | `high > 0` và `high >= max(open, low, close)`. |
| `low` | Số | VND (*) | Giá thấp nhất trong phiên | `low > 0` và `low <= min(open, high, close)`. |
| `close` | Số | VND (*) | Giá đóng cửa trong phiên | `close > 0` và `low <= close <= high`. |
| `volume` | Số | Cổ phiếu (*) | Khối lượng giao dịch trong phiên | `volume > 0`. |
| `market` | Chuỗi (`string`) | Không có | Sàn giao dịch thống nhất giữa hai danh mục | `HOSE`, `HNX`, `UPCOM`. |
| `group` | Chuỗi (`string`) | Không có | Nhóm phân loại tài chính | `ca_hai`, `chi_mot`. |
| `subgroup` | Chuỗi (`string`) | Không có | Nhóm phân loại tài chính chi tiết | `ca_hai`, `chi_mendeley`, `chi_hugging_face`. |
| `range_pct` | Số thực (`float`) | % | Biên độ giá trong phiên so với giá mở cửa | `range_pct >= 0` đối với dữ liệu giá hữu hạn hợp lệ. |

**Lưu ý:** Kiểu dữ liệu trong bảng là kiểu logic sau làm sạch; tệp CSV không lưu kiểu dữ liệu Pandas. Các cột giá và khối lượng được chuyển sang kiểu số, không ép một kiểu số cụ thể. Nhãn `UPCOM` được dùng trong dữ liệu sạch; khi trình bày có thể hiển thị `UPCoM`.

(*) Đơn vị VND và cổ phiếu được ghi theo đặc tả của nhóm. Mã làm sạch giữ nguyên thang đo của nguồn Kaggle, không thực hiện quy đổi. Cần đối chiếu đơn vị thực tế của bộ dữ liệu Kaggle v2 trước khi sử dụng các giá trị tuyệt đối.

## 3. Ý nghĩa các nhãn phân loại

| Phân loại của Mendeley | Phân loại của Hugging Face | `group` | `subgroup` |
| --- | --- | --- | --- |
| Tài chính | Tài chính | `ca_hai` | `ca_hai` |
| Tài chính | Không tài chính | `chi_mot` | `chi_mendeley` |
| Không tài chính | Tài chính | `chi_mot` | `chi_hugging_face` |
| Không tài chính | Không tài chính | Loại khỏi mẫu | Loại khỏi mẫu |

Chỉ giữ cổ phiếu có mặt ở cả hai danh mục, có cùng sàn hợp lệ sau chuẩn hóa và có đầy đủ nhãn ngành ở hai nguồn. Quy tắc xác định ngành tài chính được lưu trong `cau_hinh.yaml` (`nganh_tai_chinh`, `sector_tai_chinh`). Nhóm `chi_mot` biểu thị sự khác biệt trong phân loại, không phải thiếu thông tin ngành.

## 4. Công thức tính biên độ giá

```text
range_pct = (high - low) / open * 100
```

Ví dụ minh họa: mã AAV ngày 01/07/2021 có `open = 13297`, `high = 13381` và `low = 13044` nên `range_pct ≈ 2,5344` (%). Đây là biên độ dao động trong phiên, không phải tỷ suất sinh lời. Chênh lệch giữa hai biên độ được biểu diễn bằng điểm phần trăm. Công thức không phụ thuộc thang giá khi các giá có cùng đơn vị.

## 5. Lược đồ dữ liệu đầu vào

Nguồn, bản chốt, kích thước và SHA-256 từng tệp có trong [manifest dữ liệu](../data/raw/CACH_LAY_DU_LIEU.md). Dưới đây là tên cột đúng như trong snapshot.

### Bảng giá OHLCV trong ZIP Kaggle v2

| Cột gốc | Kiểu logic và đơn vị | Miền dùng trong phân tích | Cột sau nạp |
| --- | --- | --- | --- |
| `time` | Ngày giao dịch | Đọc theo `phan_tich.dinh_dang_ngay`, lọc theo cửa sổ cấu hình. | `date` |
| `ticker` | Chuỗi mã cổ phiếu | Mã không rỗng, phải khớp tên CSV thành viên sau chuẩn hóa. | `ticker` |
| `open` | Số, thang giá của nguồn | Hữu hạn, dương và nằm trong khoảng từ `low` đến `high`. | `open` |
| `high` | Số, cùng thang giá | Hữu hạn, dương, lớn nhất trong bốn giá. | `high` |
| `low` | Số, cùng thang giá | Hữu hạn, dương, nhỏ nhất trong bốn giá. | `low` |
| `close` | Số, cùng thang giá | Hữu hạn, dương và nằm trong khoảng từ `low` đến `high`. | `close` |
| `volume` | Số, khối lượng theo nguồn | Hữu hạn và dương đối với phiên được giữ. | `volume` |

Giá và khối lượng được giữ theo thang của nguồn. `range_pct` là tỷ số giữa các giá cùng thang. Khóa phiên sau làm sạch là `(ticker, date)`.

### Danh mục Mendeley

| Cột gốc | Kiểu logic và đơn vị | Ý nghĩa và miền dùng trong phân tích | Cột sau nạp |
| --- | --- | --- | --- |
| `Code` | Chuỗi mã cổ phiếu | Khóa ghép. Sau chuẩn hóa, mỗi mã dùng tối đa một bản ghi danh mục. | `ticker` |
| `Name` | Văn bản | Tên tổ chức theo danh mục lịch sử; dùng để nhận diện khi đối soát. | `company_history` |
| `IndustryName` | Nhãn danh mục | Tên ngành tiếng Việt; cần có giá trị để phân nhóm. Chuỗi được chuẩn hóa Unicode và khoảng trắng. | `industry` |
| `Exchange` | Nhãn danh mục | Sàn theo danh mục. Phiên được giữ phải khớp một trong `HOSE`, `HNX`, `UPCOM` sau chuẩn hóa. | `market_history` |
| `TotalShares` | Số lượng cổ phiếu | Tổng số cổ phiếu theo snapshot Mendeley. Cột nằm ngoài phép tính và được giữ ở dữ liệu thô. | — |

### Danh mục Hugging Face

CSV đối chiếu và đối tượng `rows[].row` trong JSON có chung lược đồ.

| Cột gốc | Kiểu logic và đơn vị | Ý nghĩa và miền dùng trong phân tích | Cột sau nạp |
| --- | --- | --- | --- |
| `name` | Văn bản | Tên tổ chức trong danh mục. | `company_api` |
| `ticker` | Chuỗi mã cổ phiếu | Khóa ghép; kiểm, chuẩn hóa và xử lý khóa lặp trước khi ghép. | `ticker` |
| `market` | Nhãn danh mục | Sàn do nguồn cung cấp; nhóm giữ các nhãn sàn hợp lệ khớp danh mục Mendeley. | `market_api` |
| `sector` | Nhãn danh mục hoặc `null` | Nhãn ngành của nguồn. Giá trị thiếu không tham gia phép so sánh hai nhóm. | `sector` |

| Trường JSON | Kiểu | Ý nghĩa |
| --- | --- | --- |
| `features` | Mảng đối tượng | Mô tả trường dữ liệu của API. |
| `rows` | Mảng đối tượng | Các bản ghi trong một trang. |
| `num_rows_total` | Số nguyên | Tổng số dòng công bố, nhất quán giữa các trang. Snapshot có 1.322 dòng. |
| `num_rows_per_page` | Số nguyên | Cỡ trang API công bố. Snapshot dùng cỡ trang 100. |
| `partial` | Boolean | Cờ phản hồi một phần của API. |
| `rows[].row_idx` | Số nguyên | Chỉ số từ 0 dùng đối chiếu tính đầy đủ và thứ tự của trang. |
| `rows[].row` | Đối tượng | Bốn cột danh mục nêu trên. |
| `rows[].truncated_cells` | Mảng | Danh sách trường được API đánh dấu cắt bớt trong dòng. |

Bảng trung gian `tiep_nhan.csv.gz` dùng tên cột sau nạp trong các bảng trên và thêm
`nguon` kiểu chuỗi với miền `gia`, `mendeley`, `api`. Các cột riêng của nguồn
khác để trống ở mỗi dòng và được tách theo `nguon` trước khi đếm thiếu.

## 6. Hai bảng đối soát

| Bảng | Cột | Ý nghĩa, kiểu và miền dữ liệu |
| --- | --- | --- |
| `b5_khoa_khong_khop.csv` | `ticker` | Chuỗi mã đã chuẩn hóa xuất hiện ở bảng giá và thiếu ít nhất một danh mục. |
| | `thieu_mendeley`, `thieu_api` | Boolean. Ít nhất một giá trị là đúng. |
| `b6_phien_bi_loai.csv` | `ticker`, `date` | Khóa phiên đang được xét sau ghép. |
| | `ly_do` | Nhãn bước loại phiên. Dùng để phân biệt lỗi giá hoặc khối lượng, không thuộc tài chính và không đạt điều kiện lọc cổ phiếu. |

## 7. Bảng kết quả trong `ket_qua/bang/`

Các cột `market`, `group`, `subgroup` và `ticker` dùng quy ước ở mục 2–3. `nhan_san` là tên sàn hiển thị (HNX, HOSE, UPCoM). Số đếm là số nguyên không âm. Các mức biên độ là số thực không âm, đơn vị %. Chênh lệch tính bằng điểm phần trăm, có thể âm, bằng 0 hoặc dương. Khi thiếu nhóm so sánh, ô chênh lệch trống không đồng nghĩa với 0.

| Bảng | Cột | Cách đọc |
|---|---|---|
| B1, B3, B7 | `so_ma` (B1, B3), `so_phien` | Số mã phân biệt và số cặp mã, ngày trong phạm vi của dòng. B7 có một dòng mỗi mã. |
| B1, B3, B7 | `median_pct` | Trung vị qua các phiên của mã ở B7. B1 và B3 lấy trung vị giữa các mã theo nhóm và nhóm con. |
| B1, B3 | `q1_pct`, `q3_pct` | Phân vị 25% và 75% của các trung vị theo mã. |
| B2, B4, B8 | `ca_hai`, `chi_mot`, `chenh_dpt` | Hai mức biên độ và hiệu Cả hai trừ Chỉ một. Hiệu tính trước khi làm tròn. |
| B4 | `kich_ban`, `nguong_phien` | `theo_ma` dùng hai cấp, `gop_phien` gộp trực tiếp, `nguong_phien` lọc số phiên tối thiểu mỗi mã trước khi tính hai cấp. Ngưỡng 0 nghĩa là không thêm điều kiện. |
| B8 | `quarter`, `so_ma_ca_hai`, `so_ma_chi_mot` | Quý dạng YYYYQ1 đến YYYYQ4 và số mã có phiên hợp lệ của từng nhóm trong quý. |
| B9 | `ticker`, `group`, `median_ma_pct`, `so_phien` | Mã bị bỏ trong lần thử, nhóm, trung vị biên độ và số phiên ban đầu của mã. |
| B9 | `chenh_goc_dpt`, `chenh_moi_dpt`, `thay_doi_dpt`, `giu_nguyen_dau` | Chênh lệch gốc, chênh lệch sau khi bỏ mã, hiệu mới trừ gốc và cờ đúng/sai cho biết dấu có giữ nguyên. |
| B10 | `chenh_trung_vi_dpt`, `chenh_ols_khong_kiem_soat_dpt`, `chenh_ols_co_kiem_soat_dpt`, `chenh_ridge_co_kiem_soat_dpt` | Hiệu trung vị và ba ước lượng hồi quy theo sàn. Các hệ số mô hình không phải hiệu trung vị. |
| B10 | `r2_cv_ols`, `r2_cv_ridge`, `tuong_quan_gia_bien_do` | R² trung bình kiểm tra chéo (tối đa 1, có thể âm) và tương quan Pearson giữa log(1 + trung vị giá đóng cửa) và trung vị biên độ (từ −1 đến 1). Các chỉ số tính trên mẫu gộp. |
| B10, B11 | `so_ma`, `bien_kiem_soat` (B10), `dac_trung_su_dung` (B11) | Số mã trong phạm vi của dòng và chuỗi tên biến được chọn. |
| B11 | `mo_hinh`, `so_fold`, `roc_auc_tb`, `balanced_accuracy_tb` | Tên mô hình, số phần chia kiểm tra chéo (ít nhất 2), diện tích dưới đường ROC và độ chính xác cân bằng trung bình, mỗi chỉ số từ 0 đến 1. |

## 8. Sáu bảng trong `ket_qua/doi_chieu/`

| Tệp | Ý nghĩa các trường |
|---|---|
| `phan_nhom_theo_nhan_mendeley.csv` | `so_ma` đếm mã theo nhóm con `subgroup` và nhãn ngành gốc đã chuẩn hóa `industry`. |
| `doi_chieu_theo_ma.csv` | Mỗi `ticker` có nhóm `group`, số phiên `sessions`, trung vị giá đóng cửa `median_close` theo thang nguồn, trung vị biên độ `median_pct` và cờ đúng/sai `excluded` đánh dấu mã bỏ trong phép thử sáu mã. |
| `bo_dong_thoi.csv` | `bo_ma` là số mã bỏ cùng lúc. `chenh_theo_ma` và `chenh_gop_phien` là hiệu sau khi bỏ theo hai cách tính, đơn vị điểm phần trăm. |
| `du_cac_quy.csv` | Mỗi quý `quarter` và nhóm `group` có số mã `tickers` và trung vị hai cấp `median_pct` trên tập mã có phiên hợp lệ ở tất cả các quý. |
| `upcom_2022q4_theo_ma.csv` | Với mỗi `quarter`, `group`, `ticker`, bảng ghi trung vị biên độ `median_pct` và số phiên có biên độ bằng 0 `zero_sessions` trong tổng số `sessions`. Trung vị bằng 0 chưa đủ để kết luận mọi phiên đều bằng 0. |
| `so_sanh_danh_muc.csv` | Mỗi dòng là một sàn `market`. Hai danh mục cùng dùng tập mã đã qua điều kiện ghép và lọc. Chi tiết bên dưới. |

### Đối chiếu hai danh mục phân ngành

- `so_ma_hop` và `so_ma_chung` đếm số mã thuộc ít nhất một danh mục tài chính và số mã thuộc cả hai. Số đếm nguyên không âm.
- `so_ma_mendeley` và `so_ma_hf` là số mã tài chính theo từng nguồn. Tổng hai số đếm trừ số mã chung bằng số mã trong hợp.
- `mendeley_pct` và `hf_pct` là trung vị giữa các mã của từng danh mục sau khi đã lấy trung vị từng mã (% không âm). Mã chung tham gia một lần ở mỗi bên.
- `chenh_nguon_dpt` là hiệu Mendeley trừ Hugging Face, số thực theo điểm phần trăm. Nếu một danh mục trống, mức của danh mục đó và hiệu đều để trống. JSON chỉ ghi khóa `chenh_nguon_dpt_<sàn>` khi có đủ cả hai mức.
