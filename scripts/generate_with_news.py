"""
陈小全风格口播稿生成器（新闻版）- 委托给 generate.py

用法:
    python3 scripts/generate_with_news.py "小米集团" "消费电子"
    python3 scripts/generate_with_news.py "英伟达" --hours 168

说明:
    此脚本已合并到 generate.py (使用 --hours/--no-news 参数)，
    保留此入口仅用于向后兼容。
    今后建议直接使用: python3 scripts/generate.py "小米集团" --hours 168
"""

import sys
import subprocess
from pathlib import Path

gen_script = str(Path(__file__).parent / "generate.py")
args = [sys.executable, gen_script] + sys.argv[1:]

# 默认加 --hours 720（generate.py无参数时不需要新闻）
if not any(a.startswith("--hours") for a in sys.argv[1:]) and "--no-news" not in sys.argv[1:]:
    args.extend(["--hours", "720"])

result = subprocess.run(args)
sys.exit(result.returncode)
