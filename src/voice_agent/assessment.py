"""Chạy đánh giá CP5 bằng giọng nói thật và đọc bằng chứng riêng với CP4."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
from datetime import datetime
from importlib.metadata import version
from pathlib import Path
from statistics import mean
from uuid import uuid4

from .config import PROJECT_ROOT, ConfigError, load_config
from .evaluation import load_cases
from .tuning import LOCAL_TIMEZONE, public_settings, read_json, write_json

# Tác dụng: tách bằng chứng CP5 khỏi các phiên tuning và giới hạn đường dẫn theo mã phiên.
# Input: thư mục dự án và định dạng mã đánh giá.
# Output: vị trí lưu nhật ký, bộ câu hỏi và biểu thức kiểm tra mã phiên.
ASSESSMENT_DIR = PROJECT_ROOT / "logs" / "evaluation"
QUESTIONS_PATH = PROJECT_ROOT / "eval" / "questions.json"
RUN_PATTERN = re.compile(r"E-\d{8}-\d{6}-[a-f0-9]{6}")


# Tác dụng: xác định thư mục đánh giá mà không cho phép mã phiên đi ra ngoài logs.
# Input: mã phiên E do assess run tạo.
# Output: đường dẫn hợp lệ hoặc ValueError.
def assessment_path(run_id: str) -> Path:
    if not RUN_PATTERN.fullmatch(run_id):
        raise ValueError("Mã CP5 không hợp lệ; dùng mã E in khi chạy assess run.")
    return ASSESSMENT_DIR / run_id


# Tác dụng: chuẩn bị bộ câu hỏi và chạy máy chủ để người dùng tự đánh giá bằng micro.
# Input: .env, bộ eval hiện tại và cổng localhost.
# Output: máy chủ cùng metadata CP5; không tạo câu trả lời hay tự chấm kết quả.
def cmd_run(args: argparse.Namespace) -> int:
    cfg = load_config()
    cfg.validate()
    if not 1 <= args.port <= 65535:
        raise ValueError("Cổng phải nằm trong khoảng 1–65535.")
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", args.port)) == 0:
            raise ValueError(f"Cổng {args.port} đang được dùng; dừng phiên cũ trước.")
    cases = load_cases(QUESTIONS_PATH)
    if len(cases) < 15 or sum(case.expect is None for case in cases) < 3:
        raise ValueError("CP5 cần bộ eval ít nhất 15 câu, gồm ít nhất 3 câu ngoài phạm vi.")
    stamp = datetime.now(LOCAL_TIMEZONE).strftime("%Y%m%d-%H%M%S")
    run_id = f"E-{stamp}-{uuid4().hex[:6]}"
    directory = assessment_path(run_id)
    directory.mkdir(parents=True)
    questions = [{"question": case.question, "expect": case.expect} for case in cases]
    write_json(
        directory / "run.json",
        {
            "run_id": run_id,
            "settings": public_settings(cfg),
            "questions": questions,
            "evaluation_sha256": hashlib.sha256(QUESTIONS_PATH.read_bytes()).hexdigest(),
            "python": sys.version.split()[0],
            "pipecat": version("pipecat-ai"),
        },
    )
    env = {
        **os.environ,
        "CP5_RUN_ID": run_id,
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
    }
    env.pop("CP4_RUN_ID", None)
    print(f"CP5 | mã phiên: {run_id} | VAD={cfg.vad_stop_secs}s | {cfg.model_for('llm')}")
    print(f"Mở http://localhost:{args.port}/client/ và bấm Kết nối.")
    for index, case in enumerate(cases, 1):
        print(f"{index}. {case.question}")
    print("Hỏi bằng micro, chờ bot nói xong từng câu. Xong: Ngắt kết nối.", flush=True)
    try:
        return subprocess.call(
            [
                sys.executable,
                "-m",
                "voice_agent.bot",
                "--host",
                "localhost",
                "--port",
                str(args.port),
            ],
            cwd=PROJECT_ROOT,
            env=env,
        )
    except KeyboardInterrupt:
        return 130


# Tác dụng: đọc bằng chứng thật của một phiên CP5 để người đánh giá đối chiếu.
# Input: mã phiên E, metadata và JSONL được tạo trong lúc người dùng nói.
# Output: số câu cần thử, số lượt đã nhận dạng, độ trễ và lời thoại; không tự chấm.
def cmd_show(args: argparse.Namespace) -> int:
    directory = assessment_path(args.run_id)
    metadata = read_json(directory / "run.json")
    events = [
        {**json.loads(line), "session_file": path.name}
        for path in sorted(directory.glob("session-*.jsonl"))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    latencies = [event["seconds"] for event in events if event["event"] == "latency"]
    print(f"Bộ câu hỏi: {len(metadata['questions'])} câu")
    print(f"Lượt STT nhận dạng: {sum(event['event'] == 'user' for event in events)}")
    print(f"Lượt có số đo: {len(latencies)}")
    print(f"Latency TB: {mean(latencies):.3f}s" if latencies else "Latency: chưa có số đo")
    for event in events:
        if event["event"] in ("user", "assistant", "latency"):
            detail = event.get("text", event.get("seconds"))
            print(f"{event['session_file']} lượt {event['turn']} {event['event']}: {detail}")
    print("Cần đối chiếu từng câu với bộ eval; số lượt không thay thế số câu đúng.")
    return 0


# Tác dụng: báo lỗi chuẩn bị CP5 ngắn gọn trên CLI.
# Input: Namespace của assess run/show.
# Output: mã thoát và thông báo lỗi, không in cấu hình bí mật.
def cmd_assess(args: argparse.Namespace) -> int:
    try:
        return args.assess_func(args)
    except (ConfigError, OSError, ValueError) as exc:
        print(f"Không chạy được CP5: {exc}")
        return 1


# Tác dụng: thêm lệnh chạy và đọc nhật ký CP5 vào voice-agent.
# Input: bộ subparser của CLI chính.
# Output: assess run và assess show, không khởi chạy khi chỉ xem trợ giúp.
def add_assessment_parser(subparsers) -> None:
    parser = subparsers.add_parser("assess", help="Đánh giá CP5 bằng giọng nói và lưu số đo thật")
    parser.set_defaults(func=cmd_assess)
    commands = parser.add_subparsers(dest="assess_command", required=True)
    run = commands.add_parser("run", help="Chạy bộ eval bằng micro, mặc định cổng 7861")
    run.add_argument("--port", type=int, default=7861)
    run.set_defaults(assess_func=cmd_run)
    show = commands.add_parser("show", help="Đọc nhật ký thật của mã phiên E")
    show.add_argument("run_id")
    show.set_defaults(assess_func=cmd_show)
