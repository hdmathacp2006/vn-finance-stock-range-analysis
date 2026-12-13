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

Ví dụ minh họa: nếu `open = 10000`, `high = 11000` và `low = 9000` thì `range_pct = 20` (%). Đây là biên độ dao động trong phiên, không phải tỷ suất sinh lời. Chênh lệch giữa hai biên độ được biểu diễn bằng điểm phần trăm. Công thức không phụ thuộc thang giá khi các giá có cùng đơn vị.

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
