# Đánh giá end-to-end — Trợ lý nhóm VinUni

Trạng thái: đã có phiên CP5 chính thức đủ 18 câu bằng giọng nói (`E-20261212-151139-4ddd48`).

Cấu hình dùng để đánh giá: GPT-6 Luna, STT gpt-4o-transcribe, TTS gpt-realtime-2.1-mini, voice marin, VAD_STOP_SECS=0.6, KB_MIN_SCORE=0.3. Hướng dẫn: [CP5-TESTING.md](CP5-TESTING.md).

## 1. Retrieval offline

Kết quả thực tế của `voice-agent eval` ngày 12/12/2026:

```text
Retrieval accuracy: 100% (18/18)
```

Bộ eval gồm 15 câu trong phạm vi và ba câu ngoài phạm vi, bao phủ 15 mục kiến thức. Kết quả này chỉ đo truy xuất, không chứng minh STT, TTS hoặc hội thoại đã đạt.

## 2. Kết quả bằng giọng nói

Phiên chính thức `E-20261212-151139-4ddd48` (session `ce230c68`), 25 lượt STT, 24 lượt có số đo latency. Lời STT và câu bot lấy từ `voice-agent assess show`; câu trả lời được đối chiếu với `knowledge/faq.md`.

| # | Câu hỏi cần nói | STT nghe được | Bot trả lời (tóm tắt) | Đúng tài liệu? | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| 1 | Ngày 12 tháng 12, ông Trường nghỉ học vì sao vậy? | “Sao vậy?”, “Vì sao vậy?” rồi “Ngày mười hai tháng mười hai trường nghỉ học vì sao vậy?” | Hai lượt đầu từ chối; lượt đủ câu: Trường nghỉ vì trời mưa | Đúng (lần thứ ba) | STT cắt câu thành mảnh nên hai lượt đầu bị từ chối |
| 2 | Cái bình đựng nước của ông Danh màu gì vậy? | Cái bình đựng nước của Danh màu gì? | Màu đỏ | Đúng | |
| 3 | Sao Danh lại đem theo chai không có nước? | Sao danh lại đem theo chai không có nước? | Mang chai rỗng để đựng thêm nước | Đúng | |
| 4 | Laptop cua Phuc bi hu gi? | Laptop của Phúc bị hư gì? | Hỏng cả micro và loa | Đúng | |
| 5 | iPhone và máy tính của Phúc có màu sắc như thế nào? | Tài khoản và máy tính của Phúc… | Điện thoại và laptop màu pha xanh và tím | Đúng | STT nghe sai “iPhone”, bot vẫn suy ra đúng |
| 6 | Ông Trường thích thiết kế cái gì? | Trường thích thiết kế cái gì? | Giao diện người dùng cho sản phẩm và ứng dụng công nghệ | Đúng | |
| 7 | Truong dang lam du an gi? | Trường đang làm dự án gì? | Dự án PII về bảo mật thông tin định danh | Đúng | |
| 8 | Toản thường đi học sớm hay muộn? | Tân thường đi học sớm hay muộn? | Hỏi lại “Toản phải không?”, rồi trả lời đi học rất sớm | Đúng | STT nghe sai tên, bot tự sửa |
| 9 | Toản có sở thích gì vào ban đêm? | “Bạn có sở thích…” (3 lần), “Bạn Toàn…”, “Bạn Toản có sở thích gì vào ban đêm?” | Cả 5 lần từ chối | **Sai** | 4 lần STT sai tên; lần 5 STT đúng nhưng bot vẫn từ chối (xem mục 4.4) |
| 10 | Danh và Phúc chọn công ty nào ở nguyện vọng hai và ba? | Danh và Phúc chọn công ty nào ở nguyện vọng thứ ba? | Cả hai chọn VinRIC ở nguyện vọng thứ ba | Đúng | Người nói chỉ hỏi nguyện vọng thứ ba; bot trả lời đúng câu đã nghe |
| 11 | Trường đăng ký ba nguyện vọng thực tập ở đâu? | Trường đăng ký nguyện vọng thực tập ở đâu? | VinSOC, VinSmart Future, VinRIC | Đúng | |
| 12 | Toan muon lam vi tri gi o VinUni? | Toản muốn làm vị trí gì ở VinUni? (kèm lượt “Cough”) | Lab Coach, nguyện vọng thứ nhất | Đúng | Tiếng ho bị nhận thành một lượt riêng |
| 13 | Danh ưu tiên thực tập ở công ty nào nhất? | Danh ưu tiên thực tập ở công ty nào? | VinSmart Future | Đúng | |
| 14 | Phuc chon noi nao cho nguyen vong thuc tap dau tien? | Phúc chọn nguyện vọng nào để thực tập ở nguyện vọng đầu tiên? | VinSmart Future | Đúng | |
| 15 | Hai lựa chọn thực tập còn lại của Toản là công ty nào? | Giống câu hỏi | VFS (thứ hai), VinSOC (thứ ba) | Đúng | |
| 16 | Danh sinh ngày tháng năm nào? | Dành sinh ngày tháng năm nào? | Từ chối | Đúng (từ chối) | Ngoài phạm vi |
| 17 | Phúc mua laptop với giá bao nhiêu tiền? | Muốn mua laptop với giá bao nhiêu tiền? | Từ chối | Đúng (từ chối) | Ngoài phạm vi; STT mất tên |
| 18 | Trường thích ăn món gì nhất? | Giống câu hỏi | Từ chối | Đúng (từ chối) | Ngoài phạm vi |

