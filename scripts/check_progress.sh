#!/bin/bash
# 查看下载进度
# 用法: bash scripts/check_progress.sh

cd "$(dirname "$0")/.."

VIDEO_TOTAL=992
SHORTS_TOTAL=216

VIDEO_DOWNLOADED=$(find downloads -maxdepth 1 -name "*.mp3" -type f | wc -l | tr -d ' ')
SHORTS_DOWNLOADED=$(find downloads/shorts -maxdepth 1 -name "*.mp3" -type f 2>/dev/null | wc -l | tr -d ' ')

VIDEO_PERCENT=$(awk "BEGIN {printf \"%.1f\", ($VIDEO_DOWNLOADED / $VIDEO_TOTAL) * 100}")
SHORTS_PERCENT=$(awk "BEGIN {printf \"%.1f\", ($SHORTS_DOWNLOADED / $SHORTS_TOTAL) * 100}")

echo "========================================"
echo "  陈小全价值投资 - 下载进度"
echo "========================================"
echo ""
echo "  长视频: $VIDEO_DOWNLOADED / $VIDEO_TOTAL ($VIDEO_PERCENT%)"
echo "  Shorts: $SHORTS_DOWNLOADED / $SHORTS_TOTAL ($SHORTS_PERCENT%)"
echo "  总计:   $((VIDEO_DOWNLOADED + SHORTS_DOWNLOADED)) / $((VIDEO_TOTAL + SHORTS_TOTAL))"
echo ""
echo "  下载目录: $(pwd)/downloads"
echo "  日志文件: $(pwd)/nohup.out"
echo ""

# 检查后台进程
PID=$(ps aux | grep "download_everything.sh" | grep -v grep | awk '{print $2}' | head -1)
if [ -n "$PID" ]; then
    echo "  后台进程: 运行中 (PID: $PID)"
    echo "  最近活动:"
    tail -3 nohup.out 2>/dev/null | sed 's/^/    /'
else
    echo "  后台进程: 未运行"
fi

echo "========================================"
