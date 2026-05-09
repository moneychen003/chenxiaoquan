#!/bin/bash
# Whisper 批量语音转文字脚本
# 用法: bash scripts/transcribe_all.sh
# 前提: 已安装 whisper (pip install openai-whisper)

set -euo pipefail

cd "$(dirname "$0")/.."

unset PYTHONHOME
unset PYTHONPATH
export PATH="/Applications/CoPaw.app/Contents/Resources/env/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

WHISPER_MODEL="${WHISPER_MODEL:-large-v3}"
LANG="${WHISPER_LANG:-Chinese}"
VIDEO_DIR="./downloads"
SHORTS_DIR="./downloads/shorts"
TRANSCRIPT_DIR="./transcripts"
SHORTS_TRANSCRIPT_DIR="./transcripts/shorts"

mkdir -p "$TRANSCRIPT_DIR" "$SHORTS_TRANSCRIPT_DIR"

echo "========================================"
echo "  Whisper 批量转录"
echo "========================================"
echo "  模型: $WHISPER_MODEL"
echo "  语言: $LANG"
echo ""

# 检查 whisper 是否安装
if ! command -v whisper &> /dev/null; then
    echo "❌ 未找到 whisper 命令。请先安装:"
    echo "   pip install openai-whisper"
    exit 1
fi

# 统计待转录文件
total_videos=$(find "$VIDEO_DIR" -maxdepth 1 -name "*.mp3" | wc -l | tr -d ' ')
total_shorts=$(find "$SHORTS_DIR" -maxdepth 1 -name "*.mp3" 2>/dev/null | wc -l | tr -d ' ')
echo "  长视频音频: $total_videos 个"
echo "  Shorts 音频: $total_shorts 个"
echo ""

# 转录长视频
echo "→ 开始转录长视频..."
for file in "$VIDEO_DIR"/*.mp3; do
    [ -e "$file" ] || continue
    filename=$(basename "$file" .mp3)
    
    # 如果已有转录结果则跳过
    if [ -f "$TRANSCRIPT_DIR/$filename.txt" ]; then
        echo "  [跳过] $filename"
        continue
    fi
    
    echo "  [转录] $filename"
    whisper "$file" \
        --model "$WHISPER_MODEL" \
        --language "$LANG" \
        --output_format txt json srt \
        --output_dir "$TRANSCRIPT_DIR" \
        --fp16 False

done

# 转录 Shorts
echo ""
echo "→ 开始转录 Shorts..."
for file in "$SHORTS_DIR"/*.mp3; do
    [ -e "$file" ] || continue
    filename=$(basename "$file" .mp3)
    
    if [ -f "$SHORTS_TRANSCRIPT_DIR/$filename.txt" ]; then
        echo "  [跳过] $filename"
        continue
    fi
    
    echo "  [转录] $filename"
    whisper "$file" \
        --model "$WHISPER_MODEL" \
        --language "$LANG" \
        --output_format txt json srt \
        --output_dir "$SHORTS_TRANSCRIPT_DIR" \
        --fp16 False

done

echo ""
echo "========================================"
echo "  转录完成!"
echo "  长文本目录: $(pwd)/transcripts"
echo "  Shorts 目录: $(pwd)/transcripts/shorts"
echo "========================================"
