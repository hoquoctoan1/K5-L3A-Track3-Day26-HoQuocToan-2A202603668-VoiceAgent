"""Kiểm tra CP4 hoàn toàn offline; không khởi động bot hoặc gọi API."""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from unittest.mock import MagicMock

import pytest

from voice_agent import tuning
from voice_agent.config import load_config


# Tác dụng: kiểm tra profile chỉ đổi VAD trong tiến trình con và không lưu khóa vào metadata.
# Input: cấu hình giả, thư mục tạm và subprocess/socket được thay bằng bộ giả lập.
# Output: xác nhận giá trị A/B/C, môi trường cha và bản ghi công khai đúng yêu cầu.
@pytest.mark.parametrize(("profile", "stop_secs"), [("A", 0.2), ("B", 0.6), ("C", 1.0)])
def test_run_profiles_isolate_environment_and_secrets(
    base_env, tmp_path, monkeypatch, profile, stop_secs
):
    cfg = load_config(base_env)
    monkeypatch.setattr(tuning, "TUNING_DIR", tmp_path)
    monkeypatch.setattr(tuning, "load_config", lambda: cfg)
    monkeypatch.setenv("VAD_STOP_SECS", "0.8")
    probe = MagicMock()
    probe.__enter__.return_value.connect_ex.return_value = 1
    monkeypatch.setattr(tuning.socket, "socket", lambda: probe)
    child = MagicMock(return_value=0)
    monkeypatch.setattr(tuning.subprocess, "call", child)
    assert tuning.cmd_run(argparse.Namespace(profile=profile, port=7861)) == 0
    assert child.call_args.kwargs["env"]["VAD_STOP_SECS"] == str(stop_secs)
    assert tuning.os.environ["VAD_STOP_SECS"] == "0.8"
    metadata_path = next(tmp_path.glob("*/run.json"))
    metadata = tuning.read_json(metadata_path)
    assert metadata["settings"]["vad_stop_secs"] == stop_secs
    assert cfg.api_key("openai") not in metadata_path.read_text(encoding="utf-8")
    assert len(metadata["questions"]) == 5


# Tác dụng: bảo đảm mã phiên không thể truy cập đường dẫn ngoài logs/tuning.
# Input: mã phiên không hợp lệ.
# Output: ValueError trước khi thao tác tệp.
def test_invalid_run_id_is_rejected():
    with pytest.raises(ValueError, match="Mã phiên"):
        tuning.run_path("../../private")


# Tác dụng: không biến phiên chưa thử thành kết quả đo hoặc đánh giá chất lượng.
# Input: metadata có thật nhưng chưa kết nối và chưa chấm.
# Output: báo cáo ghi rõ chưa đo, chưa chấm và chưa đủ dữ liệu.
def test_report_does_not_invent_missing_measurements(base_env, tmp_path, monkeypatch):
    monkeypatch.setattr(tuning, "TUNING_DIR", tmp_path)
    directory = tmp_path / "A-20261212-120000-abcdef"
    directory.mkdir()
    tuning.write_json(
        directory / "run.json",
        {
            "run_id": directory.name,
            "profile": "A",
            "settings": tuning.public_settings(load_config(base_env)),
        },
    )
    report = tuning.build_report()
    assert "Chưa đo" in report
    assert "Chưa chấm" in report
    assert "CP4 chưa đủ dữ liệu" in report


# Tác dụng: kiểm tra trung bình lấy từ từng lượt thật và giữ riêng đánh giá thủ công.
# Input: ba profile, mỗi profile có năm số đo giả lập offline và một đánh giá do test nhập.
# Output: báo cáo trung bình đúng, đủ A/B/C và giữ định dạng bảng với nhận xét nhiều dòng.
def test_report_aggregates_turns_and_manual_reviews(base_env, tmp_path, monkeypatch):
    monkeypatch.setattr(tuning, "TUNING_DIR", tmp_path)
    cfg = load_config(base_env)
    for profile, stop_secs in tuning.PROFILES.items():
        directory = tmp_path / f"{profile}-20261212-120000-abcdef"
        directory.mkdir()
        effective = replace(cfg, vad_stop_secs=stop_secs)
        tuning.write_json(
            directory / "run.json",
            {
                "run_id": directory.name,
                "profile": profile,
                "settings": tuning.public_settings(effective),
            },
        )
        recorder = tuning.TuningRecorder(directory, "test", effective)
        for index in range(5):
            recorder.write("user", text=f"question {index}")
            recorder.write("latency", seconds=1.0 + index)
        tuning.cmd_review(
            argparse.Namespace(
                run_id=directory.name,
                correct=4,
                total=5,
                cutoffs=1,
                notes="Rõ | chậm\nMột chút",
            )
        )
    report = tuning.build_report()
    assert report.count("| 3.000 | 5 | 4/5 | 1 |") == 3
    assert "Đã có dữ liệu A/B/C" in report
    assert "Cảnh báo:" not in report
    assert "Rõ \\| chậm Một chút" in report


# Tác dụng: kiểm tra phép đo gồm khoảng chờ VAD và không tính lời chào thành lượt hỏi.
# Input: các frame thời gian giả lập, không có âm thanh hoặc kết nối API.
# Output: chỉ một latency 2,5 giây từ thời điểm im lặng đã bù VAD.
async def test_latency_observer_excludes_greeting_and_includes_vad(base_env, tmp_path):
    from pipecat.frames.frames import BotStartedSpeakingFrame, VADUserStoppedSpeakingFrame
    from pipecat.observers.base_observer import FramePushed
    from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

    from voice_agent.tuning_metrics import create_latency_observer

    recorder = tuning.TuningRecorder(tmp_path, "test", load_config(base_env))
    observer = create_latency_observer(recorder, time_source=lambda: 12.0)
    processor = FrameProcessor(name="test-output")
    await observer.on_push_frame(
        FramePushed(
            source=processor,
            destination=processor,
            frame=BotStartedSpeakingFrame(),
            direction=FrameDirection.DOWNSTREAM,
            timestamp=0,
        )
    )
    recorder.write("user", text="question")
    await observer.on_push_frame(
        FramePushed(
            source=processor,
            destination=processor,
            frame=VADUserStoppedSpeakingFrame(timestamp=10.0, stop_secs=0.5),
            direction=FrameDirection.DOWNSTREAM,
            timestamp=0,
        )
    )
    await observer.on_push_frame(
        FramePushed(
            source=processor,
            destination=processor,
            frame=BotStartedSpeakingFrame(),
            direction=FrameDirection.DOWNSTREAM,
            timestamp=0,
        )
    )
    await observer.cleanup()
    records = [json.loads(line) for line in recorder.path.read_text(encoding="utf-8").splitlines()]
    latencies = [record for record in records if record["event"] == "latency"]
    assert len(latencies) == 1
    assert latencies[0]["seconds"] == pytest.approx(2.5)
