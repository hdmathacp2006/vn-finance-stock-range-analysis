# Bàn giao nhóm 21 · finance-v2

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

Đối chiếu [bằng chứng chạy V2](tai_lieu/KIEM_CHUNG_V2.json), bảng phân công và lịch sử Git thật. Kiểm tra lại thuyết trình 10 phút với đủ bốn người, mỗi người tự làm bài sửa mã trong kịch bản và kiểm thử. Phần này phải thực hiện trực tiếp. Lịch sử hiện tại chưa chứng minh được đóng góp đều bốn tuần của từng thành viên.
