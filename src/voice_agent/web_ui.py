"""Việt hóa nhãn của Pipecat UI khi phục vụ, không sửa tệp trong site-packages."""

from __future__ import annotations

import html
import json
import re
from functools import lru_cache
from pathlib import Path

from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, HTMLResponse, Response
from starlette.staticfiles import StaticFiles

from .config import PROJECT_ROOT
from .evaluation import load_cases

# Tác dụng: cung cấp bản dịch cho nhãn giao diện, không dịch mã trạng thái hay endpoint.
# Input: chuỗi hiển thị cố định trong Pipecat UI.
# Output: nhãn tiếng Việt dùng cho nút, cấu hình thiết bị, trợ giúp và số đo.
UI_TEXT = {
    "Pipecat Playground": "Trợ lý giọng nói",
    "Pipecat Console": "Bảng điều khiển trợ lý",
    "Connect": "Kết nối",
    "Initializing…": "Đang khởi tạo…",
    "Connecting…": "Đang kết nối…",
    "Disconnect": "Ngắt kết nối",
    "Disconnecting…": "Đang ngắt kết nối…",
    "Retry": "Thử lại",
    "Transport": "Kênh truyền (Transport)",
    "Use light theme": "Dùng giao diện sáng",
    "Use dark theme": "Dùng giao diện tối",
    "Conversation": "Hội thoại",
    "Metrics": "Số đo",
    "Events": "Sự kiện",
    "Info": "Thông tin",
    "Bot media": "Âm thanh và hình ảnh trợ lý",
    "Bot audio": "Âm thanh trợ lý",
    "Bot video": "Hình ảnh trợ lý",
    "No audio": "Chưa có âm thanh",
    "No video": "Chưa có hình ảnh",
    "Thinking": "Đang suy nghĩ",
    "Arguments": "Tham số",
    "Result": "Kết quả",
    "Waiting for messages…": "Đang chờ tin nhắn…",
    "Connecting to agent…": "Đang kết nối với trợ lý…",
    "Not connected to agent": "Chưa kết nối với trợ lý",
    "Connect to an agent to see conversation messages in real-time.": (
        "Kết nối với trợ lý để xem nội dung hội thoại theo thời gian thực."
    ),
    "BotOutput events not supported": "Chưa hỗ trợ sự kiện phản hồi của trợ lý",
    "This server does not support BotOutput events (requires RTVI 1.1.0+). "
    "Conversation messages cannot be displayed without them.": (
        "Máy chủ cần hỗ trợ sự kiện BotOutput từ RTVI 1.1.0 trở lên để hiển thị hội thoại."
    ),
    "No metrics yet": "Chưa có số đo",
    "Metrics stream in once an agent session is live.": (
        "Số đo sẽ xuất hiện khi phiên hội thoại hoạt động."
    ),
    "Prompt tokens": "Token đầu vào",
    "Completion tokens": "Token đầu ra",
    "Total tokens": "Tổng token",
    "Cache read tokens": "Token đọc từ bộ nhớ đệm",
    "Reasoning tokens": "Token suy luận",
    "Processing time": "Thời gian xử lý",
    "Performance": "Hiệu năng",
    "Usage": "Mức sử dụng",
    "Send message": "Gửi tin nhắn",
    "Message": "Tin nhắn",
    "Send": "Gửi",
    "Type message…": "Nhập tin nhắn…",
    "Connect to send": "Kết nối để gửi tin nhắn",
    "Text render mode": "Cách hiển thị văn bản",
    "Karaoke": "Hiện theo lời nói",
    "Captions": "Phụ đề",
    "Instant": "Hiện ngay",
    "Filter events": "Lọc sự kiện",
    "Clear events": "Xóa danh sách sự kiện",
    "Pause event capture": "Tạm dừng ghi sự kiện",
    "Resume event capture": "Tiếp tục ghi sự kiện",
    "Events appear once a session is live.": "Sự kiện sẽ xuất hiện khi phiên hoạt động.",
    "No events match the filter.": "Không có sự kiện phù hợp với bộ lọc.",
    "Client": "Trình duyệt",
    "Agent": "Trợ lý",
    "Copy to clipboard": "Sao chép",
    "Select a microphone": "Chọn micro",
    "Microphones": "Micro",
    "Microphone": "Micro",
    "Select a speaker": "Chọn loa",
    "Speakers": "Loa",
    "Speaker": "Loa",
    "Select a camera": "Chọn camera",
    "Cameras": "Camera",
    "Camera": "Camera",
    "No devices found": "Không tìm thấy thiết bị",
    "Loading devices…": "Đang tải danh sách thiết bị…",
    "Audio devices": "Thiết bị âm thanh",
    "Camera devices": "Thiết bị camera",
    "Mute microphone": "Tắt micro",
    "Unmute microphone": "Bật micro",
    "Microphone loading": "Đang khởi tạo micro",
    "Microphone blocked": "Micro bị chặn quyền truy cập",
    "Microphone in use": "Micro đang được ứng dụng khác sử dụng",
    "No microphone": "Không tìm thấy micro",
    "Audio not supported": "Không hỗ trợ âm thanh",
    "Microphone unavailable": "Micro không khả dụng",
    "Hold to talk": "Nhấn giữ để nói",
    "Push to talk": "Nhấn giữ để nói (push-to-talk)",
    "press [key] to talk": "nhấn [key] để nói",
    "Turn off camera": "Tắt camera",
    "Turn on camera": "Bật camera",
    "Camera blocked": "Camera bị chặn quyền truy cập",
    "Camera in use": "Camera đang được ứng dụng khác sử dụng",
    "Camera loading": "Đang khởi tạo camera",
    "Camera unavailable": "Camera không khả dụng",
    "No camera": "Không tìm thấy camera",
    "Video not supported": "Không hỗ trợ hình ảnh",
    "Start screen sharing": "Bắt đầu chia sẻ màn hình",
    "Stop screen sharing": "Dừng chia sẻ màn hình",
    "Screen share loading": "Đang bắt đầu chia sẻ màn hình",
    "Screen share unavailable": "Chia sẻ màn hình không khả dụng",
    "Connection status": "Trạng thái kết nối",
    "Devices": "Thiết bị",
    "Session info": "Thông tin phiên",
    "Status": "Trạng thái",
    "Session": "Phiên hội thoại",
    "Session ID": "Mã phiên",
    "Participant ID": "Mã người tham gia",
    "RTVI Client": "RTVI phía trình duyệt",
    "RTVI Server": "RTVI phía máy chủ",
    "Unknown": "Chưa xác định",
    "Expand info panel": "Mở rộng bảng thông tin",
    "Collapse info panel": "Thu gọn bảng thông tin",
    "DTMF sequence": "Chuỗi phím DTMF",
    "Delete last digit": "Xóa chữ số cuối",
    "Open keypad": "Mở bàn phím số",
    "Keypad": "Bàn phím số",
    "Enter digits": "Nhập chữ số",
    "Send DTMF tones to the connected bot.": "Gửi tín hiệu phím DTMF đến trợ lý đang kết nối.",
    "Loading": "Đang tải",
    "Failed to start the console": "Không thể mở bảng điều khiển",
    "Session error": "Lỗi phiên hội thoại",
    "Dismiss error": "Đóng thông báo lỗi",
}

