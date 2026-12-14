# Cùng gọi là tài chính, hai danh mục có kể cùng một câu chuyện?

[Slide bảo vệ](SLIDE.pdf) của nhóm 21, lớp 24TTH. Tập nói trong 9 phút 30 giây, dự phòng 30 giây. Trang 12 dành cho vấn đáp.

*Thao tác:* Chạy `python chay.py --giai-doan tat-ca` trong cửa sổ lệnh đã kích hoạt môi trường và trở lại slide.

## Đặng Phước Hùng · 0:00–2:00

**1 · 0:00–0:30 · Cùng gọi là tài chính, hai danh mục có đồng ý với nhau?**

“Giả sử thầy giao cho hai bạn cùng một bảng giá và yêu cầu lọc cổ phiếu tài chính. Một bạn tra Mendeley, bạn kia tra Hugging Face. Trong 147 mã được ít nhất một bên xếp vào tài chính và đủ điều kiện phân tích, thầy đoán có bao nhiêu mã được cả hai cùng chọn?” Dừng hai giây. “Chỉ 59, tức khoảng 40,1% mẫu.”

Chuyển sang trang 2 khi công bố con số 59.

**2 · 0:30–1:10 · Hai nhóm chênh bao nhiêu về biên độ trong phiên, và sàn nào chênh nhiều nhất?**

“59 mã được cả hai nguồn xếp vào tài chính. Với 88 mã còn lại, chỉ một nguồn xếp như vậy. Cả hai nguồn đều có thông tin về các mã này. Chúng em lấy giá cao nhất trừ giá thấp nhất, chia giá mở cửa rồi nhân 100. Chênh lệch được tính bằng nhóm cả hai trừ nhóm chỉ một. Số âm nghĩa là nhóm cả hai có biên độ điển hình thấp hơn.”

Chỉ vào hai nhóm. “Vì sao cùng một mã lại có hai nhãn khác nhau? Mời thầy nhìn vào ví dụ tiếp theo.”

**3 · 1:10–2:00 · Một bảng đo giá, hai bảng xác định nhóm**

“Ba dòng đầu trong AAV.csv là dữ liệu gốc năm 2018. Chúng em chỉ phân tích các phiên từ tháng 7/2021 đến hết tháng 12/2022. Hai danh mục cho biết chúng em nên xếp mã đó vào nhóm nào. Nếu bỏ một danh mục, phép so sánh mất đi. Hai danh mục khác thời điểm, nên đây là cách phân nhóm hồi cứu.”

“Dùng mã AAV ở cột cuối để tra hai danh mục. Hugging Face xếp AAV vào Finance, còn Mendeley ghi bán buôn hàng tiêu dùng. Vì vậy AAV thuộc nhóm chỉ một. Với ABB, quy tắc của nhóm xếp ngành trung gian tín dụng vào tài chính, khớp với Finance. ABB thuộc nhóm cả hai.”

“Nhưng nếu một mã xuất hiện nhiều lần trong danh mục, bảng giá có bị nhân dòng? Phi Hùng sẽ giải thích bước kiểm tra này.”

## Nguyễn Phi Hùng · 2:00–3:30

**4 · 2:00–2:50 · Hai lần ghép đều giữ nguyên 592.449 dòng giá**

“Trong kỳ có 592.598 dòng. Loại 149 dòng trùng còn 592.449. Sau mỗi lần ghép, số dòng vẫn giữ nguyên. Đây là bước kiểm tra nhân dòng. Tiếp theo, nhóm lọc theo điều kiện nguồn, sàn, ngành và phiên hợp lệ. Cuối cùng còn 52.075 lượt mã–phiên của 147 mã.”

“Chúng em kiểm tra mỗi mã chỉ có một dòng trong từng danh mục trước khi ghép. Với 350 ô thiếu nhãn, nhóm không tự điền ngành. Những mã ngoài phạm vi nghiên cứu vẫn có thể có dữ liệu giá hợp lệ.”

