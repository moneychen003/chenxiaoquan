#!/bin/bash
# 下载抖音视频并提取音频
# 用法: bash scripts/download_douyin.sh "https://www.douyin.com/user/xxx"

set -euo pipefail

cd "$(dirname "$0")/.."
unset PYTHONHOME
unset PYTHONPATH
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

URL="${1:-}"
if [ -z "$URL" ]; then
    echo "错误：请提供抖音视频链接或用户主页链接"
    echo "用法：bash scripts/download_douyin.sh \"https://www.douyin.com/user/xxx\""
    exit 1
fi

DOWNLOAD_DIR="./downloads/douyin"
mkdir -p "$DOWNLOAD_DIR"

echo "→ 正在下载抖音视频音频..."
echo "  URL: $URL"
echo "  保存目录：$DOWNLOAD_DIR"
echo ""

# 使用 yt-dlp 下载抖音并直接提取音频
yt-dlp \
    --no-overwrites \
    --extract-audio \
    --audio-format mp3 \
    --audio-quality 192K \
    --output "$DOWNLOAD_DIR/%(uploader)s_%(id)s.%(ext)s" \
    --ignore-errors \
    --no-warnings \
    --cookies-from-browser chrome \
    "$URL"

echo ""
echo "✓ 下载完成，文件保存在：$DOWNLOAD_DIR"
echo ""
echo "→ 查看下载的文件："
ls -lh "$DOWNLOAD_DIR"/*.mp3 2>/dev/null || echo "（暂无 MP3 文件）"