# Tác dụng: dịch giá trị trạng thái ở vị trí hiển thị, giữ nguyên enum cho kết nối.
# Input: trạng thái nội bộ do Pipecat cung cấp.
# Output: tên trạng thái tiếng Việt; giá trị chưa biết giữ nguyên.
STATE_TEXT = {
    "disconnected": "Chưa kết nối",
    "initializing": "Đang khởi tạo",
    "initialized": "Đã khởi tạo",
    "authenticating": "Đang xác thực",
    "authenticated": "Đã xác thực",
    "connecting": "Đang kết nối",
    "connected": "Đã kết nối",
    "ready": "Sẵn sàng",
    "disconnecting": "Đang ngắt kết nối",
    "error": "Lỗi",
}
LABEL_PATTERN = re.compile(
    r"(?<!\\)(?P<quote>[\"'`])(?P<text>"
    + "|".join(re.escape(text) for text in sorted(UI_TEXT, key=len, reverse=True))
    + r")(?P=quote)"
)
STATE_DISPLAY_PATTERN = re.compile(
    r"children:\[(?P<state>[$\w]+)\|\|`—`,(?P=state)"
    r"&&\[`authenticating`,`authenticated`,`connecting`\]"
)


# Tác dụng: thay nhãn tĩnh trước khi React dựng giao diện, không chạm vào DOM hội thoại.
# Input: JavaScript của gói UI và tiêu đề agent đang dùng.
# Output: JavaScript giữ mã kỹ thuật, URL, value của tùy chọn và luồng sự kiện.
def translate_script(source: str, title: str) -> str:
    labels = {**UI_TEXT, "Pipecat Playground": title}
    source = LABEL_PATTERN.sub(
        lambda match: json.dumps(labels[match["text"]], ensure_ascii=False),
        source,
    )
    # Tác dụng: bọc riêng biểu thức render trạng thái bằng bảng dịch, không đổi state gốc.
    # Input: vị trí hiển thị trạng thái đặc trưng của Pipecat Prebuilt 1.6.
    # Output: trạng thái hiển thị tiếng Việt; logic so sánh enum vẫn như cũ.
    states = json.dumps(STATE_TEXT, ensure_ascii=False)
    return STATE_DISPLAY_PATTERN.sub(
        lambda match: (
            f"children:[({states}[{match['state']}]??{match['state']})||`—`,"
            f"{match['state']}&&[`authenticating`,`authenticated`,`connecting`]"
        ),
        source,
    )


