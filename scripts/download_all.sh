#!/bin/bash
# 下载全部 992 个视频音频
# 用法: bash scripts/download_all.sh

cd "$(dirname "$0")/.."
unset PYTHONHOME
unset PYTHONPATH
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

CHANNEL_URL="https://www.youtube.com/YOUR_TARGET_CHANNEL/videos"
DOWNLOAD_DIR="./downloads"
META_DIR="./metadata"
LOG_DIR="./logs"
PLAYLIST_FILE="$META_DIR/playlist.txt"
ARCHIVE_FILE="$META_DIR/downloaded.txt"

mkdir -p "$DOWNLOAD_DIR" "$META_DIR" "$LOG_DIR"
touch "$ARCHIVE_FILE"

TOTAL=$(wc -l < "$PLAYLIST_FILE" | tr -d ' ')
DOWNLOADED=$(find "$DOWNLOAD_DIR" -name "*.mp3" -type f | wc -l | tr -d ' ')

echo "========================================"
echo "  陈小全价值投资 - 音频批量下载 (全部)"
echo "========================================"
echo "  总计: $TOTAL 个视频"
echo "  已完成: $DOWNLOADED 个"
echo "  剩余: $((TOTAL - DOWNLOADED)) 个"
echo "========================================"
echo ""

LOG_FILE="$LOG_DIR/download_all_$(date +%Y%m%d_%H%M%S).log"

echo "→ 开始下载，日志保存在:"
echo "  $LOG_FILE"
echo ""

export HTTP_PROXY=""
export HTTPS_PROXY=""
export ALL_PROXY=""

YTDLP="./scripts/yt-dlp"

$YTDLP \
    --download-archive "$ARCHIVE_FILE" \
    --no-overwrites \
    --extract-audio \
    --audio-format mp3 \
    --audio-quality 128K \
    --output "$DOWNLOAD_DIR/%(id)s.%(ext)s" \
    --postprocessor-args "ffmpeg:-vn" \
    --ffmpeg-location "/opt/homebrew/bin/ffmpeg" \
    --js-runtimes "deno:/opt/homebrew/bin/deno" \
    --ignore-errors \
    --no-warnings \
    --sleep-requests 1 \
    --sleep-interval 1 \
    --max-sleep-interval 3 \
    --concurrent-fragments 2 \
    ${HTTPS_PROXY:+--proxy "$HTTPS_PROXY"} \
    --cookies-from-browser chrome \
    --batch-file "$PLAYLIST_FILE" \
    2>&1 | tee "$LOG_FILE"

# 清理临时文件
find "$DOWNLOAD_DIR" -name "*.webm" -delete
find "$DOWNLOAD_DIR" -name "*.m4a" -delete
find "$DOWNLOAD_DIR" -name "*.opus" -delete

NEW_DOWNLOADED=$(find "$DOWNLOAD_DIR" -name "*.mp3" -type f | wc -l | tr -d ' ')
echo ""
echo "========================================"
echo "  下载完成!"
echo "  总计: $TOTAL 个视频"
echo "  已完成: $NEW_DOWNLOADED 个"
echo "  缺失: $((TOTAL - NEW_DOWNLOADED)) 个"
echo "========================================"
