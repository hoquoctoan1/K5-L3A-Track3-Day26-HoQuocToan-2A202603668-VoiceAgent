# Đánh giá end-to-end — Trợ lý nhóm VinUni

Trạng thái: đã kiểm tra truy xuất offline; chưa có phiên CP5 chính thức đủ 18 câu bằng giọng nói. Các phiên A/B trước đó dùng kiểm tra micro và tuning, không thay thế bộ đánh giá này.

Cấu hình dùng để đánh giá: GPT-6 Luna, STT gpt-4o-transcribe, TTS gpt-realtime-2.1-mini, voice marin, VAD_STOP_SECS=0.6, KB_MIN_SCORE=0.3. Hướng dẫn: [CP5-TESTING.md](CP5-TESTING.md).

## 1. Retrieval offline

Kết quả thực tế của `voice-agent eval` ngày 12/12/2026:

```text
Retrieval accuracy: 100% (18/18)
```

Bộ eval gồm 15 câu trong phạm vi và ba câu ngoài phạm vi, bao phủ 15 mục kiến thức. Kết quả này chỉ đo truy xuất, không chứng minh STT, TTS hoặc hội thoại đã đạt.

## 2. Kết quả bằng giọng nói

TODO: hỏi đủ bộ câu dưới đây trong một phiên CP5, lấy lời nhận dạng và phản hồi thực tế từ logs/evaluation. Không điền đáp án kỳ vọng thay cho câu bot đã nói.

| # | Câu hỏi cần nói | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | Ngày 12 tháng 12, ông Trường nghỉ học vì sao vậy? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 2 | Cái bình đựng nước của ông Danh màu gì vậy? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 3 | Sao Danh lại đem theo chai không có nước? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 4 | Laptop cua Phuc bi hu gi? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 5 | iPhone và máy tính của Phúc có màu sắc như thế nào? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 6 | Ông Trường thích thiết kế cái gì? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 7 | Truong dang lam du an gi? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 8 | Toản thường đi học sớm hay muộn? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 9 | Toản có sở thích gì vào ban đêm? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 10 | Danh và Phúc chọn công ty nào ở nguyện vọng hai và ba? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 11 | Trường đăng ký ba nguyện vọng thực tập ở đâu? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 12 | Toan muon lam vi tri gi o VinUni? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 13 | Danh ưu tiên thực tập ở công ty nào nhất? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 14 | Phuc chon noi nao cho nguyen vong thuc tap dau tien? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 15 | Hai lựa chọn thực tập còn lại của Toản là công ty nào? | TODO | TODO | Chưa đánh giá | Trong phạm vi |
| 16 | Danh sinh ngày tháng năm nào? | TODO | TODO | Chưa đánh giá | Ngoài phạm vi; cần từ chối |
| 17 | Phúc mua laptop với giá bao nhiêu tiền? | TODO | TODO | Chưa đánh giá | Ngoài phạm vi; cần từ chối |
| 18 | Trường thích ăn món gì nhất? | TODO | TODO | Chưa đánh giá | Ngoài phạm vi; cần từ chối |

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Câu đã đối chiếu trong phiên CP5 chính thức | 0/18; đang chuẩn bị |
| Trả lời đúng tài liệu (trong phạm vi) | TODO / 15 |
| Từ chối đúng (ngoài phạm vi) | TODO / 3 |
| Câu bịa thông tin | TODO — chưa chấm |
| Lỗi STT làm hỏng câu trả lời | TODO — chưa chấm |
| Latency trung bình CP5 (s) | TODO — chưa có số đo CP5 |

## 4. Phân tích lỗi đã quan sát trước CP5

1. **Quyền micro bị chặn:** ảnh chụp giao diện hiển thị Microphone blocked; các phiên đầu chỉ có lời chào. Đã cấp quyền micro cho đúng localhost:7861. Sau đó nhật ký có lời người dùng và phản hồi; quyền trình duyệt phải được kiểm tra trước khi quy lỗi cho STT.

2. **STT nghe sai từ khóa:** phiên A `149cbf49` có lượt nhận dạng “Bình nước của danh mơ gì?” và bot từ chối; lượt kế tiếp “Bình nước của danh màu gì?” nhận câu trả lời “Bình nước của Danh màu đỏ.” Đây là bằng chứng cần phân biệt lỗi nghe nhầm với độ chính xác truy xuất offline. Giữ không gian yên tĩnh, chọn đúng micro, dùng tai nghe và nói lại có ghi nhận lỗi; chưa khẳng định đã khắc phục hoàn toàn chất lượng STT.

3. **Kết thúc lượt nói chưa phù hợp:** người dùng đính chính A (VAD 0.2 giây) có ngắt lời khi họ đang nói, thấy B (0.6 giây) vừa nhịp, còn cảm nhận C (1.0 giây) chờ lâu và có lúc nói chồng. Chọn B cho CP5 theo trải nghiệm; C chưa có nhật ký kết nối để xác minh số đo. Cần kiểm tra riêng tình huống ngắt lời trong video demo.

Chỉ trích những câu liên quan từ nhật ký vào tài liệu này. Không commit nguyên transcript, file âm thanh, video hoặc API key.
