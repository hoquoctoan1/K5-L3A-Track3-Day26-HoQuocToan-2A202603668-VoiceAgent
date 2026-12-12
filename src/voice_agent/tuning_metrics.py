"""Gắn phép đo Pipecat vào nhật ký CP4, không cộng TTFB để giả lập độ trễ."""

from loguru import logger
from pipecat.observers.user_bot_latency_observer import UserBotLatencyObserver

from .tuning import TuningRecorder


# Tác dụng: tạo bộ quan sát độ trễ thật cho các lượt hỏi của phiên CP4.
# Input: recorder của phiên, nguồn thời gian tùy chọn dùng khi kiểm thử offline.
# Output: observer để gắn vào PipelineWorker; không ghi âm hoặc gọi API.
def create_latency_observer(recorder: TuningRecorder, **kwargs) -> UserBotLatencyObserver:
    observer = UserBotLatencyObserver(**kwargs)

    # Tác dụng: ghi độ trễ từ im lặng đến lúc đầu ra Pipecat bắt đầu phát.
    # Input: giá trị latency_seconds do Pipecat phát sau một lượt người dùng.
    # Output: sự kiện latency trong JSONL và thông báo trên terminal; bỏ qua lời chào.
    @observer.event_handler("on_latency_measured")
    async def on_latency_measured(observer, latency_seconds):
        recorder.write("latency", seconds=latency_seconds)
        logger.info("{} lượt {}: latency={:.3f}s", recorder.label, recorder.turn, latency_seconds)

    # Tác dụng: lưu chi tiết đo STT/LLM/TTS để giải thích độ trễ của lượt.
    # Input: LatencyBreakdown do Pipecat tính toán.
    # Output: sự kiện breakdown, giữ từng lần LLM gọi công cụ riêng biệt.
    @observer.event_handler("on_latency_breakdown")
    async def on_latency_breakdown(observer, breakdown):
        recorder.write("breakdown", data=breakdown.model_dump(mode="json"))

    return observer
