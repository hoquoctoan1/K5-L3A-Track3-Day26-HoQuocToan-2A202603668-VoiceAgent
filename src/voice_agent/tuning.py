"""Chuẩn bị CP4, ghi số đo thật và tổng hợp đánh giá do người dùng nhập."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean
from uuid import uuid4

from .config import PROJECT_ROOT, AgentConfig, ConfigError, load_config

# Tác dụng: định nghĩa thí nghiệm chỉ thay một tham số và năm câu dùng chung.
# Input: yêu cầu CP4 và kiến thức của nhóm.
# Output: ba cấu hình VAD cùng bộ câu hỏi có đáp án để người dùng tự chấm.
PROFILES = {"A": 0.2, "B": 0.6, "C": 1.0}
QUESTIONS = (
    ("Bình nước của Danh màu gì?", "Màu đỏ."),
    ("Laptop của Phúc hỏng bộ phận nào?", "Micro và loa."),
    ("Trường đang làm dự án gì?", "Dự án PII về bảo mật thông tin định danh cá nhân."),
    ("Toản muốn làm vị trí gì ở VinUni?", "Lab Coach, nguyện vọng thứ nhất."),
    ("Danh sinh ngày tháng năm nào?", "Từ chối: chưa có thông tin trong tài liệu."),
)
TUNING_DIR = PROJECT_ROOT / "logs" / "tuning"
LOCAL_TIMEZONE = timezone(timedelta(hours=7))
RUN_ID_PATTERN = re.compile(r"[ABC]-\d{8}-\d{6}-[a-f0-9]{6}")


# Tác dụng: kiểm tra mã phiên trước khi truy cập tệp bên trong logs/tuning.
# Input: mã phiên do CLI hoặc môi trường cung cấp.
# Output: đường dẫn phiên hợp lệ; ValueError nếu mã không đúng định dạng.
def run_path(run_id: str) -> Path:
    if not RUN_ID_PATTERN.fullmatch(run_id):
        raise ValueError("Mã phiên không hợp lệ; dùng mã in khi chạy tune run.")
    return TUNING_DIR / run_id


# Tác dụng: đọc dữ liệu JSON cục bộ dùng cho số đo và đánh giá CP4.
# Input: đường dẫn tệp JSON.
# Output: nội dung đã phân tích; lỗi đọc hoặc lỗi JSON được báo cho CLI.
def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# Tác dụng: ghi dữ liệu công khai hoặc số đo, không lưu toàn bộ môi trường hay API key.
# Input: đường dẫn đích và dữ liệu đã chọn trường.
# Output: tệp JSON UTF-8, có xuống dòng cuối tệp.
def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# Tác dụng: chụp cấu hình không chứa bí mật để so sánh các phiên thử.
# Input: AgentConfig đang áp dụng và nội dung bộ kiến thức.
# Output: cấu hình công khai cùng mã SHA-256 để phát hiện thay đổi giữa các lần đo.
def public_settings(cfg: AgentConfig) -> dict:
    names = (
        "agent_name",
        "language",
        "persona",
        "greeting",
        "kb_top_k",
        "kb_min_score",
        "llm_provider",
        "llm_temperature",
        "llm_max_tokens",
        "stt_provider",
        "tts_provider",
        "tts_voice",
        "tts_speed",
        "tts_instructions",
        "vad_confidence",
        "allow_interruptions",
    )
    settings = {name: getattr(cfg, name) for name in names}
    settings.update({f"{kind}_model": cfg.model_for(kind) for kind in ("stt", "llm", "tts")})
    settings["knowledge_sha256"] = hashlib.sha256(cfg.knowledge_path.read_bytes()).hexdigest()
    settings["questions_sha256"] = hashlib.sha256(
        json.dumps(QUESTIONS, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    # Tác dụng: so sánh điều kiện thí nghiệm, loại riêng tham số VAD được chủ động thay đổi.
    # Input: các thiết lập công khai cố định và dấu vết endpoint đã băm.
    # Output: fingerprint, không ghi endpoint có thể chứa thông tin xác thực.
    settings["endpoint_sha256"] = hashlib.sha256(cfg.llm_base_url.encode()).hexdigest()
    settings["fingerprint"] = hashlib.sha256(
        json.dumps(settings, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return {**settings, "vad_stop_secs": cfg.vad_stop_secs}


# Tác dụng: lưu sự kiện thật của phiên CP4 khi người dùng kết nối và nói thử.
# Input: thư mục phiên và ID hội thoại; không đọc hoặc ghi API key.
# Output: tệp JSONL gồm lời nói, độ trễ và chi tiết TTFB; không ghi âm thanh.
class TuningRecorder:
    # Tác dụng: tạo bộ ghi cho một kết nối của phiên thí nghiệm đã tồn tại.
    # Input: đường dẫn phiên, ID hội thoại và cấu hình thực tế.
    # Output: bộ đếm lượt và tệp ghi mới riêng cho kết nối.
    def __init__(self, directory: Path, session_id: str, cfg: AgentConfig, label: str = "CP4"):
        self.path = directory / f"session-{session_id}.jsonl"
        self.turn = 0
        self.label = label
        self.write("session", settings=public_settings(cfg))

    # Tác dụng: chỉ bật bộ ghi khi chạy một phiên CP4 hoặc CP5 đã chuẩn bị.
    # Input: biến CP4_RUN_ID/CP5_RUN_ID, cấu hình và ID kết nối.
    # Output: recorder hoặc None; báo lỗi nếu phiên không được chuẩn bị hợp lệ.
    @classmethod
    def from_environment(cls, cfg: AgentConfig, session_id: str) -> TuningRecorder | None:
        # Tác dụng: ghi riêng đánh giá cuối kỳ, không trộn 18 câu vào thí nghiệm CP4.
        # Input: mã CP5 và metadata được assess run tạo.
        # Output: recorder CP5 hoặc lỗi nếu chưa chuẩn bị phiên.
        assessment_id = os.environ.get("CP5_RUN_ID")
        if assessment_id:
            from .assessment import assessment_path

            directory = assessment_path(assessment_id)
            if not (directory / "run.json").is_file():
                raise ValueError("Không có metadata CP5; hãy chạy assess run.")
            return cls(directory, session_id, cfg, label="CP5")
        run_id = os.environ.get("CP4_RUN_ID")
        if not run_id:
            return None
        directory = run_path(run_id)
        if not (directory / "run.json").is_file():
            raise ValueError("Không có metadata CP4; hãy khởi chạy bằng tune run.")
        return cls(directory, session_id, cfg)

    # Tác dụng: thêm sự kiện vào nhật ký và đánh số lượt khi nhận lời người dùng.
    # Input: tên sự kiện và dữ liệu đã lọc bí mật.
    # Output: một dòng JSONL có thời gian GMT+7 và số lượt hiện tại.
    def write(self, event: str, **data: object) -> None:
        if event == "user":
            self.turn += 1
        record = {
            "event": event,
            "time": datetime.now(LOCAL_TIMEZONE).isoformat(),
            "turn": self.turn,
            **data,
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


# Tác dụng: hiển thị năm câu hỏi cố định và đáp án để người dùng tự kiểm tra.
# Input: QUESTIONS của công cụ CP4.
# Output: kịch bản trên terminal; không gọi API.
def show_questions() -> None:
    for index, (question, expected) in enumerate(QUESTIONS, 1):
        print(f"{index}. {question}\n   Mong đợi: {expected}")


# Tác dụng: mở một thí nghiệm VAD và chạy máy chủ để người dùng tự nói thử.
# Input: profile A/B/C, cổng cục bộ và .env hiện tại.
# Output: tiến trình bot cùng thư mục phiên; không sửa .env hoặc tự đặt số đo.
def cmd_run(args: argparse.Namespace) -> int:
    cfg = load_config()
    cfg.validate()
    if not 1 <= args.port <= 65535:
        raise ValueError("Cổng phải nằm trong khoảng 1–65535.")
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", args.port)) == 0:
            raise ValueError(f"Cổng {args.port} đang được dùng. Dừng phiên cũ hoặc chọn --port.")
    timestamp = datetime.now(LOCAL_TIMEZONE).strftime("%Y%m%d-%H%M%S")
    run_id = f"{args.profile}-{timestamp}-{uuid4().hex[:6]}"
    directory = run_path(run_id)
    directory.mkdir(parents=True)
    env = {
        **os.environ,
        "VAD_STOP_SECS": str(PROFILES[args.profile]),
        "CP4_RUN_ID": run_id,
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
    }
    env.pop("CP5_RUN_ID", None)
    # Tác dụng: lưu đúng cấu hình hiệu lực thay vì giả định thông số .env là mặc định.
    # Input: cấu hình đã nạp từ .env và giá trị VAD của profile.
    # Output: metadata dùng để đối chiếu các phiên thí nghiệm.
    from dataclasses import replace

    effective = replace(cfg, vad_stop_secs=PROFILES[args.profile])
    write_json(
        directory / "run.json",
        {
            "run_id": run_id,
            "profile": args.profile,
            "settings": public_settings(effective),
            "questions": QUESTIONS,
        },
    )
    print(f"CP4 {args.profile} | VAD_STOP_SECS={effective.vad_stop_secs} | mã phiên: {run_id}")
    print(f"Mở http://localhost:{args.port}/client, Connect, chờ hết lời chào rồi hỏi:")
    show_questions()
    print("Hỏi từng câu, chờ bot nói xong. Xong 5 câu: Disconnect, rồi Ctrl+C.", flush=True)
    command = [
        sys.executable,
        "-m",
        "voice_agent.bot",
        "--host",
        "localhost",
        "--port",
        str(args.port),
    ]
    try:
        return subprocess.call(command, env=env, cwd=PROJECT_ROOT)
    except KeyboardInterrupt:
        return 130


# Tác dụng: nhập kết quả chất lượng do người dùng nghe và quan sát sau một phiên.
# Input: mã phiên, số câu đúng, số câu đã hỏi, số lần cắt lời và nhận xét.
# Output: review.json; không tự suy ra đúng/sai từ độ trễ hoặc transcript.
def cmd_review(args: argparse.Namespace) -> int:
    directory = run_path(args.run_id)
    read_json(directory / "run.json")
    if not 0 <= args.correct <= args.total or args.total < 1 or args.cutoffs < 0:
        raise ValueError("Cần 0 ≤ correct ≤ total; total ≥ 1; cutoffs ≥ 0.")
    write_json(
        directory / "review.json",
        {
            "correct": args.correct,
            "total": args.total,
            "cutoffs": args.cutoffs,
            "notes": args.notes,
        },
    )
    print("Đã lưu đánh giá bạn nhập. Chạy voice-agent tune report để tổng hợp.")
    return 0


# Tác dụng: đọc sự kiện thật, không tạo số 0 thay cho những lần chưa đo.
# Input: thư mục thí nghiệm.
# Output: danh sách sự kiện, độ trễ và nội dung các lượt để đối chiếu thủ công.
def read_events(directory: Path) -> list[dict]:
    return [
        {**json.loads(line), "session_file": path.name}
        for path in sorted(directory.glob("session-*.jsonl"))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


# Tác dụng: giữ bảng Markdown hợp lệ khi nhận xét chứa dấu phân cột hoặc xuống dòng.
# Input: một giá trị dùng trong ô bảng.
# Output: chuỗi an toàn cho ô Markdown.
def table_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


# Tác dụng: tổng hợp số đo thật và chỉ đánh dấu đủ dữ liệu khi có đo lẫn đánh giá.
# Input: các thư mục phiên CP4 và tệp review tùy chọn.
# Output: báo cáo Markdown; không chọn cấu hình thay người dùng hoặc điền kết quả giả.
def build_report() -> str:
    lines = [
        "# Kết quả thử CP4",
        "",
        "Độ trễ do Pipecat đo từ lúc người dùng im lặng (đã tính thời gian VAD) "
        "đến khi bộ truyền đầu ra báo bot bắt đầu nói. Không bao gồm toàn bộ "
        "độ trễ phát âm thanh tại thiết bị trình duyệt; lời chào không tính vào trung bình.",
        "",
        "| Mã phiên | VAD (s) | Latency TB (s) | Lượt có số đo "
        "| Đúng/tổng | Cắt lời | Trạng thái |",
        "| --- | ---: | ---: | ---: | --- | --- | --- |",
    ]
    fingerprints = set()
    completed_profiles = set()
    notes = []
    for path in sorted(TUNING_DIR.glob("*/run.json")):
        metadata = read_json(path)
        events = read_events(path.parent)
        latencies = [event["seconds"] for event in events if event["event"] == "latency"]
        session_files = {event["session_file"] for event in events if event["event"] == "session"}
        review_path = path.parent / "review.json"
        review = read_json(review_path) if review_path.exists() else None
        complete = bool(review and review["total"] >= 5 and len(latencies) >= 5)
        if complete:
            completed_profiles.add(metadata["profile"])
        settings = metadata["settings"]
        fingerprints.add(settings["fingerprint"])
        # Tác dụng: phát hiện nhiều kết nối hoặc cấu hình thực tế khác metadata đã lưu.
        # Input: các bản ghi session của phiên hiện tại.
        # Output: cảnh báo đối chiếu, không coi số lượt trả lời là số câu đúng.
        changed = any(
            event["settings"] != settings for event in events if event["event"] == "session"
        )
        status = "Đủ dữ liệu để đối chiếu" if complete else "Chưa đủ số đo/đánh giá"
        if len(latencies) != 5 or len(session_files) > 1:
            status += "; đối chiếu số lượt với 5 câu"
        if changed:
            status += "; cấu hình đã thay đổi"
            completed_profiles.discard(metadata["profile"])
        values = (
            metadata["run_id"],
            settings["vad_stop_secs"],
            f"{mean(latencies):.3f}" if latencies else "Chưa đo",
            len(latencies),
            f"{review['correct']}/{review['total']}" if review else "Chưa chấm",
            review["cutoffs"] if review else "Chưa chấm",
            status,
        )
        lines.append("| " + " | ".join(map(table_cell, values)) + " |")
        if review and review["notes"]:
            notes.append(f"Nhận xét {metadata['run_id']}: {table_cell(review['notes'])}")
    if notes:
        lines.extend(["", *notes])
    if len(fingerprints) > 1:
        lines.extend(
            [
                "",
                "Cảnh báo: các phiên có tham số khác ngoài VAD hoặc khác tài liệu. "
                "Cần chạy lại trong cùng điều kiện trước khi kết luận.",
            ]
        )
    if completed_profiles == set(PROFILES) and len(fingerprints) == 1:
        lines.extend(["", "Đã có dữ liệu A/B/C để bạn chọn cấu hình và viết kết luận CP4."])
    else:
        lines.extend(
            [
                "",
                "CP4 chưa đủ dữ liệu so sánh A/B/C; chưa thể kết luận cấu hình tốt nhất.",
            ]
        )
    return "\n".join(lines) + "\n"


# Tác dụng: in hoặc xuất bảng tổng hợp, kèm lời thoại nếu cần kiểm tra một phiên.
# Input: đường dẫn đầu ra tùy chọn và mã phiên tùy chọn.
# Output: báo cáo trên terminal/tệp; lời thoại chỉ in khi dùng --run-id.
def cmd_report(args: argparse.Namespace) -> int:
    report = build_report()
    if args.output:
        destination = Path(args.output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(report, encoding="utf-8")
        print(f"Đã xuất: {destination}")
    else:
        print(report)
    if args.run_id:
        directory = run_path(args.run_id)
        read_json(directory / "run.json")
        for event in read_events(directory):
            if event["event"] in ("user", "assistant", "latency"):
                detail = event.get("text", event.get("seconds"))
                print(f"{event['session_file']} lượt {event['turn']} {event['event']}: {detail}")
    return 0


# Tác dụng: chuyển lỗi cấu hình và dữ liệu thành thông báo ngắn, không lộ traceback.
# Input: Namespace với hàm xử lý lệnh tune đã chọn.
# Output: mã thoát 0/thất bại hoặc kết quả từ tiến trình con.
def cmd_tune(args: argparse.Namespace) -> int:
    try:
        return args.tune_func(args)
    except (ConfigError, OSError, ValueError) as exc:
        print(f"Không chạy được CP4: {exc}")
        return 1


# Tác dụng: đăng ký giao diện CLI cho chạy, tự chấm và xem kết quả CP4.
# Input: bộ subparser hiện có của voice-agent.
# Output: các lệnh tune run/review/report; không khởi chạy máy chủ khi chỉ xem trợ giúp.
def add_tuning_parser(subparsers) -> None:
    parser = subparsers.add_parser("tune", help="Chuẩn bị và ghi kết quả CP4 do bạn tự thử")
    parser.set_defaults(func=cmd_tune)
    commands = parser.add_subparsers(dest="tune_command", required=True)
    run = commands.add_parser("run", help="Chạy A/B/C trên cổng riêng, không sửa .env")
    run.add_argument("profile", choices=PROFILES)
    run.add_argument("--port", type=int, default=7861, metavar="PORT")
    run.set_defaults(tune_func=cmd_run)
    review = commands.add_parser("review", help="Lưu số câu đúng/cắt lời do bạn quan sát")
    review.add_argument("run_id")
    review.add_argument("--correct", type=int, required=True)
    review.add_argument("--total", type=int, default=5)
    review.add_argument("--cutoffs", type=int, required=True)
    review.add_argument("--notes", default="")
    review.set_defaults(tune_func=cmd_review)
    report = commands.add_parser("report", help="Tổng hợp số đo; không tự chấm chất lượng")
    report.add_argument("--output")
    report.add_argument("--run-id")
    report.set_defaults(tune_func=cmd_report)
