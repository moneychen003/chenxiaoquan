#!/usr/bin/env python3
"""
陈小全项目 - 实时新闻采集器（仅本地源）

用法:
    python3 scripts/news_fetcher.py "小米集团"
    python3 scripts/news_fetcher.py "快手" --hours 720
"""

import os
import json
import urllib.request
import urllib.parse
from datetime import datetime
from pathlib import Path

# 本地新闻 API（指向你自部署的新闻聚合服务，可在 .env 里设 NEWS_API_URL）
LOCAL_NEWS_API = os.getenv("NEWS_API_URL", "http://127.0.0.1:8888")

# 输出目录
OUTPUT_DIR = Path(__file__).parent.parent / "external_data" / "news" / "fetched"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)



def fetch_local_news(keyword: str, hours: int = 720, limit: int = 20):
    """
    本地新闻 API - 金十数据等
    
    Args:
        keyword: 搜索关键词
        hours: 时间范围（小时），默认 720（30 天）
        limit: 最多返回条数
    
    Returns:
        list: 新闻列表
    """
    try:
        encoded_keyword = urllib.parse.quote(keyword)
        url = f"{LOCAL_NEWS_API}/api/news/search?q={encoded_keyword}&hours={hours}"
        
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        
        with urllib.request.urlopen(req, timeout=15) as resp:
            content = resp.read().decode("utf-8")
        
        data = json.loads(content)
        
        if data.get("code") == 0:
            news_list = []
            for item in data.get("data", [])[:limit]:
                news_list.append({
                    "title": item.get("content", "")[:200],
                    "url": "",
                    "time": item.get("beijing_time", "") or item.get("create_time", ""),
                    "source": item.get("channel_name", "金十数据"),
                    "summary": item.get("content", "")[:300],
                    "is_important": item.get("is_important", False),
                    "priority": item.get("priority", 0),
                })
            
            print(f"✅ 本地 API: {len(news_list)} 条")
            return news_list
    
    except Exception as e:
        print(f"❌ 本地 API 失败：{e}")
    
    return []




def fetch_all_news(keyword: str, symbol: str = None, us_stock: bool = False, hours: int = 720):
    """
    从本地新闻 API 获取新闻

    Args:
        keyword: 搜索关键词 (公司名/行业名)
        symbol: 已废弃，保留兼容
        us_stock: 已废弃，保留兼容
        hours: 本地 API 时间范围（小时）

    Returns:
        dict: {
            "company": keyword,
            "fetch_time": "...",
            "news": [...],
        }
    """
    print(f"\n📰 开始采集新闻：{keyword}")
    print("=" * 60)

    news_local = fetch_local_news(keyword, hours=hours, limit=20)

    # 按时间排序
    news_local.sort(key=lambda x: x.get("time", ""), reverse=True)

    result = {
        "company": keyword,
        "symbol": symbol,
        "fetch_time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "quote": None,
        "news": news_local,
        "by_source": {"金十数据": news_local},
        "total": len(news_local),
    }

    print(f"\n✅ 采集完成：共 {len(news_local)} 条新闻")
    return result


def save_news(data, output_file: str = None):
    """保存新闻数据到文件"""
    if not output_file:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        company_safe = data["company"].replace("/", "_").replace(" ", "_")
        output_file = OUTPUT_DIR / f"{company_safe}_{timestamp}.json"
    
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    print(f"💾 已保存：{output_path}")
    return output_path


def format_news_for_prompt(news_data, max_news: int = 5):
    """
    将新闻数据格式化为 LLM Prompt 可用的格式

    Returns:
        str: 格式化的新闻上下文
    """
    lines = []
    lines.append("\n【最新消息】")
    lines.append(f"数据截至：{news_data.get('fetch_time', '未知')}")

    # 新闻列表
    news_list = news_data.get("news", [])[:max_news]
    if news_list:
        lines.append(f"\n📰 相关新闻 ({len(news_list)} 条):")
        for i, n in enumerate(news_list, 1):
            lines.append(f"{i}. [{n['source']}] {n['title']} ({n.get('time', '')})")
            if n.get("summary"):
                lines.append(f"   {n['summary'][:150]}...")

    return "\n".join(lines)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="陈小全项目 - 新闻采集器（本地源）")
    parser.add_argument("keyword", help="公司名/关键词")
    parser.add_argument("--hours", type=int, default=720, help="时间范围（小时）")
    parser.add_argument("--output", help="输出文件路径")
    parser.add_argument("--max-news", type=int, default=5, help="最大新闻条数")

    args = parser.parse_args()

    news_data = fetch_all_news(args.keyword, hours=args.hours)

    save_news(news_data, args.output)
    print("\n" + format_news_for_prompt(news_data, args.max_news))
