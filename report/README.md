# Báo cáo nộp bài

## Người nộp

- Họ tên và MSSV: **Hồ Quốc Toản — 2A202603668**
- Lớp: **L3A**
- Hình thức: **Cá nhân**
- Domain: hỏi đáp về đồ dùng, học tập, sở thích và nguyện vọng thực tập của Danh, Phúc, Trường và Toản.

## Video demo

Dài 1–2 phút, có đủ: một câu trả lời đúng, một câu ngoài phạm vi bị từ chối, một lần ngắt lời bot.
Đặt quyền *Bất kỳ ai có đường liên kết đều xem được*.

Link video: https://drive.google.com/file/d/1qfvslxJKnTKKzCbz3z_x6zniuscsyf8g/view?usp=sharing

Nội dung video (1 phút 16 giây): trả lời đúng “Bình nước của Danh màu đỏ”, từ chối câu ngoài phạm vi “Trường thích ăn gì”, và ngắt lời bot khi đang đọc nguyện vọng (nhật ký ghi `interrupted=True`). Video có thêm vài câu hỏi ngoài kịch bản; bộ 18 câu được đánh giá riêng trong `docs/EVALUATION.md`.

Kịch bản và ba tình huống cần có: [`DEMO.md`](DEMO.md).

## Khai báo sử dụng AI

| Công cụ | Dùng cho phần nào |
| --- | --- |
| ChatGPT / Codex | Hỗ trợ cài đặt, đổi LLM sang GPT-6 Luna, đồng bộ FAQ/eval, chỉnh ngưỡng truy xuất, xây dựng công cụ đo CP4/CP5, Việt hóa giao diện, kiểm tra lỗi và soạn tài liệu dựa trên nhật ký thật |
| OpenAI API | STT `gpt-4o-transcribe`, LLM `gpt-6-luna`, TTS `gpt-realtime-2.1-mini` trong voice agent |

Người nộp tự nói thử và nhận xét trải nghiệm. Số đo latency lấy từ sự kiện Pipecat;
phần nào chưa có bằng chứng được ghi rõ chưa đánh giá, không tạo số liệu thay thế.
