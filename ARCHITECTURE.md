# Voice Agent Architecture Record

Team cập nhật tài liệu này cùng source. Ghi quyết định kiểm chứng được (số liệu, file, lệnh),
không ghi API key. `voice-agent submission-check` fail nếu còn dấu nhắc việc chưa xử lý.

> 👀 Xem bài mẫu đã điền đầy đủ, có sơ đồ và biểu đồ: [`ARCHITECTURE.example.md`](docs/examples/ARCHITECTURE.example.md)

## 1. System overview

Mô tả luồng từ âm thanh người dùng đến âm thanh trả lời, gồm transport, VAD, STT, LLM, tool,
TTS và nơi ghi transcript. Sửa sơ đồ nếu bạn thay đổi pipeline.

```text
Mic ─► WebRTC ─► VAD ─► STT ─► LLM ◄──► search_knowledge
                                │
Loa ◄── WebRTC ◄──────── TTS ◄──┘
```

Domain: hỏi đáp về nhóm học viên VinUni gồm Danh, Phúc, Trường và Toản. Người dùng mục tiêu
là người cần tra cứu những thông tin nhóm đã ghi nhận về đồ dùng, hoạt động học tập,
sở thích và nguyện vọng thực tập. Không mở rộng sang ngày sinh, giá thiết bị hay món ăn
nếu tài liệu không có dữ liệu.

Trình duyệt gửi âm thanh qua SmallWebRTC. Bộ phát hiện giọng nói (VAD) và bộ xác định
lượt nói quyết định thời điểm chuyển đoạn âm thanh sang nhận dạng giọng nói (STT).
LLM tra cứu `search_knowledge`, tạo câu trả lời ngắn và gửi sang tổng hợp giọng nói (TTS).
Hội thoại được ghi ở `logs/transcript-*.jsonl`; CP4 và CP5 có nhật ký số đo riêng trong
`logs/tuning/` và `logs/evaluation/`.

## 2. Thành phần và cấu hình chốt

| Thành phần | Provider / model | Tham số chính | Lý do chọn |
| --- | --- | --- | --- |
| STT | OpenAI / `gpt-4o-transcribe` | `AGENT_LANGUAGE=vi` | Đã nhận dạng được câu tiếng Việt trong phiên thử; vẫn cần đánh giá lỗi nghe nhầm |
| LLM | OpenAI / `gpt-6-luna` | temperature 0.3; max completion tokens 300; reasoning effort `none` | Model theo lựa chọn người dùng; chế độ `none` tương thích gọi công cụ qua Chat Completions |
| TTS | OpenAI / `gpt-realtime-2.1-mini` | voice `marin`; speed 1.0; chỉ dẫn đọc tiếng Việt | Đã phát câu trả lời trong phiên thử thực tế |
| VAD / turn-taking | Silero VAD / Pipecat smart-turn | stop 0.6 giây; confidence 0.7; cho phép ngắt lời | Dùng cấu hình B cho CP5 theo phản hồi người dùng là vừa nhịp nói |
| Knowledge base | `knowledge/faq.md`, 15 mục từ ghi chú nhóm | `KB_TOP_K=3`, `KB_MIN_SCORE=0.3` | Truy xuất offline đạt 18/18 câu ở lần kiểm tra hiện tại |

## 3. Grounding và an toàn

`build_system_prompt` yêu cầu trả lời bằng tiếng Việt, tối đa ba câu ngắn, phù hợp để đọc
thành tiếng và không dùng Markdown. Với câu hỏi kiến thức, LLM phải gọi `search_knowledge`
và chỉ sử dụng thông tin công cụ trả về. Công cụ tìm kiếm theo từ khóa đã chuẩn hóa dấu
tiếng Việt, trả tối đa ba kết quả có điểm từ 0.3.

Khi `found=false`, prompt yêu cầu nói “Xin lỗi, mình chưa có thông tin này trong tài liệu.”
và gợi ý chủ đề phù hợp. Câu chào hoặc yêu cầu làm rõ không cần tra cứu. Đây là ràng buộc
bằng prompt và công cụ; chưa có tầng kiểm duyệt từng phát biểu ở đầu ra.

API key chỉ nằm trong `.env`, được Git bỏ qua. Metadata thử nghiệm chỉ ghi những trường
cấu hình công khai. Không ghi âm thanh vào transcript, không đưa toàn bộ transcript hoặc
video vào Git; báo cáo chỉ trích những đoạn cần thiết đã kiểm tra.

## 4. Thí nghiệm tuning

Trạng thái: đã có số đo thử sơ bộ và nhận xét người dùng của A/B; đã nhận cảm nhận về C
nhưng chưa có nhật ký kết nối C để đối chiếu số đo.
Nhận xét A đã được người dùng đính chính: **bot có ngắt lời khi người dùng đang nói**;
chưa xác định số lần. Nhận xét này thay thế thông tin trước đó là không bị cắt lời.
Hướng dẫn thao tác và cách ghi số đo thật: [`docs/CP4-TESTING.md`](docs/CP4-TESTING.md).
Ba cấu hình đầu tiên chỉ đổi `VAD_STOP_SECS`: A = 0.2, B = 0.6, C = 1.0 giây.
Sau khi thử, dùng `voice-agent tune report` để lấy bảng, rồi cập nhật số liệu và kết luận dưới đây.

