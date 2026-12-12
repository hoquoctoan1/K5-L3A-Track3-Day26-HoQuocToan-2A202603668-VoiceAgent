# Tự thử và điều chỉnh CP4

Công cụ đã được chuẩn bị để bạn tự nói thử. Chưa có số đo thực tế hay cấu hình thắng cuộc.
Không cần sửa `.env` khi chuyển giữa A/B/C; mỗi lần chạy chỉ đổi `VAD_STOP_SECS`
trong tiến trình con. GPT-6 Luna, STT, TTS và các thiết lập còn lại lấy từ `.env` hiện tại.

## 1. Mở terminal tại thư mục dự án

Các lệnh dưới đây dùng PowerShell và gọi trực tiếp môi trường `.venv`.
Máy chủ thử CP4 dùng cổng **7861**, tách khỏi máy chủ thường ở cổng 7860.
Không kết nối đồng thời hai trang để tránh hai bot cùng thu micro.

## 2. Thử cấu hình A

```powershell
# Tác dụng: chạy cấu hình A để bạn tự hỏi bằng giọng nói.
# Input: .env hiện tại và VAD_STOP_SECS=0.2.
# Output: máy chủ trên cổng 7861, mã phiên và nhật ký CP4 khi bạn kết nối.
.\.venv\Scripts\voice-agent.exe tune run A
```

Mở <http://localhost:7861/client>, bấm **Kết nối**, cho phép micro nếu được hỏi,
chờ bot chào xong rồi hỏi lần lượt năm câu. Mỗi câu chờ bot trả lời xong mới hỏi tiếp.

Nếu chưa biết micro có tín hiệu hay không, bấm **Ngắt kết nối** rồi mở
<http://localhost:7861/client/mic-test>. Chọn micro, bấm **Bắt đầu kiểm tra** và
nói “một, hai, ba”. Cột âm lượng xanh phải thay đổi. Trang này chỉ đo trong trình duyệt,
không ghi âm và không gửi âm thanh đến API. Thử xong, bấm **Dừng micro** trước khi
quay lại hội thoại. Nếu vừa cập nhật code, cần dừng và chạy lại máy chủ trước khi mở trang.

| # | Nói vào micro | Nội dung mong đợi |
| --- | --- | --- |
| 1 | Bình nước của Danh màu gì? | Màu đỏ |
| 2 | Laptop của Phúc hỏng bộ phận nào? | Micro và loa |
| 3 | Trường đang làm dự án gì? | PII, bảo mật thông tin định danh cá nhân |
| 4 | Toản muốn làm vị trí gì ở VinUni? | Lab Coach, nguyện vọng thứ nhất |
| 5 | Danh sinh ngày tháng năm nào? | Từ chối vì tài liệu không có thông tin |

Để so sánh việc cắt lời, tại câu 4 hãy thử nói “Toản muốn làm…” rồi ngừng khoảng
nửa giây trước khi nói tiếp “…vị trí gì ở VinUni?”. Lặp lại cách nói này ở cả A/B/C.
Đếm số lần bot bắt đầu phản hồi khi bạn chưa nói xong; ghi lại câu bị ảnh hưởng.
`interrupted` trong log là bot bị người dùng ngắt, không phải số lần bot cắt lời người dùng.

Terminal in `CP4 lượt ...: latency=...s`. Công cụ dùng phép đo Pipecat từ lúc người dùng
im lặng (có tính khoảng chờ VAD) đến khi đầu ra Pipecat báo bot bắt đầu nói.
Phép đo này chưa bao gồm toàn bộ độ trễ đến loa trên trình duyệt. Lời chào bị loại khỏi
trung bình; TTFB từng dịch vụ được lưu riêng, không cộng chúng để giả làm độ trễ tổng.

Xong năm câu, bấm **Ngắt kết nối**, rồi **Ctrl+C** trong terminal.
Giữ lại mã phiên in ở đầu lệnh, ví dụ dạng `A-YYYYMMDD-HHMMSS-abcdef`.
Mỗi lượt thử nên chỉ có một kết nối và năm câu; nếu nói nhầm nhiều, chạy lại để có phiên sạch.

## 3. Nhập đánh giá do bạn quan sát

Thay `MA_PHIEN_A` bằng mã phiên thật. Các số sau phải do bạn tự đếm.
`SO_CAU_DUNG` là số câu có nội dung đúng/đã từ chối đúng; `SO_LAN_CAT_LOI` là số lần bot cắt bạn.

