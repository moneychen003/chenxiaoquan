#!/usr/bin/env python3
"""
增强版 YouTube 音频下载器 (v2 - 命令行调用)
- 使用 subprocess 调用 yt-dlp 命令行，确保正确加载 deno
- 结构化进度跟踪
- 生成 JSON 状态文件

用法:
    cd ~/projects/chenxiaoquan
    python3 scripts/download_with_progress.py [all|shorts]
"""
import os
import sys
import json
import subprocess
from datetime import datetime
from pathlib import Path

from common import setup_env
setup_env()

# 强制使用干净环境

PROJECT_DIR = Path(__file__).resolve().parent.parent
SCRIPT_NAME = sys.argv[1] if len(sys.argv) > 1 else "all"

if SCRIPT_NAME == "shorts":
    PLAYLIST_FILE = PROJECT_DIR / "metadata" / "shorts.txt"
    ARCHIVE_FILE = PROJECT_DIR / "metadata" / "downloaded_shorts.txt"
    DOWNLOAD_DIR = PROJECT_DIR / "downloads" / "shorts"
    LOG_PREFIX = "shorts"
else:
    PLAYLIST_FILE = PROJECT_DIR / "metadata" / "playlist.txt"
    ARCHIVE_FILE = PROJECT_DIR / "metadata" / "downloaded.txt"
    DOWNLOAD_DIR = PROJECT_DIR / "downloads"
    LOG_PREFIX = "all"

STATE_FILE = PROJECT_DIR / "metadata" / "download_state.json"
LOG_DIR = PROJECT_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
ARCHIVE_FILE.parent.mkdir(parents=True, exist_ok=True)
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / f"download_{LOG_PREFIX}_{datetime.now():%Y%m%d_%H%M%S}.log"

# yt-dlp 配置（路径/代理可在 .env 配置）
YT_DLP = os.getenv("YT_DLP", "yt-dlp")
DENO_PATH = os.getenv("DENO_PATH", "deno")
PROXY = os.getenv("HTTPS_PROXY", "")
COOKIES_FILE = os.getenv("COOKIES_FILE", str(PROJECT_DIR / "cookies.txt"))
FFMPEG = os.getenv("FFMPEG_PATH", "ffmpeg")


def log(msg):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_state():
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def parse_playlist(path):
    items = []
    if not path.exists():
        return items
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split("|")
            url = parts[0]
            title = parts[1] if len(parts) > 1 else "Unknown"
            items.append({"url": url, "title": title, "id": url.split("v=")[-1].split("&")[0]})
    return items


def build_archive_set(path):
    s = set()
    if not path.exists():
        return s
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                s.add(line.split()[-1] if " " in line else line)
    return s


