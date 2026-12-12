"""Quay cửa sổ demo trên Windows, trộn tiếng micro và tiếng hệ thống bằng WASAPI.

Cần cài thêm: pip install '.[capture]'. Chỉ chạy khi người dùng yêu cầu quay video.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path


# Tác dụng: lấy tham số quay của cửa sổ ứng dụng đã được người dùng yêu cầu.
# Input: tiêu đề cửa sổ, thời lượng, đường dẫn tệp và tệp tín hiệu dừng tùy chọn.
# Output: Namespace đã kiểm tra thời lượng và nền tảng.
def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ghi video demo cục bộ, không tải lên mạng")
    parser.add_argument("--title", required=True)
    parser.add_argument("--seconds", type=int, default=110)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument(
        "--region",
        help="x,y,rộng,cao: quay vùng màn hình thay vì cửa sổ (dùng khi Chrome quay ra màu đen)",
    )
    args = parser.parse_args()
    if sys.platform != "win32" or not 1 <= args.seconds <= 120:
        parser.error("Công cụ cần Windows và thời lượng trong khoảng 1–120 giây.")
    if args.output.suffix.lower() != ".mp4" or args.output.exists():
        parser.error("Đích phải là tệp .mp4 mới, chưa tồn tại.")
    return args


# Tác dụng: chọn nguồn hình cho ffmpeg gdigrab: cửa sổ theo tiêu đề hoặc một vùng màn hình.
# Input: Namespace có title và region tùy chọn dạng "x,y,rộng,cao".
# Output: danh sách tham số ffmpeg đặt trước "-t" (offset, kích thước và nguồn hình).
def source_arguments(args: argparse.Namespace) -> list[str]:
    if not args.region:
        return ["-i", f"title={args.title}"]
    x, y, width, height = (int(part) for part in args.region.split(","))
    return [
        "-offset_x",
        str(x),
        "-offset_y",
        str(y),
        "-video_size",
        f"{width}x{height}",
        "-i",
        "desktop",
    ]


# Tác dụng: quay hình của đúng cửa sổ và thu hai nguồn âm thanh ở chế độ dùng chung.
# Input: tham số quay và thiết bị mặc định; không thay âm lượng hay cấu hình Windows.
# Output: video MP4, hai WAV bằng chứng và metadata cục bộ; lỗi quay được báo rõ.
def capture(args: argparse.Namespace) -> Path:
    import imageio_ffmpeg
    import numpy as np
    import soundcard as sc
    import soundfile as sf

    destination = args.output.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    raw_video = destination.with_name(destination.stem + "-video-only.mp4")
    mic_path = destination.with_name(destination.stem + "-mic.wav")
    system_path = destination.with_name(destination.stem + "-system.wav")
    log_path = destination.with_suffix(".ffmpeg.log")
    metadata_path = destination.with_suffix(".json")
    microphone = sc.default_microphone()
    speaker = sc.default_speaker()
    loopback = sc.get_microphone(speaker.id, include_loopback=True)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    rate, block = 48000, 4800
    levels = {"microphone_peak": 0.0, "system_peak": 0.0}
    frames = 0
    started = time.time()
    video_command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "warning",
        "-n",
        "-f",
        "gdigrab",
        "-framerate",
        "15",
        "-draw_mouse",
        "1",
        *source_arguments(args),
        "-t",
        str(args.seconds),
        "-vf",
        "pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        str(raw_video),
    ]

    # Tác dụng: thu đa kênh để tránh lỗi ghi một kênh của WASAPI và không phát ngược âm thanh.
    # Input: micro và loopback mặc định ở 48 kHz, cùng tiến trình video riêng.
    # Output: dữ liệu PCM thật liên tục và video của cửa sổ được chỉ định.
    with ExitStack() as stack:
        mic = stack.enter_context(microphone.recorder(samplerate=rate, channels=2))
        system = stack.enter_context(loopback.recorder(samplerate=rate, channels=2))
        mic_file = stack.enter_context(
            sf.SoundFile(
                mic_path,
                mode="x",
                samplerate=rate,
                channels=2,
                subtype="PCM_16",
            )
        )
        system_file = stack.enter_context(
            sf.SoundFile(
                system_path,
                mode="x",
                samplerate=rate,
                channels=2,
                subtype="PCM_16",
            )
        )
        log = stack.enter_context(log_path.open("x", encoding="utf-8"))
        process = subprocess.Popen(
            video_command,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=log,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        print("RECORDING_STARTED", destination, flush=True)
        try:
            for _ in range(args.seconds * rate // block):
                if args.stop_file and args.stop_file.exists():
                    break
                if process.poll() is not None:
                    if process.returncode == 0 and frames >= max(1, args.seconds - 1) * rate:
                        break
                    raise RuntimeError(f"Bộ quay cửa sổ đã dừng sớm. Xem {log_path}")
                mic_data = mic.record(numframes=block)
                system_data = system.record(numframes=block)
                mic_file.write(mic_data)
                system_file.write(system_data)
                frames += block
                levels["microphone_peak"] = max(
                    levels["microphone_peak"],
                    float(np.max(np.abs(mic_data))),
                )
                levels["system_peak"] = max(
                    levels["system_peak"],
                    float(np.max(np.abs(system_data))),
                )
        finally:
            if process.poll() is None:
                try:
                    process.stdin.write(b"q\n")
                    process.stdin.flush()
                except (BrokenPipeError, OSError):
                    pass
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            if process.stdin:
                process.stdin.close()
        if process.returncode != 0 or not raw_video.exists() or raw_video.stat().st_size < 1000:
            raise RuntimeError(f"Không tạo được video cửa sổ. Xem {log_path}")

    # Tác dụng: trộn tiếng bot và tiếng người dùng, giữ nguyên hình đã quay.
    # Input: video thô và hai tệp WAV thu thật, không có dữ liệu tổng hợp thay thế.
    # Output: video MP4 có AAC cùng metadata nguồn và mức tín hiệu để kiểm tra.
    merge = subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-n",
            "-i",
            str(raw_video),
            "-i",
            str(mic_path),
            "-i",
            str(system_path),
            "-filter_complex",
            "[1:a][2:a]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[a]",
            "-map",
            "0:v:0",
            "-map",
            "[a]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-shortest",
            str(destination),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if merge.returncode:
        raise RuntimeError(merge.stderr)
    metadata = {
        "window_title": args.title,
        "started_at_epoch": started,
        "audio_seconds": frames / rate,
        "elapsed_seconds": time.time() - started,
        "microphone": microphone.name,
        "loopback": loopback.name,
        "sample_rate": rate,
        **levels,
        "output": str(destination),
        "raw_video": str(raw_video),
    }
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metadata, ensure_ascii=False), flush=True)
    return destination


# Tác dụng: chạy bộ ghi khi được gọi trực tiếp và báo lỗi, không tự thao tác trình duyệt.
# Input: tham số dòng lệnh.
# Output: mã thoát thành công hoặc lỗi; tệp chỉ lưu cục bộ ở đường dẫn đã chọn.
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        capture(arguments())
    except (OSError, RuntimeError, ImportError) as exc:
        print(f"Không quay được demo: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