# Tác dụng: đọc và Việt hóa tài nguyên theo phiên bản tệp, tránh lặp xử lý bundle lớn.
# Input: đường dẫn an toàn do StaticFiles trả về, mtime và tiêu đề hiển thị.
# Output: tài nguyên UTF-8 được lưu đệm trong bộ nhớ; không sửa bản gốc.
@lru_cache(maxsize=32)
def translated_asset(filename: str, modified_ns: int, title: str) -> bytes:
    path = Path(filename)
    source = path.read_text(encoding="utf-8")
    if path.suffix == ".js":
        source = translate_script(source, title)
    else:
        source = re.sub(
            r'<html\s+lang="[^"]*"',
            '<html lang="vi" translate="no" class="notranslate"',
            source,
            count=1,
        )
        # Tác dụng: ngăn Chrome dịch lại văn bản React, tránh làm lệch các nút DOM khi cập nhật.
        # Input: trang đã Việt hóa, không cần một lớp dịch tự động của trình duyệt.
        # Output: chỉ dẫn notranslate, giữ nhãn tiếng Việt và cấu trúc DOM của React.
        source = source.replace("<head>", '<head><meta name="google" content="notranslate">', 1)
        source = re.sub(
            r"<title>.*?</title>",
            lambda _: f"<title>{html.escape(title)}</title>",
            source,
            count=1,
            flags=re.DOTALL,
        )
    return source.encode("utf-8")


# Tác dụng: dựng trang có đủ bộ câu hỏi hiện tại cạnh khung hội thoại.
# Input: eval/questions.json và mẫu HTML trong gói ứng dụng.
# Output: HTML đã escape nội dung, không tự tạo hoặc chấm câu trả lời.
def assessment_page() -> str:
    cases = load_cases(PROJECT_ROOT / "eval" / "questions.json")
    page = (Path(__file__).parent / "static" / "cp5.html").read_text(encoding="utf-8")
    items = "".join(
        '<li><label><input type="checkbox" data-question="'
        + str(index)
        + '"><span>'
        + html.escape(case.question)
        + "</span></label></li>"
        for index, case in enumerate(cases, 1)
    )
    return page.replace("<!-- CP5_QUESTIONS -->", items).replace(
        "<!-- CP5_TOTAL -->", str(len(cases))
    )


