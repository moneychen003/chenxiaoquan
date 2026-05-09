#!/usr/bin/env python3
"""
批量编译关注列表的外部数据包

用法:
    cd ~/projects/chenxiaoquan
    python3 scripts/batch_compile.py

配置:
    修改本文件底部的 WATCHLIST 列表
"""

import os
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).parent))
from compile_topic import compile_topic

from common import setup_env
setup_env()

# 关注列表: (公司别名, 主题标签)
WATCHLIST = [
    ("闪迪", "存储芯片"),
    ("美光", "存储芯片"),
    ("小米", "消费电子"),
    ("比亚迪", "新能源汽车"),
    ("茅台", "白酒"),
]


def main():
    lookback = int(sys.argv[1]) if len(sys.argv) > 1 else 365
    max_news = int(sys.argv[2]) if len(sys.argv) > 2 else 10

    print(f"=== 批量编译 {len(WATCHLIST)} 家公司 | 回溯 {lookback} 天 ===\n")
    for company, theme in WATCHLIST:
        try:
            compile_topic(company_name=company, lookback_days=lookback, max_news=max_news)
            print()
        except Exception as e:
            print(f"❌ {company} 编译失败: {e}\n")

    print("=== 批量编译完成 ===")


if __name__ == "__main__":
    main()
