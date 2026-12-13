# Kịch bản bảo vệ 10 phút

Lớp 24TTH · Nhóm 21 · Diễn tập theo [slide 12 trang](SLIDE.pdf). Mốc dưới đây đã dành thời gian chuyển người nói và xem kết quả demo.

| Mốc | Người nói | Slide |
|---|---|---:|
| 0:00–2:00 | Đặng Phước Hùng | 1–3 |
| 2:00–4:00 | Nguyễn Phi Hùng | 4–5 |
| 4:00–7:00 | Tô Quang Nhật | 6–8 |
| 7:00–10:00 | Trần Phương Thảo | 9–11, phụ lục 12 nếu được hỏi |

## 0:00–2:00 · Đặng Phước Hùng

**0:00–0:20 · Slide 1.** “Nhóm 21 phân tích biên độ giá trong phiên trên HOSE, HNX và UPCoM. Em sẽ chạy quy trình cùng lúc với phần trình bày. Khi kết thúc, nhóm sẽ mở kết quả vừa sinh và đối chiếu với slide.”

*Thao tác:* Chạy `python chay.py --giai-doan tat-ca` trong cửa sổ lệnh đã kích hoạt môi trường và trở lại slide.

**0:20–1:00 · Slide 2.** “Trong các mã có mặt ở cả hai danh mục và khớp sàn sau chuẩn hóa, nhóm so sánh hai tập cổ phiếu. Một tập được cả hai danh mục xếp vào tài chính. Tập kia được đúng một danh mục xếp vào tài chính. Câu hỏi là biên độ điển hình của hai tập lệch bao nhiêu điểm phần trăm và độ chênh tuyệt đối lớn nhất ở sàn nào.”

**1:00–2:00 · Slide 3.** “Bảng giá OHLCV cung cấp ngày và giá của từng phiên. Mendeley cung cấp mã, ngành lịch sử và sàn. Hugging Face cung cấp một phân ngành khác; nhóm đối chiếu 14 trang JSON với bản CSV đã chốt. Ghép theo ticker có ý nghĩa vì hai bản ghi cùng mã đang nói tới cùng cổ phiếu trong mẫu. Cả hai nhãn ngành đều cần để xác định nhóm đồng thuận. Các tệp đầu vào đã được cố định và kiểm SHA-256, nên lần chạy này đọc trực tiếp dữ liệu cục bộ.”

## 2:00–4:00 · Nguyễn Phi Hùng

**2:00–3:05 · Slide 4.** “Nhóm ghi nhận 350 ô thiếu, 149 dòng giá trùng hoàn toàn, không có xung đột khóa, và 2.273 ô cần chuẩn hóa. Khoảng trắng, tên sàn và mã được chuẩn hóa trước khi ghép. Hai phép ghép trái đều kiểm tra nhiều-một, vì một mã có nhiều phiên nhưng mỗi danh mục dùng tối đa một bản ghi cho mã đó. Bảng b5 giữ 365 mã thiếu ở ít nhất một danh mục. Nhóm lọc tiếp theo cùng sàn, đủ ngành và điều kiện OHLC, khối lượng. Bảng sạch còn 52.075 phiên của 147 mã.”

**3:05–4:00 · Slide 5.** “Sơ đồ đi từ ba bộ đọc qua DataLoader, sau đó tới làm sạch, phân tích và biểu đồ. LamSachDuLieu nhận CatalogRules để tách quy tắc phân ngành và nhận CleaningLog để tách việc thống kê. Cấu hình và luật phân nhóm có thể đổi mà vẫn giữ vai trò từng lớp. Trong lần chạy vừa rồi, nhật ký cũng ghi số dòng vào, ra và bị loại.”

*Chuyển:* “Nhật sẽ giải thích vì sao nhóm có thể dùng chung giao diện và kiểm chứng cách tính trước khi trình bày kết quả.”

## 4:00–7:00 · Tô Quang Nhật

**4:00–4:55 · Slide 6.** “DataSource là lớp trừu tượng. Bộ đọc ZIP, CSV và JSON đều thực hiện read với một Path. DataLoader điều phối qua giao diện đó. Khi dữ liệu lỗi, ProjectError báo rõ ngữ cảnh. Ở bước làm sạch, property cho phép đọc bản sao bộ đếm; phương thức tĩnh kiểm tra giá trị đếm. Nhật ký dùng repr và len để thể hiện số mốc đã ghi. Bản này qua 70 ca kiểm thử, gồm ca rỗng, thiếu cột, cột toàn thiếu và đối chiếu số tính tay.”

**4:55–5:55 · Slide 7.** “Một phiên có biên độ bằng giá cao nhất trừ giá thấp nhất, chia giá mở cửa, nhân 100. Nhóm lấy trung vị từng mã, rồi lấy trung vị giữa các mã trong từng nhóm và sàn. Như vậy mỗi mã có trọng số ngang nhau. Ở UPCoM, hai trung vị là 3,6342% và 6,7294%. Lấy nhóm cả hai trừ nhóm chỉ một được −3,0953 điểm phần trăm. Đây là độ chênh tuyệt đối lớn nhất trong ba sàn.”

*Dừng ngắn:* Chỉ vào hai cột UPCoM, sau đó chỉ đơn vị phần trăm trên trục tung.