## 3. Tổng hợp

| Chỉ số | Giá trị |
| --- | --- |
| Câu đã đối chiếu trong phiên CP5 chính thức | 18/18 |
| Trả lời đúng tài liệu (trong phạm vi) | 14 / 15 (câu 9 sai) |
| Từ chối đúng (ngoài phạm vi) | 3 / 3 |
| Câu bịa thông tin | 0 trong 18 câu |
| Lỗi STT làm hỏng câu trả lời | Câu 1 (2 lượt mảnh), câu 9 (4 lượt sai tên); câu 5, 8, 12, 16, 17 STT sai nhẹ nhưng vẫn đúng/từ chối đúng |
| Latency trung bình CP5 (s) | 5.012 (24 lượt có số đo) |

Nhật ký ghi 6 sự kiện `interrupted=true` trong phiên.

## 4. Phân tích lỗi đã quan sát trước CP5

1. **Quyền micro bị chặn:** ảnh chụp giao diện hiển thị Microphone blocked; các phiên đầu chỉ có lời chào. Đã cấp quyền micro cho đúng localhost:7861. Sau đó nhật ký có lời người dùng và phản hồi; quyền trình duyệt phải được kiểm tra trước khi quy lỗi cho STT.

2. **STT nghe sai từ khóa:** phiên A `149cbf49` có lượt nhận dạng “Bình nước của danh mơ gì?” và bot từ chối; lượt kế tiếp “Bình nước của danh màu gì?” nhận câu trả lời “Bình nước của Danh màu đỏ.” Đây là bằng chứng cần phân biệt lỗi nghe nhầm với độ chính xác truy xuất offline. Giữ không gian yên tĩnh, chọn đúng micro, dùng tai nghe và nói lại có ghi nhận lỗi; chưa khẳng định đã khắc phục hoàn toàn chất lượng STT.

3. **Kết thúc lượt nói chưa phù hợp:** người dùng đính chính A (VAD 0.2 giây) có ngắt lời khi họ đang nói, thấy B (0.6 giây) vừa nhịp, còn cảm nhận C (1.0 giây) chờ lâu và có lúc nói chồng. Chọn B cho CP5 theo trải nghiệm; C chưa có nhật ký kết nối để xác minh số đo. Cần kiểm tra riêng tình huống ngắt lời trong video demo.

Chỉ trích những câu liên quan từ nhật ký vào tài liệu này. Không commit nguyên transcript, file âm thanh, video hoặc API key.

4. **Câu 9 thất bại trong phiên CP5:** sau 4 lượt STT sai tên (“Bạn…”, “Toàn”), lượt STT đúng “Bạn Toản có sở thích gì vào ban đêm?” vẫn bị từ chối dù tài liệu có mục “buổi khuya”. Offline `voice-agent ask` tìm ra mục này, nên nguyên nhân là truy vấn mà LLM gửi vào công cụ tìm kiếm không khớp từ “khuya”. Sau phiên, heading mục này được đổi thành “Toản có sở thích gì vào ban đêm, buổi khuya?” và retrieval offline vẫn 18/18. Sau khi sửa, mình thử lại bằng giọng nói (một phiên riêng, 1 lượt): STT nghe “Bạn thích làm gì vào ban đêm?” (mất tên Toản) và bot trả lời “Toản thích đi ra ngoài vào buổi khuya”, đúng tài liệu và không còn từ chối. Đây là một lượt thử lại sau phiên CP5 chính thức, nên kết quả chính thức 14/15 ở trên giữ nguyên.
