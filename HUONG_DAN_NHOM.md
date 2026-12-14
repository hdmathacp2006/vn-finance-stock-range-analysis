# Bàn giao nhóm 21

Xem [README](README.md) để chạy từ đầu và [kịch bản](tai_lieu/KICH_BAN_BAO_VE.md) để luyện vấn đáp.

## Một lệnh chạy toàn bộ

Chạy `python chay.py --giai-doan tat-ca` từ gốc dự án sau khi cài phụ thuộc. Chế độ mặc định `auto` trong `cau_hinh.yaml` dùng tệp cục bộ hợp lệ và tải phần thiếu từ Drive. Khi demo, mở `ket_qua/nhat_ky.log` để chỉ số tệp theo nguồn. Bản ZIP đầy đủ sẽ ghi `local=17 | drive=0`. Bản clone trống sẽ ghi `local=0 | drive=17`. Sau đó đối chiếu `ket_qua/tom_tat.json` với B2.

## Chọn dữ liệu cho đúng công việc

- **Phi Hùng** kiểm tra 592.598 dòng giá trong kỳ, 149 dòng trùng hoàn toàn, 0 dòng xung đột và 592.449 dòng sau ghép. Đối chiếu số dòng sau ghép trừ 52.075 với số dòng B6. B5 đếm mã chưa khớp, B6 đếm phiên bị loại sau ghép.
- **Nhật và Thảo** chạy cùng cấu hình. Sau bước làm sạch, có thể chạy riêng `phan-tich` và `bieu-do` với bảng sạch và thông tin kiểm tra do pipeline tạo.
- **Khi nộp** chạy `tat-ca` từ dữ liệu thô trong ZIP và đối chiếu kết quả.

## Tái hiện các phép kiểm trong báo cáo

| Câu hỏi | Cách đọc kết quả trong ket_qua/doi_chieu |
|---|---|
| Vì sao nói 63 trong 85 mã? | Cộng hai hàng bất động sản 35 và 28 trong phan_nhom_theo_nhan_mendeley.csv của nhóm chi_hugging_face. |
| Sáu mã ít phiên có ảnh hưởng gì? | Xem cột excluded trong doi_chieu_theo_ma.csv và hai hiệu trong bo_dong_thoi.csv. Danh sách nằm trong YAML. Đây là phép thử sau khi xem dữ liệu. |
| Đảo dấu có do thay đổi tập mã? | Trong du_cac_quy.csv, lấy ca_hai trừ chi_mot theo từng quý trên tập 9 và 15 mã. Quý III/2022 được −2,671 điểm phần trăm, quý IV được +2,214. |
| Trung vị bằng 0 có nghĩa mọi phiên đều bằng 0? | So zero_sessions với sessions trong upcom_2022q4_theo_ma.csv. PBT có 7/7 phiên bằng 0. |

## Trước khi bảo vệ

Đối chiếu [hai lượt chạy ngoại tuyến đã lưu](tai_lieu/KIEM_CHUNG_NOP.json), bảng phân công và lịch sử Git thật. Kiểm tra lại thuyết trình 10 phút với đủ bốn người, mỗi người tự làm bài sửa mã trong kịch bản và kiểm thử. Phần này phải thực hiện trực tiếp. Lịch sử hiện tại chưa chứng minh được đóng góp đều bốn tuần của từng thành viên.

## Đối chiếu trước khi trình bày

| Slide | Báo cáo | Bằng chứng trong lần chạy |
|---|---|---|
| 2–3 | §1–2, §6 | B1, B3 và B7. AAV thuộc Chỉ một, ABB thuộc Cả hai. |
| 4–6 | §3–4, §11 | Nhật ký, B5, B6 và ví dụ tính tay. |
| 7–8 | §5, §7–8 | B2 và B4. Phân biệt −3,0953 theo mã với −0,7044 khi gộp phiên. |
| 9–11 | §9–10 | B8 và `du_cac_quy.csv`. Quý cuối tăng lên +2,2139 điểm phần trăm ngay cả khi giữ cố định 24 mã. |
| 10, 12 | §6.1, phụ lục B | B2 so nhóm tách biệt. `so_sanh_danh_muc.csv` so hai danh mục có mã chung. Trên UPCoM, 10 + 24 − 9 = 25 mã. |

Các tệp JSON kiểm chứng ghi lại từng lần chạy. [Bản V2](tai_lieu/KIEM_CHUNG_V2.json) ghi 62 ca tại commit `11a2cad`. [Bản kiểm tra nộp](tai_lieu/KIEM_CHUNG_NOP.json) ghi 70 ca. [Kiểm tra Drive](tai_lieu/KIEM_CHUNG_DRIVE.json) ghi riêng luồng nhận dữ liệu. Khi demo, đối chiếu tệp vừa sinh với bảng, không dùng thời gian cũ làm thời gian hiện tại.

## Cách đọc bảng phân công

Số commit theo `git shortlog -sn --no-merges HEAD`. Số liệu bao gồm các commit tích hợp mã, tài liệu V2, luồng Drive và kiểm tra theo đề có AI hỗ trợ trên tài khoản hdmathacp2006. MSSV, họ tên và vai trò theo trang bìa slide của nhóm.

## Kiểm chứng phiên bản hiện tại

Bản hiện tại có 72 ca, gồm hai ca mới trong `tests/test_phan_tich.py`. Khi diễn tập trang 8, dùng B9 để kiểm tra bỏ từng mã và `bo_dong_thoi.csv` để kiểm tra bỏ sáu mã cùng lúc. Trên trang 10, mở `tom_tat.json` và chỉ hai khóa `chenh_dpt_upcom` và `chenh_nguon_dpt_upcom`. Hiệu đầu là −3,0953, hiệu sau là −0,4490 điểm phần trăm.

Hai lượt chạy ngoại tuyến từ dữ liệu gốc trong hai thư mục mới mất 95,261 và 74,806 giây. Cả hai cùng khớp 17 mã băm đầu vào và 22 đầu ra đã lưu ở bản V2. Bảng so sánh danh mục mới khớp từng byte giữa hai lượt. Hai tệp JSON tóm tắt chỉ khác thời gian chạy.
