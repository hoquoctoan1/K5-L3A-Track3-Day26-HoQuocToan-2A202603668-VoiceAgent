"""Thu micro và tiếng bot cục bộ để ghép với bản ghi trực tiếp của trình duyệt."""

from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from contextlib import ExitStack
from pathlib import Path


# Tác dụng: thu hai nguồn âm thanh khi người dùng đã yêu cầu quay demo.
# Input: tiền tố tệp, thời lượng tối đa và tệp báo dừng tùy chọn.
# Output: hai WAV PCM và metadata thời gian; không phát, tải lên hoặc đổi âm lượng.
def main() -> None:
    import numpy as np
    import soundcard as sc
    import soundfile as sf

    parser = argparse.ArgumentParser()
    parser.add_argument("--prefix", type=Path, required=True)
    parser.add_argument("--seconds", type=int, default=115)
    parser.add_argument("--stop-file", type=Path)
    args = parser.parse_args()
    if not 1 <= args.seconds <= 120:
        parser.error("Thời lượng phải trong khoảng 1–120 giây.")
    args.prefix.parent.mkdir(parents=True, exist_ok=True)
    microphone = sc.default_microphone()
    loopback = sc.get_microphone(sc.default_speaker().id, include_loopback=True)
    rate, block = 48000, 4800
    frames = 0
    peak_mic = peak_system = 0.0
    with ExitStack() as stack:
        mic = stack.enter_context(microphone.recorder(samplerate=rate, channels=2, blocksize=9600))
        system = stack.enter_context(loopback.recorder(samplerate=rate, channels=2, blocksize=9600))
        mic_file = stack.enter_context(
            sf.SoundFile(
                str(args.prefix) + "-mic.wav",
                mode="x",
                samplerate=rate,
                channels=2,
                subtype="PCM_16",
            )
        )
        system_file = stack.enter_context(
            sf.SoundFile(
                str(args.prefix) + "-system.wav",
                mode="x",
                samplerate=rate,
                channels=2,
                subtype="PCM_16",
            )
        )
        # Tác dụng: bắt đầu mốc thu sau khi thiết bị sẵn sàng, giữ cảnh báo để kiểm tra chất lượng.
        # Input: hai bộ thu đang mở và đồng hồ thật.
        # Output: thời điểm bắt đầu, số mẫu và mức tín hiệu của từng nguồn.
        with warnings.catch_warnings(record=True) as capture_warnings:
            mic.record(numframes=None)
            system.record(numframes=None)
            started = time.time()
            print(json.dumps({"event": "AUDIO_RECORDING_STARTED", "epoch": started}), flush=True)
            for _ in range(args.seconds * rate // block):
                if args.stop_file and args.stop_file.exists():
                    break
                mic_data = mic.record(numframes=block)
                system_data = system.record(numframes=block)
                mic_file.write(mic_data)
                system_file.write(system_data)
                frames += block
                peak_mic = max(peak_mic, float(np.max(np.abs(mic_data))))
                peak_system = max(peak_system, float(np.max(np.abs(system_data))))
            warning_count = len(capture_warnings)
    metadata = {
        "started_at_epoch": started,
        "audio_seconds": frames / rate,
        "elapsed_seconds": time.time() - started,
        "microphone": microphone.name,
        "loopback": loopback.name,
        "microphone_peak": peak_mic,
        "system_peak": peak_system,
        "capture_warning_count": warning_count,
    }
    Path(str(args.prefix) + "-audio.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(metadata, ensure_ascii=False), flush=True)


# Tác dụng: chỉ mở bộ thu khi được gọi trực tiếp, không chạy lúc import.
# Input: tham số dòng lệnh.
# Output: âm thanh cục bộ hoặc thông báo lỗi với mã thoát thất bại.
if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        main()
    except (OSError, RuntimeError, ImportError) as exc:
        print(f"Không thu được âm thanh demo: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