**5 · 2:50–3:30 · Khi đổi nguồn, phần nào cần thay đổi?**

Chỉ trực tiếp trên sơ đồ toàn trang theo tuyến DataSource → ba bộ đọc → DataLoader. Sau đó chỉ LamSachDuLieu và CleaningLog. “Mỗi định dạng có cách đọc riêng. Việc kiểm tra dữ liệu sau khi đọc được tách ra để nhóm theo dõi từng bước. Nhật sẽ giải thích cách giữ cho con số trên hình khớp với bảng.”

## Tô Quang Nhật · 3:30–6:20

**6 · 3:30–4:15 · Ba bộ đọc dùng chung giao diện, bảng và hình dùng chung phép tính**

“Ba lớp con triển khai cùng phương thức đọc vì ZIP, CSV và JSON cần xử lý khác nhau. DataLoader nhận các bộ đọc để phối hợp chúng. ChartRenderer dùng RangeAnalyzer để tránh tự viết lại công thức. Nhóm kiểm tra bằng ví dụ tính tay và cả các đầu vào thiếu cột hoặc rỗng.”

“Bộ kiểm thử có 70 ca chạy ngoại tuyến. Để thấy vì sao chúng em cần kiểm tra cả cách tính, mời thầy nhìn vào kết quả ba sàn.”

**7 · 4:15–5:20 · UPCoM có khoảng cách lớn nhất**

“Chúng em tính trung vị các phiên của từng mã rồi lấy trung vị giữa các mã. Như vậy mỗi mã đóng góp một giá trị. Hãy nhìn cặp cột UPCoM. Với 9 mã được cả hai nguồn xếp tài chính, biên độ điển hình là 3,63%. Với 16 mã chỉ được một nguồn xếp tài chính, con số là 6,73%. Tính trên số chưa làm tròn, nhóm đầu thấp hơn 3,10 điểm phần trăm.”

Chỉ lần lượt hai cột của UPCoM. Dừng một nhịp. “Điều gì xảy ra nếu mỗi phiên có một phiếu thay vì mỗi mã?”

**8 · 5:20–6:20 · Gộp phiên làm khoảng cách UPCoM thu hẹp**

Chỉ vào hai cột đầu. “Một mã có 300 phiên và một mã có 60 phiên mỗi bên góp một trung vị trong phép tính chính. Nếu gộp, mã đầu góp số quan sát gấp năm lần. Đây là ví dụ minh họa. Trong dữ liệu thật, độ lớn của chênh lệch giảm từ 3,10 còn 0,70 điểm phần trăm, còn dấu vẫn âm. Nếu yêu cầu ít nhất 60 phiên cho mỗi mã, chênh lệch vẫn âm ở mức −2,77 điểm phần trăm. Để mô tả một mã điển hình, nhóm chọn cách tính theo mã.”

Chuyển lời “Vậy nếu thay một mã, hay chỉ nhìn một quý, chiều chênh lệch có còn giữ được không?”

## Trần Phương Thảo · 6:20–9:30

**9 · 6:20–7:40 · Năm quý cùng chiều, quý cuối đảo chiều**

Theo đường xanh đậm của UPCoM. Khi đường này vượt mốc 0, nhóm cả hai có biên độ cao hơn.

“Bỏ lần lượt từng mã, cả 25 lần tính lại trên toàn kỳ đều cho chênh lệch âm. Mức chênh vẫn nhạy với thành phần nhóm. Vậy nếu giữ cách tính và xét từng quý thì sao?” Dừng ở quý III/2022. “Năm quý đầu đều dưới 0. Sang quý IV, nhóm cả hai đạt 6,33%, nhóm chỉ một đạt 4,12%. Lần này nhóm cả hai cao hơn 2,21 điểm phần trăm.”

“Quý cuối còn 24 mã. Để kiểm tra việc thay đổi thành phần mẫu, chúng em giữ cùng 24 mã có mặt đủ sáu quý. Năm quý đầu vẫn âm và quý cuối vẫn dương. Như vậy riêng việc thiếu một mã chưa giải thích được sự đảo chiều.”