**5:55–7:00 · Slide 8.** “Nếu gộp trực tiếp các phiên, những mã có nhiều phiên đóng góp nhiều quan sát hơn. Khi đó chênh lệch UPCoM còn khoảng −0,70 điểm phần trăm. Nếu chỉ giữ mã có ít nhất 60 phiên, chênh lệch khoảng −2,77 điểm phần trăm. Cả hai so sánh cho thấy độ lớn thay đổi theo cách lập mẫu và cách tính. Nhóm dùng kết quả trọng số đều theo mã để trả lời câu hỏi về mã điển hình.”

*Chuyển:* “Thảo sẽ kiểm tra ảnh hưởng của từng mã và trả lời câu hỏi ban đầu.”

## 7:00–10:00 · Trần Phương Thảo

**7:00–7:45 · Slide 9.** “UPCoM có 9 mã nhóm cả hai và 16 mã nhóm chỉ một. Khi bỏ lần lượt mỗi mã rồi tính lại, cả 25 lần chênh lệch vẫn âm. Kết quả đó giúp kiểm tra xem việc bỏ một mã riêng lẻ có làm đổi kết luận cả kỳ không.”

**7:45–8:35 · Slide 10.** “Lấy trung vị nhóm cả hai trừ trung vị nhóm chỉ một, nhóm thu được −3,0953 điểm phần trăm ở UPCoM, −0,8672 ở HOSE và −0,1222 ở HNX. Như vậy UPCoM chênh nhiều nhất về trị tuyệt đối. Gộp phiên làm mức chênh UPCoM thu hẹp còn khoảng −0,70 điểm phần trăm vì các mã nhiều phiên có trọng số lớn hơn.”

**8:35–9:20 · Đối chiếu trực tiếp trên slide 10.**

*Thao tác:* Kiểm tra CLI đã in đủ `[xong] nap`, `[xong] lam-sach`, `[xong] phan-tich`, `[xong] bieu-do`. Mở JSON vừa sinh, chỉ `so_dong_sach = 52075` và `chenh_dpt_upcom ≈ −3,0953`. Nếu demo phát sinh lỗi, đọc thông báo và nói rõ lỗi trước khi mở bản kết quả đối chiếu đã lưu.

**9:20–10:00 · Slide 11.** “Hai bản danh mục được chốt ở thời điểm khác nhau, còn dữ liệu giá thuộc 2021–2022. Mẫu giới hạn ở các mã khớp hai nguồn, cùng sàn và đủ ngành. Chỉ số ở đây đo biên độ trong phiên. Vì vậy nhóm kết luận về mức chênh của mẫu đã lọc và cách tính đã nêu.”

*Dừng đúng 10:00 để chuyển sang vấn đáp.*

**Slide 12 dự phòng khi vấn đáp.** Nếu được hỏi về thay đổi theo quý, chỉ năm quý đầu có hiệu âm và quý IV/2022 có hiệu +2,21 điểm phần trăm. Việc bỏ từng mã thay đổi thành phần mẫu. Việc chia theo quý thay đổi khoảng quan sát.

## Bài tập vấn đáp

| Người | Bài sửa tại chỗ và cách kiểm |
|---|---|
| Đặng Phước Hùng | Dùng fixture có hai trang API, bỏ trang thứ hai **trong thư mục tạm** và dự đoán lỗi thiếu trang. Giải thích vì sao `PaginatedApiSource` cần kiểm offset, `row_idx` và tổng số dòng. Chạy `python -m pytest -q tests/test_nap.py -k pagination_and_missing_page`. |
| Nguyễn Phi Hùng | Từ CSV fixture, dự đoán bộ đếm **1 thiếu, 1 trùng, 1 sai kiểu, 4 chuẩn hóa**. Nhân đôi một dòng giá hợp lệ đã chuẩn hóa và dự đoán số trùng tăng một trong khi bảng sạch giữ nguyên. Chạy `python -m pytest -q tests/test_lam_sach.py -k thong_ke_lam_sach`. |
| Tô Quang Nhật | Tính tay cho A có biên độ 1, 3, 5 và B có biên độ 9. Trung vị hai mã là 6, trung vị của bốn phiên gộp là 4. Đổi riêng phiên của B từ 9 thành 11, dự đoán trung vị đều theo mã tăng lên 7 và gộp phiên vẫn là 4. Cập nhật kỳ vọng trong bản sao của fixture, đối chiếu `test_tong_hop_equal_weight_and_quartiles`. |
| Trần Phương Thảo | Bỏ cột `range_pct` trên bản sao fixture của biểu đồ. Dự đoán `ProjectError` nêu cột thiếu trước khi ghi PNG. Giải thích biểu đồ và bảng lấy chung phép tính từ RangeAnalyzer, rồi chạy `python -m pytest -q tests/test_bieu_do.py -k ve_bieu_do_ca_bien`. |

## Nguồn đối chiếu

- [Mã CLI](../chay.py) · [Bộ nạp](../src/bien_do_co_phieu/nap.py) · [Làm sạch](../src/bien_do_co_phieu/lam_sach.py) · [Phân tích](../src/bien_do_co_phieu/phan_tich.py).
- [Test nạp](../tests/test_nap.py) · [Test làm sạch](../tests/test_lam_sach.py) · [Test tính tay](../tests/test_phan_tich.py) · [Test CLI và biểu đồ](../tests/test_bieu_do.py).
- [JSON](../ket_qua/tom_tat.json) · [Chênh lệch theo sàn](../ket_qua/bang/b2_chenh_lech_theo_san.csv) · [Độ nhạy cách tính](../ket_qua/bang/b4_do_nhay_trong_so_nguong.csv) · [Theo quý](../ket_qua/bang/b8_theo_quy.csv) · [Bỏ từng mã](../ket_qua/bang/b9_bo_tung_ma.csv).