def download_video(url, vid, title):
    """使用命令行 yt-dlp 下载单个视频"""
    cmd = [
        YT_DLP,
        "--cookies-from-browser", "chrome",  # 直接从 Chrome 读取 cookies
        "--proxy", PROXY,
        "--js-runtimes", f"deno:{DENO_PATH}",
        "--format", "bestaudio/best",
        "--extractor-args", "youtube:player_client=tv,web",
        "--ffmpeg-location", FFMPEG,
        "--download-archive", str(ARCHIVE_FILE),
        "--sleep-requests", "3",           # 请求间隔：1→3 秒（降低频率）
        "--sleep-interval", "10",          # 视频间隔：1→10 秒
        "--max-sleep-interval", "20",      # 最大间隔：3→20 秒
        "--concurrent-fragments", "1",     # 并发片段：3→1（降低并发）
        "-o", str(DOWNLOAD_DIR / "%(id)s.%(ext)s"),
        "-x",  # 提取音频
        "--audio-format", "mp3",
        "--audio-quality", "128K",
        "--no-remote-components",
        "--no-warnings",
        url,
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        output = result.stdout + result.stderr
        
        # 检查是否成功
        mp3_file = DOWNLOAD_DIR / f"{vid}.mp3"
        if mp3_file.exists():
            return True, f"成功：{mp3_file}"
        elif result.returncode == 0:
            return True, "完成（可能已归档）"
        else:
            # 提取错误信息
            for line in output.split("\n"):
                if "ERROR" in line or "Error" in line:
                    return False, line[:200]
            return False, f"退出码 {result.returncode}"
    except subprocess.TimeoutExpired:
        return False, "超时（>10 分钟）"
    except Exception as e:
        return False, str(e)


def main():
    items = parse_playlist(PLAYLIST_FILE)
    archived = build_archive_set(ARCHIVE_FILE)
    state = load_state()

    total = len(items)
    already_done = 0
    for item in items:
        vid = item["id"]
        if vid in archived or (DOWNLOAD_DIR / f"{vid}.mp3").exists():
            already_done += 1
            if vid not in state:
                state[vid] = {"status": "completed", "pct": 100.0, "title": item["title"]}
            else:
                state[vid]["status"] = "completed"
                state[vid]["pct"] = 100.0

    log(f"🚀 开始下载 - 总计：{total} | 已完成：{already_done} | 待处理：{total - already_done}")
    save_state(state)

    success_count = 0
    fail_count = 0
    failed_videos = []

    for i, item in enumerate(items, 1):
        vid = item["id"]
        title = item["title"]

        if vid in archived or (DOWNLOAD_DIR / f"{vid}.mp3").exists():
            continue

        log(f"[{i}/{total}] 下载：{title} [{vid}]")
        state[vid] = {"status": "downloading", "pct": 0.0, "title": title}
        save_state(state)

        success, msg = download_video(item["url"], vid, title)
        
        if success:
            success_count += 1
            state[vid] = {"status": "completed", "pct": 100.0, "title": title}
            log(f"  ✅ {msg}")
        else:
            fail_count += 1
            state[vid] = {"status": "failed", "pct": 0.0, "title": title, "error": msg}
            failed_videos.append({"id": vid, "title": title, "url": item["url"], "error": msg})
            log(f"  ❌ {msg}")
        
        save_state(state)

    # 生成失败列表
    if failed_videos:
        fail_list_file = LOG_DIR / f"failed_{LOG_PREFIX}_{datetime.now():%Y%m%d}.md"
        with open(fail_list_file, "w", encoding="utf-8") as f:
            f.write(f"# 无法下载的视频列表 ({LOG_PREFIX})\n\n")
            f.write(f"**生成时间**: {datetime.now():%Y-%m-%d %H:%M}\n")
            f.write(f"**总数**: {len(failed_videos)}\n\n")
            f.write("| 序号 | 标题 | ID | 错误 |\n")
            f.write("|------|------|-----|------|\n")
            for i, v in enumerate(failed_videos, 1):
                url = f"https://www.youtube.com/watch?v={v['id']}"
                f.write(f"| {i} | {v['title']} | [{v['id']}]({url}) | {v['error'][:50]} |\n")
        log(f"📄 失败列表已保存：{fail_list_file}")

    log(f"📊 完成 - 成功：{success_count} | 失败：{fail_count}")
    
    # 发送 Telegram 通知
    try:
        from pathlib import Path
        import urllib.request
        import json as json_lib
        
        token = os.getenv("TELEGRAM_BOT_TOKEN", "")
        chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
        if token and chat_id:
            text = f"📊 YouTube 下载完成\n\n✅ 成功：{success_count}\n❌ 失败：{fail_count}\n📄 详情：{LOG_PREFIX}_{datetime.now():%Y%m%d}.log"
            url = f"https://api.telegram.org/bot{token}/sendMessage?chat_id={chat_id}&text={urllib.request.quote(text)}"
            urllib.request.urlopen(url, timeout=10)
    except Exception:
        pass


if __name__ == "__main__":
    main()
