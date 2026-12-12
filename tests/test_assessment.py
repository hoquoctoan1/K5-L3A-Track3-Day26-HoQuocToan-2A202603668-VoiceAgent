"""Kiểm tra chuẩn bị CP5 ngoại tuyến, không mở máy chủ hay gọi API."""

import argparse
import json
from unittest.mock import MagicMock

import pytest

from voice_agent import assessment, tuning
from voice_agent.config import load_config


# Tác dụng: bảo đảm CP5 dùng đủ bộ câu hỏi và tách môi trường khỏi CP4.
# Input: cấu hình giả, bộ eval dự án, socket và subprocess giả lập.
# Output: metadata đúng bộ câu hỏi, không chứa khóa và tiến trình con có CP5_RUN_ID.
def test_assessment_run_isolated_from_tuning(base_env, tmp_path, monkeypatch):
    cfg = load_config(base_env)
    monkeypatch.setattr(assessment, "ASSESSMENT_DIR", tmp_path)
    monkeypatch.setattr(assessment, "load_config", lambda: cfg)
    monkeypatch.setenv("CP4_RUN_ID", "A-20261212-120000-abcdef")
    probe = MagicMock()
    probe.__enter__.return_value.connect_ex.return_value = 1
    monkeypatch.setattr(assessment.socket, "socket", lambda: probe)
    child = MagicMock(return_value=0)
    monkeypatch.setattr(assessment.subprocess, "call", child)
    assert assessment.cmd_run(argparse.Namespace(port=7861)) == 0
    metadata_path = next(tmp_path.glob("*/run.json"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert len(metadata["questions"]) >= 15
    assert sum(case["expect"] is None for case in metadata["questions"]) >= 3
    assert cfg.api_key("openai") not in metadata_path.read_text(encoding="utf-8")
    assert "CP4_RUN_ID" not in child.call_args.kwargs["env"]
    assert child.call_args.kwargs["env"]["CP5_RUN_ID"] == metadata["run_id"]


# Tác dụng: xác nhận bot ghi sự kiện CP5 vào đúng thư mục và không lẫn nhật ký tuning.
# Input: metadata CP5 giả và mã phiên trong môi trường kiểm thử.
# Output: recorder nhãn CP5, cùng tệp user trong thư mục đánh giá.
def test_assessment_recorder_uses_separate_directory(base_env, tmp_path, monkeypatch):
    monkeypatch.setattr(assessment, "ASSESSMENT_DIR", tmp_path)
    run_id = "E-20261212-120000-abcdef"
    directory = tmp_path / run_id
    directory.mkdir()
    (directory / "run.json").write_text("{}", encoding="utf-8")
    monkeypatch.setenv("CP5_RUN_ID", run_id)
    recorder = tuning.TuningRecorder.from_environment(load_config(base_env), "test")
    assert recorder.label == "CP5"
    recorder.write("user", text="question")
    assert recorder.path.parent == directory
    records = [json.loads(line) for line in recorder.path.read_text(encoding="utf-8").splitlines()]
    assert records[-1]["event"] == "user"


# Tác dụng: ngăn mã phiên đánh giá truy cập ra ngoài thư mục logs.
# Input: mã đường dẫn không phải mã phiên E.
# Output: ValueError trước khi đọc hoặc ghi tệp.
def test_assessment_rejects_invalid_id():
    with pytest.raises(ValueError, match="Mã CP5"):
        assessment.assessment_path("../../private")