Đo latency = từ lúc ngừng nói đến lúc nghe tiếng đầu tiên của bot (bấm giờ hoặc đọc TTFB
trong log). Mỗi cấu hình hỏi cùng ≥ 5 câu.

| # | Thay đổi so với baseline | Latency TB (s) | Số lần bị cắt lời | Đúng / tổng | Nhận xét |
| --- | --- | ---: | ---: | ---: | --- |
| A | `VAD_STOP_SECS=0.2` (phiên `A-20261212-161846-55121f`, đúng 5 câu CP4) | 4.153 | 0 (theo người dùng quan sát ở câu 4) | 3/5 | 7 lượt có số đo vì câu 3 và câu 5 phải nói lại; câu 3 và câu 4 STT nghe sai (“Dượng đang làm để gán gì”, “Tao muốn làm”) nên bot từ chối nhầm; câu 3 nói lại mới đúng |
| B | `VAD_STOP_SECS=0.6` (thử sơ bộ) | 5.641 | Chưa xác nhận | Chưa chấm | Người dùng thấy vừa nhịp nói, sau khi dứt câu không phải chờ lâu; 5 lượt có số đo, chưa thử đủ bộ 5 câu chung |
| C | `VAD_STOP_SECS=1.0` (phiên `C-20261212-160955-1b08e9`, đúng 5 câu CP4) | 6.345 | 0 (câu 4 ngừng nửa giây giữa chừng, bot vẫn chờ) | 5/5 | Cả 5 câu đúng, gồm 1 câu từ chối đúng; câu 4 STT nghe “Tổng muốn làm” nhưng bot vẫn trả lời đúng Lab Coach. 5 lượt có số đo (4.74–8.61 s) |
Kết luận dùng cho CP5: chọn **B, `VAD_STOP_SECS=0.6`** theo cảm nhận trực tiếp của người dùng.
A bị ngắt lời khi người dùng còn nói. Người dùng thấy B vừa nhịp, còn C có cảm giác phải chờ
và có lúc hai bên cùng nói. Các số trung bình A/B ở trên lấy từ những lượt thử sơ bộ khác câu
hỏi, vì vậy không dùng chúng để kết luận B nhanh hơn A trong một thí nghiệm có kiểm soát.

Cập nhật: A cũng đã được đo đúng bộ năm câu CP4 (latency 4.153 s trên 7 lượt, 3/5 đúng, 0 lần cắt lời); cả hai lỗi ở A là STT nghe sai, không phải truy xuất. Hạn chế: A và C được đo đúng bộ năm câu CP4 (C: 6.345 s, 5/5 đúng, 0 lần cắt lời), còn B vẫn là lần thử sơ bộ khác câu hỏi, nên chưa so sánh trực tiếp được cả ba cấu hình. Latency tăng theo VAD (A 4.153 s, B 5.641 s, C 6.345 s), phù hợp với việc VAD dài cộng thêm khoảng chờ cố định; tuy nhiên B đo trên các câu khác nên chỉ xem là xu hướng. Cả ba phiên đều không bị cắt lời ở câu 4 theo quan sát của người dùng, và lỗi của A đến từ STT chứ không phải do VAD ngắn. Chọn B vẫn dựa chủ yếu trên cảm nhận trực tiếp, chưa phải thí nghiệm có kiểm soát.

## 5. Failure policy

| Tình huống | Hành vi mong muốn | Đã kiểm tra? |
| --- | --- | --- |
| Câu hỏi ngoài tài liệu | Từ chối lịch sự, gợi ý chủ đề khác | Đã thấy bot từ chối câu ngày sinh của Danh ở phiên B; cần đủ ba câu CP5 |
| STT nghe sai / câu mơ hồ | Hỏi lại một câu ngắn | Đã có hỏi lại khi nghe không rõ; cũng có lỗi nghe sai dẫn tới từ chối nhầm |
| Người dùng ngắt lời | Dừng phát phản hồi hiện tại và nghe câu mới khi `ALLOW_INTERRUPTIONS=true` | Nhật ký có `interrupted=true`; cần video minh chứng và kiểm tra trải nghiệm nói chồng |
| Provider lỗi 401/429/timeout | Ghi lỗi và để người vận hành kiểm tra key, quota hoặc mạng | Chưa thử gây lỗi có kiểm soát |
| Người dùng im lặng lâu | Không suy đoán câu hỏi từ tiếng nền, chờ người dùng | Chưa đánh giá riêng; phiên thử có nhận dạng tiếng nền không liên quan |

## 6. Reproducibility

Môi trường đã quan sát: Windows, Intel Core i5-8250U, Python 3.14.7, `pipecat-ai` 1.18.0,
micro Realtek High Definition Audio và trình duyệt Chrome. Kết nối API qua Internet;
chưa đo riêng băng thông hoặc RTT mạng. Model và tham số dùng cho CP5 được ghi ở mục 2.

Khởi chạy đánh giá: `.venv\Scripts\voice-agent.exe assess run` rồi mở
`http://localhost:7861/client/`, cho phép micro và hỏi đủ 18 câu in ở terminal.
Mã phiên E và cấu hình, hash bộ eval, lời STT, câu trả lời, độ trễ được lưu riêng dưới
`logs/evaluation/<mã phiên>/`. Đọc bằng chứng bằng `voice-agent assess show <mã phiên>`.
Lệnh offline `voice-agent eval` không đo chất lượng âm thanh hoặc độ trễ hội thoại.
