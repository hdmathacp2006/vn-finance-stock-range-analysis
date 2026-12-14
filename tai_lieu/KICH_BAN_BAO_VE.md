# Cùng gọi là tài chính, hai danh mục có kể cùng một câu chuyện?

[Slide bảo vệ](SLIDE.pdf) của nhóm 21, lớp 24TTH. Tập nói trong 9 phút 30 giây, dự phòng 30 giây. Trang 12 dành cho vấn đáp.

*Thao tác:* Chạy `python chay.py --giai-doan tat-ca` trong cửa sổ lệnh đã kích hoạt môi trường và trở lại slide.

## Đặng Phước Hùng · 0:00–2:00

**1 · 0:00–0:30 · Hai báo cáo từ cùng một bảng giá**

“Thưa thầy, hai người cùng nhận một bảng giá để lập báo cáo ngành tài chính. Một người chọn mã theo Mendeley, người kia theo Hugging Face. Trên HOSE, hai người tính ra 3,46% và 3,99%. Cả hai dùng đúng cùng một công thức. Vậy họ đã khác nhau ở đâu?”

Dừng một nhịp, chuyển trang. “Hãy xem họ đã đưa những mã nào vào báo cáo.”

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

**5 · 2:50–3:30 · Ba bộ đọc cùng một giao diện**

Chỉ lần lượt lớp con, lớp cha và mũi tên đứt. “Ba lớp ở hàng đầu biết cách đọc ba định dạng. DataLoader chỉ cần biết cách gọi bộ đọc. Ở phía dưới, LamSachDuLieu nhận quy tắc phân ngành và nhật ký dưới dạng hai đối tượng riêng. Một thay đổi trong cách phân loại vì vậy có thể được kiểm tra độc lập.”

Chuyển lời. “Nhật sẽ minh họa cách nhóm kiểm tra điều đó bằng một ví dụ nhỏ.”

## Tô Quang Nhật · 3:30–6:20

**6 · 3:30–4:15 · Nếu API đổi cách phân trang thì sao?**

“Nếu API đổi cách phân trang, chúng em sửa lớp đọc JSON. Phép tính trung vị giữ nguyên. Với 72 ca kiểm thử, em muốn minh họa một ca sát nhất với câu hỏi ban đầu. Giả sử một mã có biên độ điển hình 3% và thuộc cả hai nguồn. Hai nguồn còn chọn riêng một mã 7% và một mã 11%. Hai danh mục có trung vị lần lượt là 5% và 7%. Mã chung chỉ góp một giá trị trong mỗi danh mục.”

“Trước khi so hai danh mục, chúng em tách riêng mã chung để xem chúng khác các mã còn lại thế nào.”

**7 · 4:15–5:20 · UPCoM có khoảng cách lớn nhất**

“Chúng em tính trung vị các phiên của từng mã rồi lấy trung vị giữa các mã. Như vậy mỗi mã đóng góp một giá trị. Hãy nhìn cặp cột UPCoM. Với 9 mã được cả hai nguồn xếp tài chính, biên độ điển hình là 3,63%. Với 16 mã chỉ được một nguồn xếp tài chính, con số là 6,73%. Tính trên số chưa làm tròn, nhóm đầu thấp hơn 3,10 điểm phần trăm.”

Chỉ lần lượt hai cột của UPCoM. Dừng một nhịp. “Điều gì xảy ra nếu mỗi phiên có một phiếu thay vì mỗi mã?”

**8 · 5:20–6:20 · Khoảng cách 3,10 điểm có ổn định không?**

“Gộp tất cả các phiên thì mã có nhiều phiên góp nhiều quan sát hơn. Khoảng cách còn 0,70 điểm phần trăm. Vì sao hai cách lệch nhau nhiều đến vậy?”

Chỉ dòng cuối. “Sáu mã của nhóm Chỉ một chiếm 37,5% số mã nhưng chỉ 12,8% số phiên. Khi tạm bỏ cả sáu, chênh lệch theo mã chỉ còn âm 0,016 điểm phần trăm. Đây là phép thử sau khi xem dữ liệu. Chúng em giữ cả sáu trong kết quả chính vì chưa có căn cứ loại chúng.”

