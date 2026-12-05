# Session: Câu hỏi Khám phá, ảnh có nguồn và hộp nguồn

- Ngày: 2026-12-02 (kéo sang 03/12) · Phạm vi: Frontend + Backend + Tài liệu
- Bản đầy đủ (709 dòng) trong lịch sử Git; chi tiết kỹ thuật ở `docs/answer-images.md`, `docs/image-catalog.md`.

## Đã làm

- Thêm 24 câu gợi ý (gồm câu hỏi vị trí) vào 8 ô Khám phá.
- Ảnh trong câu trả lời (nhánh `codex/answer-images`, bước 1–7): thu/duyệt ảnh, lưu và phục vụ ảnh, gắn ảnh vào response chat, gallery. 1.204/1.211 đích tám nhóm có ảnh (7 ngoại lệ); sau đó thêm 391 ánh xạ cho 246 đích ngoài tám ô → tổng 1.450/1.582 đích có ảnh. Ảnh vị trí chưa làm vì chưa có nguồn xác minh.
- Log chẩn đoán an toàn cho lỗi 502 (bước 1).
- UI: ẩn dòng ghi công ảnh; bấm `[n]` mở hộp nguồn, bấm ngoài/Escape đóng, bỏ nút × và mục Nguồn tham khảo lặp; hiện toàn bộ ảnh, bỏ Xem thêm/Thu gọn.
- Fire Keeper tự xưng tôi/người.
- Commit và fast-forward develop đến `1f0d5c7`, xóa nhánh `codex/answer-images` bằng `-d`.
- Tư vấn chọn API/chi phí khi nhiều người dùng (chỉ tư vấn, không đổi cấu hình).

## Kiểm tra

455 unit / 11 integration / 13 web test, build, browser hai môi trường và 24 ca runtime HTTP giả đạt.

## Còn dở

Ảnh vị trí cần nguồn xác minh; sửa đầu ra 502 theo log mới.
