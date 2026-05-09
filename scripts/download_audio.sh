#!/bin/bash
# 陈小全价值投资 YouTube 音频批量下载脚本
# 用法: cd ~/projects/chenxiaoquan && bash scripts/download_audio.sh

set -euo pipefail

# ===== 配置 =====
CHANNEL_URL="https://www.youtube.com/YOUR_TARGET_CHANNEL/videos"
DOWNLOAD_DIR="~/projects/chenxiaoquan/downloads"
META_DIR="~/projects/chenxiaoquan/metadata"
LOG_DIR="~/projects/chenxiaoquan/logs"
PLAYLIST_FILE="$META_DIR/playlist.txt"
META_CSV="$META_DIR/videos.csv"
META_JSON="$META_DIR/videos.json"

# 解决 CoPaw 环境 PYTHONHOME 冲突
unset PYTHONHOME
unset PYTHONPATH
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

# 确保目录存在
mkdir -p "$DOWNLOAD_DIR" "$META_DIR" "$LOG_DIR"

echo "========================================"
echo "  陈小全价值投资 - 音频批量下载"
echo "========================================"
echo ""

# ===== 步骤1: 获取视频列表 =====
if [ -f "$PLAYLIST_FILE" ] && [ -s "$PLAYLIST_FILE" ]; then
    VIDEO_COUNT=$(wc -l < "$PLAYLIST_FILE" | tr -d ' ')
    echo "✓ 发现已有播放列表: $PLAYLIST_FILE ($VIDEO_COUNT 个视频)"
    echo "  如需重新获取列表，请删除该文件后重跑脚本"
    echo ""
else
    echo "→ 正在从 YouTube 获取视频列表..."
    echo "  频道: $CHANNEL_URL"
    yt-dlp --flat-playlist \
        --print "%(webpage_url)s|%(title)s|%(upload_date)s" \
        "$CHANNEL_URL" > "$PLAYLIST_FILE" 2>"$LOG_DIR/playlist_error.log"
    VIDEO_COUNT=$(wc -l < "$PLAYLIST_FILE" | tr -d ' ')
    echo "✓ 获取完成，共 $VIDEO_COUNT 个视频"
    echo ""
fi

# ===== 步骤2: 生成元数据 CSV 和 JSON =====
echo "→ 正在生成元数据文件..."
{
    echo "video_id,title,upload_date,url,audio_file"
    while IFS='|' read -r url title upload_date; do
        video_id=$(echo "$url" | sed 's/.*v=//')
        safe_title=$(echo "$title" | sed 's/"/""/g')
        audio_file="$DOWNLOAD_DIR/${video_id}.mp3"
        echo "\"$video_id\",\"$safe_title\",\"$upload_date\",\"$url\",\"$audio_file\""
    done < "$PLAYLIST_FILE"
} > "$META_CSV"

python3 -c "
import csv, json, sys
csv_file = '$META_CSV'
json_file = '$META_JSON'
with open(csv_file, 'r', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    rows = list(reader)
with open(json_file, 'w', encoding='utf-8') as f:
    json.dump(rows, f, ensure_ascii=False, indent=2)
print(f'  CSV: {len(rows)} 条记录 → {csv_file}')
print(f'  JSON: {len(rows)} 条记录 → {json_file}')
"
echo ""

# ===== 步骤3: 统计下载进度 =====
TOTAL=$VIDEO_COUNT
DOWNLOADED=$(find "$DOWNLOAD_DIR" -name "*.mp3" -type f | wc -l | tr -d ' ')
REMAINING=$((TOTAL - DOWNLOADED))
echo "→ 下载进度: $DOWNLOADED / $TOTAL (剩余 $REMAINING 个)"
echo ""

# ===== 步骤4: 批量下载音频 =====
echo "→ 开始下载音频 (mp3 192k)..."
echo "  下载目录: $DOWNLOAD_DIR"
echo "  已下载的视频会自动跳过"
echo "  按 Ctrl+C 可暂停，下次重启会继续"
echo ""

LOG_FILE="$LOG_DIR/download_$(date +%Y%m%d_%H%M%S).log"

# 使用 yt-dlp 的 archive 功能实现断点续传
ARCHIVE_FILE="$META_DIR/downloaded.txt"
touch "$ARCHIVE_FILE"

yt-dlp \
    --download-archive "$ARCHIVE_FILE" \
    --no-overwrites \
    --extract-audio \
    --audio-format mp3 \
    --audio-quality 192K \
    --output "$DOWNLOAD_DIR/%(id)s.%(ext)s" \
    --ignore-errors \
    --no-warnings \
    --sleep-requests 1 \
    --sleep-interval 2 \
    --max-sleep-interval 5 \
    --concurrent-fragments 3 \
    --batch-file "$PLAYLIST_FILE" \
    2>&1 | tee "$LOG_FILE"

NEW_DOWNLOADED=$(find "$DOWNLOAD_DIR" -name "*.mp3" -type f | wc -l | tr -d ' ')
echo ""
echo "========================================"
echo "  下载完成!"
echo "  总计: $TOTAL 个视频"
echo "  已完成: $NEW_DOWNLOADED 个"
echo "  缺失: $((TOTAL - NEW_DOWNLOADED)) 个"
echo "========================================"
echo ""
echo "文件位置:"
echo "  音频: $DOWNLOAD_DIR"
echo "  元数据: $META_CSV"
echo "  日志: $LOG_FILE"
echo ""
echo "下一步建议:"
echo "  1. 检查 $LOG_FILE 看是否有下载失败的视频"
echo "  2. 运行语音转文字脚本 (可以用 Whisper)"
echo "  3. 把转录结果整理进知识库"
