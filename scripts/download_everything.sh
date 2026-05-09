#!/bin/bash
# 下载全部内容：992 个长视频 + 216 个 Shorts
# 用法: bash scripts/download_everything.sh

cd "$(dirname "$0")/.."

echo "========================================"
echo "  陈小全价值投资 - 下载全部内容"
echo "========================================"
echo ""

bash scripts/download_all.sh

echo ""
echo "→ 长视频下载完成，继续下载 Shorts..."
echo ""

bash scripts/download_shorts.sh

echo ""
echo "========================================"
echo "  全部下载任务完成!"
echo "========================================"
