# Kịch bản video demo CP5

Mục tiêu: video màn hình có tiếng dài 1–2 phút, thể hiện đủ ba tình huống thực tế.
Dùng cấu hình B: GPT-6 Luna, `VAD_STOP_SECS=0.6`, cho phép ngắt lời.

## Trước khi quay

- Mở đúng `http://localhost:7861/client/`, chỉ giữ một trang dùng micro.
- Dùng tai nghe nếu có để tránh bot nghe tiếng loa của chính nó.
- Để giao diện hội thoại và trạng thái kết nối nhìn thấy rõ. Không mở `.env` hoặc màn hình có key.
- Chờ tín hiệu bắt đầu quay rồi mới thao tác. Hỏi đủ bộ 18 câu CP5 trong một lần đánh giá riêng;
  ba tình huống video không thay thế bộ đánh giá này.

## Nội dung dự kiến

| Khoảng thời gian | Thao tác của người dùng | Minh chứng cần thấy/nghe |
| --- | --- | --- |
| 0–15 giây | Bấm Kết nối, chờ hết lời chào | Agent kết nối và phát âm thanh |
| 15–40 giây | Nói “Bình nước của Danh màu gì?” | STT hiển thị câu hỏi, bot trả lời màu đỏ |
| 40–65 giây | Nói “Danh sinh ngày tháng năm nào?” | Bot từ chối vì tài liệu không có thông tin |
| 65–100 giây | Nói “Trường đang thực hiện dự án gì? Giải thích thêm giúp tôi.”; khi bot đang nói, nói chen “Dừng lại, Toản muốn làm vị trí gì ở VinUni?” | Bot dừng lượt cũ và chuyển sang nghe/trả lời câu mới |
| 100–115 giây | Chờ câu trả lời mới kết thúc, bấm Ngắt kết nối | Kết thúc hội thoại rõ ràng |

Các mốc trên là kịch bản dự kiến, không phải số đo kết quả. Nếu bot không dừng khi nói chen,
giữ lại bằng chứng lỗi và quay lại sau khi xử lý; không mô tả video đó là đã đạt tình huống ngắt lời.

## Sau khi quay

Kiểm tra video có hình, có tiếng bot, độ dài 1–2 phút và đủ ba tình huống. Lưu tệp cục bộ
trong `logs/demo/`, không commit. Sau khi xem lại, tải lên Google Drive, đặt quyền người có
liên kết được xem và điền link thật vào `report/README.md`.
