# Thực hiện CP5

Cấu hình đánh giá: B, `VAD_STOP_SECS=0.6`, LLM `gpt-6-luna`. CP4 vẫn còn thiếu số đo C
và bộ năm câu chung; đánh giá CP5 không tự hoàn tất những bằng chứng còn thiếu của CP4.

## Chạy đánh giá giọng nói

```powershell
# Tác dụng: mở phiên đánh giá đủ bộ câu hỏi bằng micro.
# Input: .env đã chọn cấu hình B và eval/questions.json hiện tại.
# Output: máy chủ cổng 7861, mã E và nhật ký riêng dưới logs/evaluation.
.\.venv\Scripts\voice-agent.exe assess run
```

Mở <http://localhost:7861/client/cp5>; bên trái là câu hỏi, bên phải là hội thoại.
Bấm **Kết nối**, chờ bot chào xong rồi nói từng câu hiển thị.
Bộ hiện tại có **18 câu**, gồm 15 câu có thông tin và ba câu ngoài phạm vi.
Câu viết không dấu trong tệp eval vẫn đọc thành tiếng Việt bình thường.

Mỗi câu chờ bot trả lời xong mới hỏi tiếp; trong lần đánh giá này hạn chế nói chuyện nền
hoặc thử “alo” xen giữa. Nếu nghe sai, ghi lại số câu và nói lại, không xóa kết quả lỗi.
Xong toàn bộ câu, bấm **Ngắt kết nối** và báo đã thử xong để đối chiếu nhật ký.

```powershell
# Tác dụng: đọc lời nói, câu trả lời và độ trễ của phiên thật.
# Input: mã phiên E được in khi khởi chạy.
# Output: bằng chứng trên terminal; không tự gán điểm đúng/sai.
.\.venv\Scripts\voice-agent.exe assess show MA_PHIEN_E
```

Từ bằng chứng đó cập nhật từng dòng trong `docs/EVALUATION.md`, tính đúng/tổng cho 15 câu
trong phạm vi và ba câu ngoài phạm vi, thống kê lỗi STT, bịa thông tin và latency thật.

## Video và nộp bài

Quay theo [`report/DEMO.md`](../report/DEMO.md). Video là một phiên riêng để minh họa
trả lời đúng, từ chối và ngắt lời, không dùng số lượt trong video để thay kết quả 18 câu.

Trước khi nộp chạy Ruff, pytest và `voice-agent submission-check`. Những chỗ còn `TODO`
phải được điền bằng kết quả thật. Link video Google Drive phải xem được trước khi dán vào báo cáo.
