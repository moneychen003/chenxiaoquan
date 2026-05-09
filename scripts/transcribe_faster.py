#!/usr/bin/env python3
"""
Faster-Whisper 批量转录脚本（Python 版）
比官方 Whisper 快 4-5 倍，内存占用降低 50%+

用法:
    cd ~/projects/chenxiaoquan
    nohup python3 scripts/transcribe_faster.py > logs/transcribe_faster_nohup.out 2>&1 &

环境变量:
    WHISPER_MODEL: 模型大小 (tiny/base/small/medium/large-v3), 默认 medium
    WHISPER_LANG: 语言，默认 Chinese
"""

import os
import sys
import json
from pathlib import Path
from datetime import datetime

# 配置
PROJECT_ROOT = Path(__file__).parent.parent
VIDEO_DIR = PROJECT_ROOT / "downloads"
SHORTS_DIR = PROJECT_ROOT / "downloads" / "shorts"
RAW_DIR = PROJECT_ROOT / "transcripts" / "raw"
SHORTS_RAW_DIR = PROJECT_ROOT / "transcripts" / "shorts"
PROGRESS_FILE = PROJECT_ROOT / "metadata" / "transcribe_progress.json"
LOG_FILE = PROJECT_ROOT / "logs" / "transcribe_faster.log"

# Faster-Whisper 配置
MODEL = os.getenv("WHISPER_MODEL", "medium")  # medium: ~1GB 内存，速度快精度高
LANGUAGE = os.getenv("WHISPER_LANG", "zh")  # zh = Chinese

# 确保 PATH 正确


# 导入 faster-whisper
from faster_whisper import WhisperModel

from common import setup_env
setup_env()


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


# 全局模型实例（避免重复加载）
_model = None


def get_model():
    """获取或创建 Whisper 模型实例"""
    global _model
    if _model is None:
        log(f"加载 Faster-Whisper 模型：{MODEL} (设备：CPU, 精度：int8)")
        # device="cpu" 或 "cuda"（如果有 GPU）
        # compute_type="int8" 量化，速度更快内存更少
        _model = WhisperModel(MODEL, device="cpu", compute_type="int8")
        log("模型加载完成")
    return _model


def transcribe_one(mp3_path, out_txt):
    """使用 Faster-Whisper 转录单个文件"""
    out_dir = out_txt.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    model = get_model()
    
    log(f"开始转录：{mp3_path.name}")
    try:
        # faster-whisper API: segments 是生成器，需要迭代
        segments, info = model.transcribe(
            str(mp3_path),
            language=LANGUAGE.lower() if LANGUAGE else None,
            vad_filter=True,  # 语音活动检测，跳过静音部分
            vad_parameters=dict(min_silence_duration_ms=500),
        )
        
        # 收集所有转录文本
        lines = []
        for segment in segments:
            lines.append(segment.text.strip())
        
        text = " ".join(lines)
        
        # 写入输出文件
        with open(out_txt, "w", encoding="utf-8") as f:
            f.write(text)
        
        log(f"  ✓ 转录完成：{mp3_path.name} -> {out_txt.name} ({len(text)} 字符)")
        return True
        
    except Exception as e:
        log(f"  ❌ 转录异常：{mp3_path.name}, 错误：{e}")
        return False


def main():
    log("=" * 50)
    log("Faster-Whisper 批量转录启动")
    log(f"模型：{MODEL}, 语言：{LANGUAGE}")
    log("速度：比官方 Whisper 快 4-5 倍")
    log("=" * 50)

    pending = get_pending_files()
    processed = load_progress()
    remaining = [(mp3, out) for mp3, out in pending if mp3.stem not in processed]

    total = len(pending)
    done = len(processed)
    log(f"总音频：{total}, 已完成：{done}, 待处理：{len(remaining)}")
    log("=" * 50)

    success = 0
    fail = 0

    for idx, (mp3_path, out_txt) in enumerate(remaining, start=1):
        try:
            ok = transcribe_one(mp3_path, out_txt)
            if ok:
                processed.add(mp3_path.stem)
                save_progress(processed)
                success += 1
            else:
                fail += 1
        except Exception as e:
            log(f"  ❌ 主循环异常：{mp3_path.name}, 错误：{e}")
            fail += 1

        log(f"进度：{idx}/{len(remaining)} (成功:{success}, 失败:{fail})")

    log("=" * 50)
    log(f"转录完成！成功：{success}, 失败：{fail}, 总计处理：{len(processed)}/{total}")
    log("=" * 50)


if __name__ == "__main__":
    main()