**10 · 7:40–8:35 · Cả kỳ, nhóm được cả hai nguồn chọn có biên độ thấp hơn trên cả ba sàn**

“Quay lại câu hỏi ban đầu, chênh lệch cả kỳ ở HNX là −0,12, HOSE là −0,87 và UPCoM là −3,10 điểm phần trăm. UPCoM có khoảng cách lớn nhất. Khi đọc một con số về ngành tài chính, chúng em đề nghị kiểm tra danh mục nào xác định nhóm, mỗi mã hay mỗi phiên được tính ngang nhau, và con số đại diện cho khoảng thời gian nào.”

*Thao tác:* Kiểm tra CLI đã in đủ `[xong] nap`, `[xong] lam-sach`, `[xong] phan-tich`, `[xong] bieu-do`. Mở JSON vừa sinh, chỉ `so_dong_sach = 52075` và `chenh_dpt_upcom ≈ −3,0953`. Nếu demo phát sinh lỗi, đọc thông báo và nói rõ lỗi trước khi mở bản kết quả đối chiếu đã lưu.

**11 · 8:35–9:30 · Kết luận này đi được đến đâu?**

“Hai danh mục có mốc 04/2021 và 09/2025. Chúng em dùng chúng để nhìn lại giá trong giai đoạn 07/2021–12/2022. Chúng em chưa xác minh nhãn ngành tại từng phiên và chưa giải thích được nguyên nhân quý cuối đổi chiều. Biên độ đo khoảng dao động giá trong ngày, không cho biết người mua lãi hay lỗ.”

Kết “Nếu làm lại bài tập đầu giờ, trước khi gửi bảng giá cho hai bạn, em sẽ ghi thêm ba dòng vào đề bài. Dùng danh mục nào? Tính theo mã hay theo phiên? Và xét khoảng thời gian nào?”

**12 · Dự phòng vấn đáp · Liệu một mã có quyết định kết quả?**

“Mỗi điểm là một lần tính lại sau khi loại mã dưới điểm đó. Đường nét đứt là kết quả khi giữ đủ 25 mã. Cả 25 điểm đều dưới 0, từ −3,42 đến −2,77 điểm phần trăm. Nếu bỏ đồng thời sáu mã ít phiên, chênh lệch theo mã chỉ còn −0,016 điểm phần trăm. Đây là phép thử sau khi xem dữ liệu. Vì thế, kết quả giữ dấu khi bỏ từng mã nhưng độ lớn vẫn phụ thuộc vào thành phần nhóm. Khi so sánh theo quý, khoảng thời gian quan sát cũng thay đổi.”

## Đối chiếu trước khi tập

- Từ thư mục gốc dự án, dùng tai_lieu/SLIDE.pdf trang 1–12, PHAN_CONG.md và ket_qua/bang/ các bảng B1, B2, B4, B8, B9. Kiểm tra 24 mã tại ket_qua/doi_chieu/du_cac_quy.csv. Tính hiệu trước khi làm tròn. Mẫu cố định từng quý có chênh lệch −0,67 / −3,51 / −1,90 / −0,80 / −2,67 / +2,21 điểm phần trăm. Biểu đồ trang 9 dùng mẫu từng quý, tránh gắn các số của mẫu cố định lên hình này.
- Đề bài DA §6.4 và §8. Nguyên tắc chọn hình theo luận điểm tại https://clauswilke.com/dataviz/telling-a-story.html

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

- [Đối chiếu cùng 24 mã](../ket_qua/doi_chieu/du_cac_quy.csv) và [nhóm của từng mã](../ket_qua/bang/b7_trung_vi_theo_ma.csv).

- [Bỏ đồng thời sáu mã](../ket_qua/doi_chieu/bo_dong_thoi.csv) và [danh sách mã](../ket_qua/doi_chieu/doi_chieu_theo_ma.csv), báo cáo §8.1.
