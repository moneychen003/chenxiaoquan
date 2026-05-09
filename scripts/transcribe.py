#!/usr/bin/env python3
"""
Faster-Whisper 批量转录脚本（Python 版）
比 openai-whisper 更快更稳定，支持 medium 模型

用法:
    cd ~/projects/chenxiaoquan
    nohup python3 scripts/transcribe.py > logs/transcribe_py_nohup.out 2>&1 &
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime

from common import setup_env
setup_env()

from faster_whisper import WhisperModel

# 配置
PROJECT_ROOT = Path(__file__).parent.parent
VIDEO_DIR = PROJECT_ROOT / "downloads"
SHORTS_DIR = PROJECT_ROOT / "downloads" / "shorts"
RAW_DIR = PROJECT_ROOT / "transcripts" / "raw"
SHORTS_RAW_DIR = PROJECT_ROOT / "transcripts" / "shorts"
PROGRESS_FILE = PROJECT_ROOT / "metadata" / "transcribe_progress.json"
LOG_FILE = PROJECT_ROOT / "logs" / "transcribe_py.log"

# Faster-Whisper 配置
MODEL = os.getenv("WHISPER_MODEL", "medium")  # medium: 速度快精度高
LANGUAGE = os.getenv("WHISPER_LANG", "zh")  # zh = Chinese


def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_progress():
    if PROGRESS_FILE.exists():
        return set(json.loads(PROGRESS_FILE.read_text()))
    return set()


def save_progress(processed):
    PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(PROGRESS_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(processed), f, ensure_ascii=False, indent=2)


def get_pending_files():
    """获取所有待转录的 mp3 文件"""
    files = []
    for d in [VIDEO_DIR, SHORTS_DIR]:
        if not d.exists():
            continue
        for mp3 in sorted(d.glob("*.mp3")):
            # 判断输出目标目录
            if d.name == "shorts":
                out_dir = SHORTS_RAW_DIR
            else:
                out_dir = RAW_DIR
            out_dir.mkdir(parents=True, exist_ok=True)
            out_txt = out_dir / f"{mp3.stem}.txt"
            files.append((mp3, out_txt))
    return files


def transcribe_one(model, mp3_path, out_txt):
    """用 Faster-Whisper 转录单个文件"""
    out_txt.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    log(f"开始转录: {mp3_path.name}")
    try:
        segments, info = model.transcribe(str(mp3_path), beam_size=5, language=LANGUAGE)
        text = "\n".join([s.text for s in segments])
        out_txt.write_text(text, encoding="utf-8")
        elapsed = time.time() - start
        log(f"  ✓ 转录完成: {mp3_path.name} -> {out_txt.name} ({elapsed:.0f}s, {len(text)} 字符)")
        return True
    except Exception as e:
        log(f"  ❌ 转录异常: {mp3_path.name}, 错误: {e}")
        return False


def main():
    log("=" * 50)
    log("Faster-Whisper 批量转录启动")
    log(f"模型: {MODEL}, 语言: {LANGUAGE}")

    log("🔄 加载模型...")
    try:
        model = WhisperModel(MODEL, device="cpu", compute_type="int8")
        log("✅ 模型加载完成")
    except Exception as e:
        log(f"❌ 模型加载失败: {e}")
        return

    pending = get_pending_files()
    processed = load_progress()
    remaining = [(mp3, out) for mp3, out in pending if mp3.stem not in processed]

    total = len(pending)
    done = len(processed)
    log(f"总音频: {total}, 已完成: {done}, 待处理: {len(remaining)}")
    log("=" * 50)

    success = 0
    fail = 0

    for idx, (mp3_path, out_txt) in enumerate(remaining, start=1):
        try:
            ok = transcribe_one(model, mp3_path, out_txt)
            if ok:
                processed.add(mp3_path.stem)
                save_progress(processed)
                success += 1
            else:
                fail += 1
        except Exception as e:
            log(f"  ❌ 主循环异常: {mp3_path.name}, 错误: {e}")
            fail += 1

        log(f"进度: {idx}/{len(remaining)} (成功:{success}, 失败:{fail})")

    log("=" * 50)
    log(f"转录完成! 成功: {success}, 失败: {fail}, 总计处理: {len(processed)}/{total}")
    log("=" * 50)


if __name__ == "__main__":
    main()