# Tác dụng: phục vụ UI tiếng Việt bằng tài nguyên cài sẵn của Pipecat.
# Input: thư mục dist của gói chính thức và tên agent.
# Output: HTML/JS tiếng Việt, các tài nguyên khác và bảo vệ đường dẫn của StaticFiles.
class VietnamesePrebuiltUI(StaticFiles):
    # Tác dụng: khởi tạo lớp phục vụ tệp với tiêu đề theo cấu hình dự án.
    # Input: thư mục tài nguyên UI và tiêu đề.
    # Output: ứng dụng ASGI có thể mount tại /client.
    def __init__(self, directory: str | Path, title: str):
        super().__init__(directory=directory, html=True)
        self.title = title

    # Tác dụng: Việt hóa chỉ HTML và JS, tránh cache cũ giữ nhãn tiếng Anh.
    # Input: đường dẫn và scope của yêu cầu HTTP.
    # Output: response UTF-8 đã dịch hoặc response chuẩn cho font, CSS, ảnh và lỗi.
    async def get_response(self, path: str, scope) -> Response:
        # Tác dụng: đưa bộ câu hỏi CP5 lên cùng màn hình để người dùng tự nói thử.
        # Input: yêu cầu GET/HEAD tại /client/cp5.
        # Output: trang hướng dẫn 18 câu cạnh iframe của agent, dùng cùng quyền micro.
        if path.rstrip("/") == "cp5":
            if scope["method"] not in ("GET", "HEAD"):
                raise HTTPException(status_code=405)
            return HTMLResponse(assessment_page(), headers={"Cache-Control": "no-store"})
        # Tác dụng: mở công cụ đo micro cục bộ cho người dùng tự chẩn đoán thiết bị.
        # Input: yêu cầu GET/HEAD tại /client/mic-test.
        # Output: trang có cột âm lượng; không gọi API hay tự cấp quyền micro.
        if path.rstrip("/") == "mic-test":
            if scope["method"] not in ("GET", "HEAD"):
                raise HTTPException(status_code=405)
            page = Path(__file__).parent / "static" / "mic-test.html"
            return HTMLResponse(
                page.read_text(encoding="utf-8"), headers={"Cache-Control": "no-store"}
            )
        resource_scope = scope
        if Path(path).suffix in ("", ".html", ".js"):
            resource_scope = {
                **scope,
                "headers": [
                    (name, value)
                    for name, value in scope.get("headers", [])
                    if name.lower() not in (b"if-none-match", b"if-modified-since")
                ],
            }
        response = await super().get_response(path, resource_scope)
        if not isinstance(response, FileResponse):
            return response
        filename = Path(response.path)
        if filename.suffix not in (".html", ".js"):
            return response
        content = translated_asset(str(filename), filename.stat().st_mtime_ns, self.title)
        headers = {"Cache-Control": "no-store"}
        if filename.suffix == ".html":
            return HTMLResponse(content, headers=headers)
        return Response(content, media_type="text/javascript", headers=headers)


# Tác dụng: cho runner mount giao diện Việt hóa của dự án thay cho bản tiếng Anh.
# Input: tên agent từ cấu hình; gói Pipecat Prebuilt đã cài.
# Output: điểm mount /client dùng lớp Việt hóa, không thay đổi gói phụ thuộc trên đĩa.
def install_vietnamese_ui(title: str) -> None:
    from pipecat_ai_prebuilt import frontend

    frontend.PipecatPrebuiltUI = VietnamesePrebuiltUI(frontend.dist_dir, title)
