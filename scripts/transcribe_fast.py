#!/usr/bin/env python3
"""
Whisper 批量转录脚本（并行加速版）
- 支持并行处理（默认 2 个并发）
- 超时时间延长到 30 分钟（大文件友好）
- 实时进度显示

用法:
    cd ~/projects/chenxiaoquan
    # 默认 2 个并发
    nohup python3 scripts/transcribe_fast.py > logs/transcribe_fast_nohup.out 2>&1 &
    
    # 自定义并发数（4 个）
    export WHISPER_PARALLEL=4 && nohup python3 scripts/transcribe_fast.py > logs/transcribe_fast_nohup.out 2>&1 &
"""

import os
import sys
import json
import subprocess
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from common import setup_env
setup_env()

# 配置
PROJECT_ROOT = Path(__file__).parent.parent
VIDEO_DIR = PROJECT_ROOT / "downloads"
SHORTS_DIR = PROJECT_ROOT / "downloads" / "shorts"
RAW_DIR = PROJECT_ROOT / "transcripts" / "raw"
SHORTS_RAW_DIR = PROJECT_ROOT / "transcripts" / "shorts"
PROGRESS_FILE = PROJECT_ROOT / "metadata" / "transcribe_progress.json"
LOG_FILE = PROJECT_ROOT / "logs" / "transcribe_fast.log"

# Whisper 配置
MODEL = os.getenv("WHISPER_MODEL", "base")  # 可以改 large-v3
LANGUAGE = os.getenv("WHISPER_LANG", "Chinese")
PARALLEL = int(os.getenv("WHISPER_PARALLEL", "1"))  # 并发数，默认 1（单线程）
TIMEOUT = int(os.getenv("WHISPER_TIMEOUT", "1800"))  # 超时时间，默认 30 分钟

# 确保 PATH 包含 whisper



def log(msg):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")
        f.flush()  # 实时刷新日志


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


def transcribe_one(mp3_path, out_txt):
    """调用 whisper 转录单个文件"""
    out_dir = out_txt.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        "whisper",
        str(mp3_path),
        "--model", MODEL,
        "--language", LANGUAGE,
        "--output_format", "txt",
        "--output_dir", str(out_dir),
        "--fp16", "False",
    ]

    log(f"开始转录：{mp3_path.name}")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        log(f"  ❌ 转录超时：{mp3_path.name} (超过 {TIMEOUT}秒)")
        return False
    except Exception as e:
        log(f"  ❌ 转录异常：{mp3_path.name}, 错误：{e}")
        return False

    if result.returncode != 0:
        log(f"  ❌ 转录失败：{mp3_path.name}")
        if result.stderr:
            log(f"     stderr: {result.stderr[:200]}")
        return False

    # whisper 默认输出文件名是 {stem}.txt
    whisper_txt = out_dir / f"{mp3_path.stem}.txt"
    if whisper_txt.exists():
        log(f"  ✓ 转录完成：{mp3_path.name} -> {whisper_txt.name}")
        return True
    else:
        log(f"  ⚠️ 输出文件未找到：{mp3_path.name}")
        return False


def main():
    log("=" * 60)
    log("Whisper 批量转录启动（并行加速版）")
    log(f"模型：{MODEL}, 语言：{LANGUAGE}")
    log(f"并发数：{PARALLEL}, 超时：{TIMEOUT}秒")
    log("=" * 60)

    pending = get_pending_files()
    processed = load_progress()
    remaining = [(mp3, out) for mp3, out in pending if mp3.stem not in processed]

    total = len(pending)
    done = len(processed)
    log(f"总音频：{total}, 已完成：{done}, 待处理：{len(remaining)}")
    log("=" * 60)

    success = 0
    fail = 0

    # 使用线程池并行处理
    with ThreadPoolExecutor(max_workers=PARALLEL) as executor:
        futures = {executor.submit(transcribe_one, mp3, out): (mp3, out) 
                   for mp3, out in remaining}
        
        for idx, future in enumerate(as_completed(futures), start=1):
            mp3_path, out_txt = futures[future]
            try:
                ok = future.result()
                if ok:
                    processed.add(mp3_path.stem)
                    save_progress(processed)
                    success += 1
                else:
                    fail += 1
            except Exception as e:
                log(f"  ❌ 主循环异常：{mp3_path.name}, 错误：{e}")
                fail += 1

            # 实时进度
            pct = idx * 100 / len(remaining)
            log(f"进度：{idx}/{len(remaining)} ({pct:.1f}%) | 成功:{success}, 失败:{fail}")

    log("=" * 60)
    log(f"转录完成！成功：{success}, 失败：{fail}, 总计处理：{len(processed)}/{total}")
    log("=" * 60)


if __name__ == "__main__":
    main()
