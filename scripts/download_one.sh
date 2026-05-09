#!/bin/bash
# 下载单个 YouTube 视频音频
# 用法: bash scripts/download_one.sh "https://www.youtube.com/watch?v=xxxxx"

set -euo pipefail

cd "$(dirname "$0")/.."
unset PYTHONHOME
unset PYTHONPATH
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

URL="${1:-}"
if [ -z "$URL" ]; then
    echo "错误: 请提供 YouTube 视频链接"
    echo "用法: bash scripts/download_one.sh \"https://www.youtube.com/watch?v=xxxxx\""
    exit 1
fi

DOWNLOAD_DIR="./downloads"
mkdir -p "$DOWNLOAD_DIR"

echo "→ 正在下载单个视频音频..."
echo "  URL: $URL"
echo ""

yt-dlp \
    --no-overwrites \
    --extract-audio \
    --audio-format mp3 \
    --audio-quality 192K \
    --output "$DOWNLOAD_DIR/%(id)s.%(ext)s" \
    --ignore-errors \
    --no-warnings \
    "$URL"

# 清理临时文件
find "$DOWNLOAD_DIR" -name "*.webm" -delete
find "$DOWNLOAD_DIR" -name "*.m4a" -delete
find "$DOWNLOAD_DIR" -name "*.opus" -delete

echo ""
echo "✓ 下载完成，文件保存在: $DOWNLOAD_DIR"