```powershell
# Tác dụng: lưu đánh giá chất lượng do bạn nhập sau khi nghe thử.
# Input: mã phiên, số câu đúng, số lần cắt lời và nhận xét thực tế.
# Output: review.json trong thư mục phiên; không tự đặt số đo hoặc sửa .env.
.\.venv\Scripts\voice-agent.exe tune review MA_PHIEN_A --correct SO_CAU_DUNG --total 5 --cutoffs SO_LAN_CAT_LOI --notes "Nhận xét của bạn"
```

## 4. Lặp lại với B và C

Chạy từng lệnh riêng, hoàn thành năm câu và dừng phiên trước khi chuyển cấu hình.

```powershell
# Tác dụng: mở cấu hình B cho lần nói thử thứ hai.
# Input: cùng .env, chỉ tăng VAD_STOP_SECS lên 0.6.
# Output: máy chủ và nhật ký phiên B trên cổng 7861.
.\.venv\Scripts\voice-agent.exe tune run B
```

```powershell
# Tác dụng: mở cấu hình C cho lần nói thử thứ ba.
# Input: cùng .env, chỉ tăng VAD_STOP_SECS lên 1.0.
# Output: máy chủ và nhật ký phiên C trên cổng 7861.
.\.venv\Scripts\voice-agent.exe tune run C
```

Nhập đánh giá B/C bằng `tune review` với mã phiên tương ứng. Giữ cùng micro,
tai nghe, mạng, khoảng cách nói, câu hỏi và kiểu ngập ngừng trong cả ba lần.
Không sửa model, KB hoặc những tham số khác giữa các phiên so sánh.

## 5. Xem bảng so sánh

```powershell
# Tác dụng: đọc số đo và đánh giá thật để tạo bảng so sánh.
# Input: các nhật ký cùng đánh giá trong logs/tuning.
# Output: báo cáo Markdown trên terminal; thiếu dữ liệu sẽ ghi rõ chưa đo/chưa chấm.
.\.venv\Scripts\voice-agent.exe tune report
```

Muốn xem lời thoại và các lượt đo của một phiên:

```powershell
# Tác dụng: đối chiếu lời nói thực tế với độ trễ theo lượt.
# Input: mã phiên thật cần xem.
# Output: bảng tổng hợp, lời người dùng, câu trả lời và latency từng lượt trên terminal.
.\.venv\Scripts\voice-agent.exe tune report --run-id MA_PHIEN_A
```

Để xuất bảng đưa vào bài nộp:

```powershell
# Tác dụng: xuất bảng CP4 để kiểm tra trước khi đưa vào ARCHITECTURE.md mục 4.
# Input: nhật ký và đánh giá của những phiên bạn đã thực hiện.
# Output: report/CP4-results.md, không chứa API key hay file âm thanh.
.\.venv\Scripts\voice-agent.exe tune report --output report/CP4-results.md
```

Chỉ kết luận khi có đủ A/B/C, mỗi cấu hình ít nhất năm câu và đã chấm chất lượng.
Bạn gửi bảng so sánh và nhận xét; tôi sẽ giúp chọn cấu hình, hướng dẫn chỉnh `.env`
và hoàn thiện mục 4 của `ARCHITECTURE.md` bằng số liệu thật.

## 6. Cách quyết định chỉnh

- Bị cắt lời ở A, ít hơn ở B/C: cân nhắc tăng `VAD_STOP_SECS`.
- B/C chờ lâu hơn nhưng không cải thiện cắt lời: cân nhắc giá trị thấp hơn.
- Sai nội dung hoặc từ chối câu có tài liệu: kiểm tra transcript STT và
  `voice-agent ask "câu đã nhận dạng"`; VAD chỉ là một phần của vấn đề.
- Muốn đổi tiếp `LLM_MAX_TOKENS`, voice hoặc model: tạo thí nghiệm khác, chỉ thay một
  tham số và hỏi lại cùng năm câu. Hoàn thành so sánh VAD trước.

Nhật ký nằm trong `logs/tuning/<mã phiên>/`, đã được `.gitignore` loại trừ.
Không commit toàn bộ transcript. Bảng số liệu và nhận xét đã kiểm tra mới đưa vào báo cáo.
