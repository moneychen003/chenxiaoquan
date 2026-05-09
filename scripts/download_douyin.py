#!/usr/bin/env python3
"""
下载抖音视频并提取音频
支持：单个视频链接、用户主页链接
"""

import os
import sys
import re
import json
import subprocess
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
DOWNLOAD_DIR = PROJECT_ROOT / "downloads" / "douyin"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

def extract_video_id(url: str) -> str | None:
    """从抖音链接提取视频 ID"""
    patterns = [
        r'/video/(\d+)',
        r'/share/video/(\d+)',
        r'vid=(\d+)',
        r'v.douyin.com/[^/]+/(\d+)',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None

def download_with_yt_dlp(url: str) -> bool:
    """使用 yt-dlp 下载抖音视频"""
    cmd = [
        str(PROJECT_ROOT / "scripts" / "yt-dlp"),
        "--extract-audio",
        "--audio-format", "mp3",
        "--audio-quality", "192K",
        "--output", str(DOWNLOAD_DIR / "%(uploader)s_%(id)s.%(ext)s"),
        "--ignore-errors",
        "--no-warnings",
        "--no-overwrites",
        url
    ]
    
    print(f"→ 尝试使用 yt-dlp 下载...")
    print(f"  URL: {url}")
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode == 0:
            print(f"✓ 下载成功")
            print(result.stdout)
            return True
        else:
            print(f"✗ yt-dlp 失败:")
            print(result.stderr)
            return False
    except subprocess.TimeoutExpired:
        print("✗ 下载超时")
        return False
    except Exception as e:
        print(f"✗ 错误：{e}")
        return False

def main():
    if len(sys.argv) < 2:
        print("用法：python3 scripts/download_douyin.py <抖音链接>")
        print("示例：python3 scripts/download_douyin.py 'https://www.douyin.com/video/7625473303453608783'")
        sys.exit(1)
    
    url = sys.argv[1]
    video_id = extract_video_id(url)
    
    if not video_id:
        print(f"✗ 无法从 URL 提取视频 ID: {url}")
        print("请确保是有效的抖音视频链接")
        sys.exit(1)
    
    print(f"→ 视频 ID: {video_id}")
    print(f"→ 保存目录：{DOWNLOAD_DIR}")
    print()
    
    # 尝试下载
    success = download_with_yt_dlp(url)
    
    if not success:
        print()
        print("⚠️  yt-dlp 下载失败，可能需要登录")
        print()
        print("解决方案:")
        print("1. 在 Chrome 浏览器中登录抖音 (www.douyin.com)")
        print("2. 然后运行：bash scripts/download_douyin.sh '<链接>'")
        print("   (该脚本会自动使用 Chrome 的 cookies)")
        print()
        print("或者:")
        print("1. 在抖音 App 中分享视频，选择'复制链接'")
        print("2. 链接格式应该是：https://v.douyin.com/xxxxx")
        print("3. 再次运行此脚本")
        sys.exit(1)
    
    # 显示下载结果
    print()
    print("→ 已下载的音频文件:")
    mp3_files = list(DOWNLOAD_DIR.glob("*.mp3"))
    if mp3_files:
        for f in mp3_files:
            size_mb = f.stat().st_size / 1024 / 1024
            print(f"  ✓ {f.name} ({size_mb:.1f} MB)")
    else:
        print("  (暂无 MP3 文件)")

if __name__ == "__main__":
    main()
