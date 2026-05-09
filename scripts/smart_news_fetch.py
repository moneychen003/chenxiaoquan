#!/usr/bin/env python3
"""
智能新闻获取 - 合并即时新闻和历史新闻

用法:
    python3 scripts/smart_news_fetch.py "拼多多" --symbol PDD --market us
"""

import sys
import json
from pathlib import Path
from datetime import datetime


sys.path.insert(0, str(Path(__file__).parent))
from kb_config import COMPILED_DIR

from common import setup_env
setup_env()


def find_latest_news(company: str):
    """从已编译数据中提取历史新闻"""
    candidates = []
    company_lower = company.lower()
    
    for f in COMPILED_DIR.glob("*.json"):
        stem = f.stem.split("_", 1)[-1].lower() if "_" in f.stem else f.stem.lower()
        if company_lower in stem or stem in company_lower:
            candidates.append(f)
    
    if not candidates:
        return [], None
    
    # 找最新的
    latest_file = max(candidates, key=lambda p: p.stat().st_mtime)
    try:
        data = json.loads(latest_file.read_text(encoding="utf-8"))
        news = data.get("news", [])
        print(f"   📚 加载历史新闻：{len(news)} 条 (来自 {latest_file.name})")
        return news, latest_file
    except Exception as e:
        print(f"   ⚠️ 加载历史新闻失败：{e}")
        return [], None


def fetch_fresh_news(company: str, symbol: str, market: str, days: int = 7):
    """获取最近 N 天的即时新闻（仅本地源）"""
    print(f"   📰 获取即时新闻 (最近{days}天)...")

    try:
        from news_fetcher import fetch_local_news

        hours = days * 24
        news = fetch_local_news(company, hours=hours, limit=10)

        print(f"   ✅ 获取即时新闻：{len(news)} 条")
        return news

    except Exception as e:
        print(f"   ⚠️ 获取即时新闻失败：{e}")
        return []


def merge_news(historical: list, fresh: list, max_total: int = 10):
    """
    合并历史新闻和即时新闻
    
    策略：
    - 优先使用即时新闻
    - 如果即时新闻不足，用历史新闻补充
    - 去重 (根据标题)
    """
    # 去重
    seen_titles = set()
    merged = []
    
    # 先加即时新闻
    for n in fresh:
        title = n.get("title", "")
        if title and title not in seen_titles:
            merged.append(n)
            seen_titles.add(title)
    
    # 如果不足，用历史新闻补充
    if len(merged) < max_total:
        for n in historical:
            title = n.get("title", "")
            if title and title not in seen_titles:
                merged.append(n)
                seen_titles.add(title)
                if len(merged) >= max_total:
                    break
    
    print(f"   📊 合并后新闻：{len(merged)} 条 (即时{len(fresh)} + 历史{len(historical)})")
    return merged[:max_total]


def main():
    if len(sys.argv) < 2:
        print("用法：python3 scripts/smart_news_fetch.py <公司名> [--symbol <代码>] [--market cn/hk/us]")
        sys.exit(1)
    
    company = sys.argv[1]
    symbol = None
    market = "cn"
    
    if "--symbol" in sys.argv:
        idx = sys.argv.index("--symbol")
        if idx + 1 < len(sys.argv):
            symbol = sys.argv[idx + 1]
    
    if "--market" in sys.argv:
        idx = sys.argv.index("--market")
        if idx + 1 < len(sys.argv):
            market = sys.argv[idx + 1]
    
    print(f"📰 智能新闻获取：{company}")
    print(f"   代码：{symbol or '未指定'}, 市场：{market}")
    
    # 1. 加载历史新闻
    historical_news, _ = find_latest_news(company)
    
    # 2. 获取即时新闻
    if symbol:
        fresh_news = fetch_fresh_news(company, symbol, market, days=7)
    else:
        print("   ⚠️ 未指定股票代码，跳过即时新闻获取")
        fresh_news = []
    
    # 3. 合并
    merged_news = merge_news(historical_news, fresh_news, max_total=10)
    
    # 4. 输出
    print(f"\n📋 新闻列表:")
    for i, n in enumerate(merged_news[:5], 1):
        print(f"  {i}. [{n.get('time', 'N/A')[:10]}] {n.get('title', 'N/A')[:50]}")
    
    return merged_news


if __name__ == "__main__":
    main()