“Vậy nếu giữ cách tính và chỉ thay khoảng thời gian quan sát thì sao? Thảo sẽ trả lời.”

## Trần Phương Thảo · 6:20–9:30

**9 · 6:20–7:30 · Năm quý âm, quý cuối dương**

“Bỏ từng mã riêng lẻ, cả 25 lần tính lại trên toàn kỳ vẫn cho số âm. Nhưng mời thầy theo đường xanh đậm qua từng quý.” Dừng ở quý III. “Năm quý đầu, nhóm Cả hai có biên độ thấp hơn. Sang quý IV/2022, nhóm này đạt 6,33%, còn nhóm Chỉ một đạt 4,12%. Thứ tự đã đảo chiều.”

“Có một điểm cần kiểm tra. Quý cuối chỉ còn 24 mã. Khi giữ cùng 24 mã đủ cả sáu quý, năm quý đầu vẫn âm và quý cuối vẫn dương 2,21 điểm phần trăm. Việc thiếu một mã chưa giải thích được sự đảo chiều.”

**10 · 7:30–8:45 · Hai phép so sánh cho hai câu trả lời**

Chỉ cột trái trước. “Câu hỏi ở trang 2 có đáp án là UPCoM. Cả kỳ, nhóm Cả hai thấp hơn nhóm Chỉ một 3,10 điểm phần trăm. Ở HOSE và HNX, khoảng cách lần lượt là 0,87 và 0,12.”

Chuyển sang cột phải. “Vậy hai người lập báo cáo đầu giờ có lệch nhau tới 3,10 điểm không? Trên UPCoM, họ cùng chọn 9 mã. Vì các mã chung góp mặt ở cả hai danh mục, ta cần tính lại trung vị của từng danh mục. Trên UPCoM, hai báo cáo lệch 0,45 điểm. Khoảng cách lớn nhất khi đổi nguồn là 0,53 điểm trên HOSE.”

Demo trong khoảng 15 giây. Kiểm tra bốn dòng `[xong]` và mã thoát 0. Mở `ket_qua/tom_tat.json` vừa sinh, chỉ `chenh_dpt_upcom` và `chenh_nguon_dpt_upcom`. Nếu lệnh lỗi, nói rõ lỗi và phân biệt với bản kết quả đã lưu.

**11 · 8:45–9:30 · Đề xuất cho người lập báo cáo**

“Nếu phụ trách duyệt hai báo cáo đầu giờ, em sẽ yêu cầu kèm danh sách mã và phiên bản danh mục. Trong 85 mã chỉ Hugging Face xếp vào tài chính, có 63 mã mang một trong hai nhãn bất động sản của Mendeley. Đây là nơi nên rà soát đầu tiên.”

“Hai danh mục khác thời điểm. Nhóm chưa biết nhãn đúng ở từng phiên hoặc nguyên nhân đổi chiều. Vì vậy, trước khi kết luận thị trường thay đổi, hãy tính lại trên cùng tập mã, cùng kỳ và cùng cách tính.”

**12 · Chỉ mở khi vấn đáp**

- Vì sao 10 mã và 24 mã chỉ có 25 mã riêng biệt? Chín mã thuộc cả hai danh mục. Đếm hợp bằng 10 + 24 − 9. Trong phép so danh mục, mỗi bên giữ nguyên chín mã chung.
- Vì sao hai danh mục HNX có 17 và 37 mã mà cùng trung vị? Hai tập khác nhau vẫn có thể cùng giá trị giữa. Điều đó chưa chứng minh hai phân bố giống nhau.
- Có thể dùng kết quả này chọn nguồn nào đúng hơn không? Chưa có nhãn chuẩn độc lập theo từng ngày. Đây là phép đo độ nhạy trong mẫu đủ điều kiện.
- Vì sao xét sáu mã? Đây là nhóm có ít phiên và biên độ cao được nhận diện sau khi xem dữ liệu. Kiểm tra độ nhạy giúp nhận ra giới hạn của kết luận. Không dùng phép thử này để thay mẫu chính.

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

- [So sánh danh mục](../ket_qua/doi_chieu/so_sanh_danh_muc.csv), báo cáo §6.1 và phụ lục B.
