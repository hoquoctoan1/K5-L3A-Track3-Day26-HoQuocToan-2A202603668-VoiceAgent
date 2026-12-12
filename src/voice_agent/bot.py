"""Voice agent hỏi đáp — pipeline Pipecat.

    Mic ─► transport.input ─► STT ─► user aggregator ─► LLM (+tool search_knowledge)
         ─► TTS ─► transport.output ─► Loa
                                   └─► assistant aggregator (lưu lịch sử hội thoại)

Chạy:  voice-agent run      (hoặc: python -m voice_agent.bot)
Mở:    http://localhost:7860/client
"""

from __future__ import annotations

import os
import uuid

from loguru import logger
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.frames.frames import LLMRunFrame, TTSSpeakFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.turns.user_mute.always_user_mute_strategy import AlwaysUserMuteStrategy
from pipecat.workers.runner import WorkerRunner

from .config import AgentConfig, load_config
from .knowledge import KnowledgeBase
from .prompts import build_system_prompt
from .services import build_llm, build_stt, build_tts, build_vad
from .tools import SEARCH_KNOWLEDGE, knowledge_tool_schema, make_knowledge_handler
from .transcript import TranscriptLogger
from .tuning import TuningRecorder


# Tác dụng: chạy hội thoại và chỉ bật nhật ký CP4 khi được tune run yêu cầu.
# Input: transport, tham số runner và cấu hình agent.
# Output: luồng âm thanh, transcript và số đo thật nếu có phiên CP4.
async def run_bot(transport: BaseTransport, runner_args: RunnerArguments, cfg: AgentConfig):
    session_id = uuid.uuid4().hex[:8]
    transcript = TranscriptLogger(session_id)
    tuning = TuningRecorder.from_environment(cfg, session_id)
    kb = KnowledgeBase.from_file(cfg.knowledge_path)
    logger.info("Session {} | KB {} mục | {}", session_id, len(kb), cfg.summary())

    stt = build_stt(cfg)
    llm = build_llm(cfg, build_system_prompt(cfg))
    tts = build_tts(cfg)
    llm.register_function(SEARCH_KNOWLEDGE, make_knowledge_handler(kb, cfg))

    context = LLMContext(tools=ToolsSchema(standard_tools=[knowledge_tool_schema()]))
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            vad_analyzer=build_vad(cfg),
            # Không cho chen ngang: tắt mic phía agent trong lúc bot đang nói.
            user_mute_strategies=[] if cfg.allow_interruptions else [AlwaysUserMuteStrategy()],
        ),
    )

    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            user_aggregator,
            llm,
            tts,
            transport.output(),
            assistant_aggregator,
        ]
    )

    # Tác dụng: thêm phép đo cho thí nghiệm CP4 mà không đổi pipeline hội thoại.
    # Input: recorder có thể rỗng của phiên hiện tại.
    # Output: danh sách observer chỉ chứa phép đo CP4 khi người dùng chủ động thử.
    observers = []
    if tuning:
        from .tuning_metrics import create_latency_observer

        observers.append(create_latency_observer(tuning))

    worker = PipelineWorker(
        pipeline,
        # enable_metrics: log TTFB/processing time của STT, LLM, TTS -> dùng cho bảng latency.
        params=PipelineParams(enable_metrics=True, enable_usage_metrics=True),
        observers=observers,
    )
    runner = WorkerRunner(handle_sigint=runner_args.handle_sigint)
    await runner.add_workers(worker)

    # Tác dụng: ghi lời người dùng và đánh số lượt để đối chiếu số đo CP4.
    # Input: nội dung lượt nói do bộ gom ngữ cảnh phát.
    # Output: transcript và sự kiện user của thí nghiệm nếu đang bật.
    @user_aggregator.event_handler("on_user_turn_stopped")
    async def on_user_turn_stopped(aggregator, strategy, message):
        transcript.write("user", message.content)
        if tuning:
            tuning.write("user", text=message.content)

    # Tác dụng: ghi phản hồi và trạng thái bị ngắt để người dùng tự chấm.
    # Input: nội dung phản hồi và cờ interrupted do Pipecat phát.
    # Output: transcript và sự kiện assistant, không tự suy ra số lần cắt lời người dùng.
    @assistant_aggregator.event_handler("on_assistant_turn_stopped")
    async def on_assistant_turn_stopped(aggregator, message):
        transcript.write("assistant", message.content, interrupted=message.interrupted)
        if tuning:
            tuning.write("assistant", text=message.content, interrupted=message.interrupted)

    @worker.rtvi.event_handler("on_client_ready")
    async def on_client_ready(rtvi):
        if cfg.greeting:
            context.add_message({"role": "assistant", "content": cfg.greeting})
            transcript.write("assistant", cfg.greeting, greeting=True)
            await worker.queue_frames([TTSSpeakFrame(cfg.greeting)])
        else:
            context.add_message(
                {"role": "developer", "content": "Hãy chào và giới thiệu bản thân trong một câu."}
            )
            await worker.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, client):
        logger.info("Client connected")

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, client):
        logger.info("Client disconnected — transcript: {}", transcript.path)
        await runner.cancel()

    await runner.run()


async def bot(runner_args: RunnerArguments):
    """Entry point mà Pipecat runner gọi cho mỗi phiên kết nối."""
    cfg = load_config()
    cfg.validate()
    transport_params = {
        "webrtc": lambda: TransportParams(audio_in_enabled=True, audio_out_enabled=True),
    }
    transport = await create_transport(runner_args, transport_params)
    await run_bot(transport, runner_args, cfg)


if __name__ == "__main__":
    # Pipecat runner nạp .env với override=True khi import, làm mất biến đặt trên dòng lệnh
    # (vd: KNOWLEDGE_PATH=... voice-agent run). Khôi phục để biến shell luôn được ưu tiên.
    shell_env = dict(os.environ)
    from pipecat.runner.run import main

    os.environ.update(shell_env)
    # Tác dụng: áp dụng nhãn tiếng Việt cho cả chạy thường và thí nghiệm CP4.
    # Input: tên agent trong cấu hình .env đã khôi phục ưu tiên biến shell.
    # Output: runner phục vụ giao diện tiếng Việt tại /client khi được khởi động.
    from .web_ui import install_vietnamese_ui

    install_vietnamese_ui(load_config().agent_name)
    main()
