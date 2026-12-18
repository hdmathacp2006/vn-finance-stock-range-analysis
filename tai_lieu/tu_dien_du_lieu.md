# Từ điển dữ liệu

**Đề tài:** Phân tích biên độ giá trong phiên của cổ phiếu tài chính Việt Nam.

## 1. Thông tin chung

- Tệp dữ liệu sạch: `data/processed/phien_sach.csv`.
- Thời gian nghiên cứu: từ ngày 01/07/2021 đến hết ngày 31/12/2022.
- Mỗi dòng tương ứng với một phiên giao dịch của một mã cổ phiếu.
- Khóa định danh: cặp (`ticker`, `date`), không được trùng lặp.
- Nguồn dữ liệu: bảng giá Kaggle, danh mục M và danh mục HF.

**Quy ước đọc bảng và biểu đồ**

- **HOSE** và **HNX** lần lượt chỉ thị trường cổ phiếu niêm yết tại Sở Giao dịch Chứng khoán Thành phố Hồ Chí Minh và Sở Giao dịch Chứng khoán Hà Nội. **UPCoM** là [thị trường cổ phiếu công ty đại chúng chưa niêm yết do HNX tổ chức](https://hnx.vn/vi-vn/chi-tiet-tin-60004988-0.html).
- **M** là [Vietnam Stock List](https://data.mendeley.com/datasets/44dcrr4xj9/1) của Duc Chung Tran trên Mendeley Data. **HF** là [Vietnam Stock Symbols and Metadata](https://huggingface.co/datasets/kjhq/Vietnam-Stock-Symbols-and-Metadata) do tài khoản kjhq đăng trên Hugging Face. Tên nền tảng trên biểu đồ là cách viết gọn để nhận diện hai danh mục.
- **Chỉ HF** nghĩa là cả hai danh mục đều có thông tin về mã đó, nhưng chỉ danh mục HF xếp mã vào tài chính. Cách đọc tương tự áp dụng cho **chỉ M**.

## 2. Mô tả các cột dữ liệu sạch

| Tên cột | Kiểu dữ liệu | Đơn vị | Ý nghĩa | Miền giá trị hợp lệ |
| --- | --- | --- | --- | --- |
| `ticker` | Chuỗi (`string`) | Không có | Mã cổ phiếu đã chuẩn hóa | Không rỗng, viết hoa, xuất hiện trong cả hai danh mục. |
| `date` | Ngày (`datetime`) | Ngày | Ngày giao dịch | Định dạng `YYYY-MM-DD`, từ `2021-07-01` đến `2022-12-31`. |
| `open` | Số | Thang giá gốc (*) | Giá mở cửa trong phiên | `open > 0` và `low <= open <= high`. |
| `high` | Số | Thang giá gốc (*) | Giá cao nhất trong phiên | `high > 0` và `high >= max(open, low, close)`. |
| `low` | Số | Thang giá gốc (*) | Giá thấp nhất trong phiên | `low > 0` và `low <= min(open, high, close)`. |
| `close` | Số | Thang giá gốc (*) | Giá đóng cửa trong phiên | `close > 0` và `low <= close <= high`. |
| `volume` | Số | Đơn vị khối lượng gốc (*) | Khối lượng giao dịch trong phiên | `volume > 0`. |
| `market` | Chuỗi (`string`) | Không có | Sàn giao dịch thống nhất giữa hai danh mục | `HOSE`, `HNX`, `UPCOM`. |
| `group` | Chuỗi (`string`) | Không có | Nhóm phân loại tài chính | `ca_hai`, `chi_mot`. |
| `subgroup` | Chuỗi (`string`) | Không có | Nhóm phân loại tài chính chi tiết | `ca_hai`, `chi_mendeley`, `chi_hugging_face`. |
| `industry` | Chuỗi | Không có | Nhãn ngành M đã chuẩn hóa | Không rỗng. |
| `sector` | Chuỗi | Không có | Nhãn ngành HF đã chuẩn hóa | Không rỗng. |
| `range_pct` | Số thực (`float`) | % | Biên độ giá trong phiên so với giá mở cửa | `range_pct >= 0` đối với dữ liệu giá hữu hạn hợp lệ. |

**Lưu ý:** Kiểu dữ liệu trong bảng là kiểu logic sau làm sạch; tệp CSV không lưu kiểu dữ liệu Pandas. Các cột giá và khối lượng được chuyển sang kiểu số, không ép một kiểu số cụ thể. Nhãn `UPCOM` được dùng trong dữ liệu sạch; khi trình bày có thể hiển thị `UPCoM`.

(*) CSV không nêu hệ số quy đổi tiền hoặc lô giao dịch. Giữ nguyên đơn vị gốc của Kaggle cho OHLC và volume. Dùng volume để lọc phiên dương và cùng với close (qua biến đổi `log1p`) làm biến kiểm soát quy mô giao dịch trong mô hình học máy bổ trợ. Khi nhân cả ba giá với cùng một hệ số dương, tỷ số (high − low)/open không đổi. Không dùng các giá trị này để suy ra giá trị giao dịch bằng VND.

## 3. Ý nghĩa các nhãn phân loại

| Phân loại của M | Phân loại của HF | `group` | `subgroup` |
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

Nguồn, bản chốt, kích thước và SHA-256 từng tệp có trong [manifest dữ liệu](../cau_hinh.yaml). Dưới đây là tên cột đúng như trong snapshot.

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

### Danh mục M

| Cột gốc | Kiểu logic và đơn vị | Ý nghĩa và miền dùng trong phân tích | Cột sau nạp |
| --- | --- | --- | --- |
| `Code` | Chuỗi mã cổ phiếu | Khóa ghép. Sau chuẩn hóa, mỗi mã dùng tối đa một bản ghi danh mục. | `ticker` |
| `Name` | Văn bản | Tên tổ chức theo danh mục lịch sử; dùng để nhận diện khi đối soát. | `company_history` |
| `IndustryName` | Nhãn danh mục | Tên ngành tiếng Việt; cần có giá trị để phân nhóm. Chuỗi được chuẩn hóa Unicode và khoảng trắng. | `industry` |
| `Exchange` | Nhãn danh mục | Sàn theo danh mục. Phiên được giữ phải khớp một trong `HOSE`, `HNX`, `UPCOM` sau chuẩn hóa. | `market_history` |
| `TotalShares` | Số lượng cổ phiếu | Tổng số cổ phiếu theo bản M tháng 4/2021. Cột nằm ngoài phép tính và được giữ ở dữ liệu thô. | — |

### Danh mục HF

CSV đối chiếu và đối tượng `rows[].row` trong JSON có chung lược đồ.

| Cột gốc | Kiểu logic và đơn vị | Ý nghĩa và miền dùng trong phân tích | Cột sau nạp |
| --- | --- | --- | --- |
| `name` | Văn bản | Tên tổ chức trong danh mục. | `company_api` |
| `ticker` | Chuỗi mã cổ phiếu | Khóa ghép; kiểm, chuẩn hóa và xử lý khóa lặp trước khi ghép. | `ticker` |
| `market` | Nhãn danh mục | Sàn do nguồn cung cấp; nhóm giữ các nhãn sàn hợp lệ khớp danh mục M. | `market_api` |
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

## 8. Kết quả chính theo danh mục

Bảng sạch giữ hai cột nhãn phân ngành dạng chuỗi sau chuẩn hóa. `industry` là nhãn theo danh mục M và `sector` là nhãn theo danh mục HF. Hai cột có giá trị cho mọi dòng trong mẫu phân tích.

| Tệp | Cột và ý nghĩa |
|---|---|
| `so_sanh_danh_muc.csv` | `market` là sàn. `so_ma_hop`, `so_ma_chung`, `so_ma_mendeley` và `so_ma_hf` lần lượt là kích thước hợp, giao và từng danh mục trong mẫu. Số đếm nguyên không âm. `mendeley_pct` và `hf_pct` là trung vị hai cấp (%). `chenh_nguon_dpt` bằng trung vị của M trừ trung vị của HF (điểm phần trăm). Mức và chênh của danh mục thiếu mẫu để trống; JSON ghi `khong_du_du_lieu`. |
| `ma_can_ra_soat.csv` | `ticker`, `market`, `subgroup` nhận dạng mã bất đồng. `range_pct` là trung vị của mã (%), `so_phien` là số phiên hợp lệ (>0). `industry`, `sector` là hai nhãn. `uu_tien_ra` là Boolean, `ly_do` là nhãn bất đồng tài chính hoặc bất động sản. |
| `do_nhay_danh_muc.csv` | Cùng các chỉ số của bảng so sánh, với hậu tố `_truoc` và `_sau` ứng với trước và sau khi tạm để riêng nhóm ưu tiên rà. |

## 9. Kiểm độ nhạy trực tiếp giữa hai danh mục

| Bảng | Cột bổ sung và ý nghĩa |
|---|---|
| B13 `b13_do_nhay_hai_danh_muc.csv` | Các cột so sánh danh mục ở mục 8; `kich_ban` = `theo_ma`, `gop_phien`, `nguong_phien`; `nguong_phien` = 0, 20, 60. |
| B14 `b14_hai_danh_muc_theo_quy.csv` | Các cột so sánh danh mục ở mục 8; `quarter` là quý YYYYQ1–YYYYQ4. |
| B15 `b15_bo_tung_ma_hai_danh_muc.csv` | Một dòng mỗi mã được bỏ; `market`, `ticker`, `subgroup`; `chenh_goc_dpt`, `chenh_moi_dpt`, `thay_doi_dpt` = mới trừ gốc; `so_ma_mendeley_sau`, `so_ma_hf_sau`; `giu_nguyen_dau` là Boolean (trống nếu không so được). |

## 10. Bảng phân rã ba nhóm con trong danh mục HF (B10)

Bảng `B10` tách `144` mã thuộc danh mục HF trên cả ba thị trường thành ba nhóm con rời nhau: `dong_thuan` (`ca_hai`, `59` mã), `bds_chi_hf` (`63` mã mang nhãn bất động sản trong M), và `khac_chi_hf` (`22` mã ngành phi tài chính khác chỉ có ở HF).

| Bảng | Cột và ý nghĩa |
|---|---|
| B10 `b10_phan_ra_nhom_con_hf.csv` | `market`, `nhan_san`: mã sàn và tên sàn hiển thị. `nhom_hf`, `nhan_nhom`: mã và nhãn nhóm con (`dong_thuan`, `bds_chi_hf`, `khac_chi_hf`). `so_ma`, `ty_trong_hf_pct`: số mã và tỷ trọng phần trăm của nhóm con trong danh sách HF của sàn đó. `median_pct`, `q1_pct`, `q3_pct`, `iqr_pct`: trung vị hai cấp, tứ phân vị 25%, 75% và khoảng tứ phân vị (`q3 - q1`) tính bằng %. `chenh_voi_dong_thuan_dpt`: hiệu giữa trung vị nhóm con đang xét và trung vị nhóm `dong_thuan` trên cùng sàn (đpt). `so_phien_min`, `so_phien_median`, `trung_vi_gia_dong_cua`: số phiên nhỏ nhất, trung vị số phiên và trung vị của các trung vị giá đóng cửa theo mã (thang giá gốc). |

Metadata `thong_tin_nap.json`, `thong_tin_sach.json`, `thong_tin_phan_tich.json`, `thong_tin_bieu_do.json` nằm trong `data/interim/`; lưu hash đầu vào/cấu hình, mẫu, tệp đầu ra tương ứng để ngăn trộn kết quả khác lần chạy.
