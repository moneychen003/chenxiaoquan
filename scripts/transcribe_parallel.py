#!/usr/bin/env python3
"""
Faster-Whisper 并行转录脚本
用法：python transcribe_parallel.py [worker_id] [total_workers]
例如:
  python transcribe_parallel.py 0 3  # 第 1 个 worker，共 3 个
  python transcribe_parallel.py 1 3  # 第 2 个 worker
  python transcribe_parallel.py 2 3  # 第 3 个 worker
"""

import os
import sys
import json
from pathlib import Path
from datetime import datetime

from common import setup_env
setup_env()

# 配置
PROJECT_ROOT = Path(__file__).parent.parent
VIDEO_DIR = PROJECT_ROOT / "downloads"
SHORTS_DIR = PROJECT_ROOT / "downloads" / "shorts"
RAW_DIR = PROJECT_ROOT / "transcripts" / "raw"
SHORTS_RAW_DIR = PROJECT_ROOT / "transcripts" / "shorts"
LOG_FILE = PROJECT_ROOT / "logs" / f"transcribe_parallel_worker{sys.argv[1] if len(sys.argv) > 1 else 0}.log"

# Worker 配置
WORKER_ID = int(sys.argv[1]) if len(sys.argv) > 1 else 0
TOTAL_WORKERS = int(sys.argv[2]) if len(sys.argv) > 2 else 3

# Faster-Whisper 配置
MODEL = os.getenv("WHISPER_MODEL", "medium")
LANGUAGE = os.getenv("WHISPER_LANG", "zh")
COMPUTE_TYPE = "int8"


model = None


def get_model():
    global model
    if model is None:
        from faster_whisper import WhisperModel
        log(f"[Worker {WORKER_ID}] 加载模型：{MODEL}")
        model = WhisperModel(MODEL, device="cpu", compute_type=COMPUTE_TYPE)
        log(f"[Worker {WORKER_ID}] 模型加载完成")
    return model


def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def get_all_files():
    files = []
    for d in [VIDEO_DIR, SHORTS_DIR]:
        if not d.exists():
            continue
        for mp3 in sorted(d.glob("*.mp3")):
            if d.name == "shorts":
                out_dir = SHORTS_RAW_DIR
            else:
                out_dir = RAW_DIR
            out_dir.mkdir(parents=True, exist_ok=True)
            out_txt = out_dir / f"{mp3.stem}.txt"
            # 如果已存在输出文件，跳过
            if out_txt.exists() and out_txt.stat().st_size > 0:
                continue
            files.append((mp3, out_txt))
    return files


def transcribe_one(mp3_path, out_txt):
    out_dir = out_txt.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    log(f"[Worker {WORKER_ID}] 开始转录：{mp3_path.name}")

    try:
        whisp_model = get_model()
        segments, info = whisp_model.transcribe(
            str(mp3_path),
            language=LANGUAGE,
            beam_size=5,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500, speech_pad_ms=200),
        )
        log(f"[Worker {WORKER_ID}]   语言：{info.language} ({info.language_probability:.2f})")

        text_parts = [segment.text.strip() for segment in segments]
        full_text = " ".join(text_parts)

        with open(out_txt, "w", encoding="utf-8") as f:
            f.write(full_text)

        log(f"[Worker {WORKER_ID}]   ✓ 完成：{mp3_path.name} ({len(full_text)} 字符)")
        return True

    except Exception as e:
        log(f"[Worker {WORKER_ID}]   ❌ 失败：{mp3_path.name}, 错误：{e}")
        return False


def main():
    log("=" * 60)
    log(f"Faster-Whisper 并行转录 - Worker {WORKER_ID + 1}/{TOTAL_WORKERS}")
    log(f"模型：{MODEL}, 语言：{LANGUAGE}")
    log("=" * 60)

    all_files = get_all_files()
    # 按 worker ID 分配文件（轮询分配）
    my_files = [f for i, f in enumerate(all_files) if i % TOTAL_WORKERS == WORKER_ID]

    log(f"总文件：{len(all_files)}, 本 worker 分配：{len(my_files)} 个")
    log("=" * 60)

    success = 0
    fail = 0

    for idx, (mp3_path, out_txt) in enumerate(my_files, start=1):
        ok = transcribe_one(mp3_path, out_txt)
        if ok:
            success += 1
        else:
            fail += 1
        log(f"[Worker {WORKER_ID}] 进度：{idx}/{len(my_files)} (成功:{success}, 失败:{fail})")

    log("=" * 60)
    log(f"[Worker {WORKER_ID}] 完成！成功:{success}, 失败:{fail}")
    log("=" * 60)


if __name__ == "__main__":
    main()
