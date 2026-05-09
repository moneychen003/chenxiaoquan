"""
陈小全风格口播稿生成器（统一版）

用法:
    python3 scripts/generate.py "小米汽车" "新能源汽车"
    python3 scripts/generate.py "英伟达" --hours 168
    python3 scripts/generate.py "茅台" --no-news

参数:
    company: 公司名称
    theme:   行业/主题（可选）
    --hours: 新闻时间范围（小时），默认 720（30天），设为 0 关闭新闻
    --no-news: 跳过新闻采集
"""

import os
import sys
import json
import random
import re
from pathlib import Path
from datetime import datetime

from common import setup_env, get_client, PROJECT_ROOT, load_json, sample_items

setup_env()

client, MODEL = get_client()

from kb_config import (
    STYLE_BANK, FRAMEWORK_BANK, CASE_BANK, QUOTE_BANK, COMPANY_INDEX,
    OUTPUT_DIR, COMPILED_DIR, COMPANY_PROFILES_DIR, OUTPUT_ROOT,
)


def _safe_name(name):
    """Sanitize string for use as filename"""
    return re.sub(r'[\\/:*?"<>|]', '_', name)


# 新闻采集器（可选依赖）
try:
    from news_fetcher import fetch_all_news, format_news_for_prompt
except ImportError:
    fetch_all_news = None
    format_news_for_prompt = None


# ── 知识库检索 ──────────────────────────────────────────

def retrieve_context(company, theme=None):
    """检索知识库，返回组装好的上下文"""
    print(f"   [1/5] 检索知识库...")
    style_data = load_json(STYLE_BANK / "style_bank.json")
    framework_data = load_json(FRAMEWORK_BANK / "framework_bank.json")
    quote_data = load_json(QUOTE_BANK / "quote_bank.json")
    company_data = load_json(COMPANY_INDEX / "company_index.json")

    # 行业/主题映射
    theme_candidates = [theme] if theme else []
    if not theme_candidates:
        if any(k in company for k in ["汽车", "新能源", "电池", "锂"]):
            theme_candidates.append("新能源")
        if any(k in company for k in ["酒", "茅台", "五粮液", "洋河"]):
            theme_candidates.append("白酒")
        if any(k in company for k in ["银行", "保险", "证券"]):
            theme_candidates.append("金融")
        if any(k in company for k in ["药", "医疗", "生物"]):
            theme_candidates.append("医药")
        if any(k in company for k in ["科技", "互联网", "软件", "芯片", "AI"]):
            theme_candidates.append("科技")
        if any(k in company for k in ["零食", "饮料", "食品", "乳业", "酱油"]):
            theme_candidates.append("消费")
    if not theme_candidates:
        theme_candidates = ["通用"]

    return {
        "company": company,
        "theme": theme_candidates[0],
        "style_exprs": sample_items(style_data.get("风格表达", []), n=5),
        "moods": sample_items(style_data.get("情绪模板", []), n=3),
        "cases": sample_items(
            [item for t in theme_candidates
             for item in load_json(CASE_BANK / f"{_safe_name(t)}.json")],
            n=4,
        ),
        "frameworks": sample_items(
            [item for fw in framework_data.values() for item in sample_items(fw, n=1)],
            n=4,
        ),
        "quotes": sample_items(quote_data, n=4),
        "company_hits": company_data.get(company, []),
    }


# ── 外部数据加载 ────────────────────────────────────────

def find_latest_compiled(company: str):
    """模糊匹配 compiled 目录下最新的 JSON"""
    if not COMPILED_DIR.exists():
        return None
    company_lower = company.lower()
    candidates = []

    for f in COMPILED_DIR.glob("*.json"):
        stem = f.stem.split("_", 1)[-1].lower() if "_" in f.stem else f.stem.lower()
        if company_lower in stem or stem in company_lower:
            candidates.append(f)

    if not candidates and COMPANY_PROFILES_DIR.exists():
        import yaml
        matched = []
        for prof_file in COMPANY_PROFILES_DIR.glob("*.yaml"):
            try:
                data = yaml.safe_load(prof_file.read_text(encoding="utf-8")) or {}
                aliases = [str(a).lower() for a in data.get("aliases", [])]
                official = str(data.get("name", "")).lower()
                for name in [official] + aliases:
                    if company_lower in name or name in company_lower:
                        matched.extend([official] + aliases)
                        break
            except Exception:
                continue
        if matched:
            for f in COMPILED_DIR.glob("*.json"):
                stem = f.stem.split("_", 1)[-1].lower() if "_" in f.stem else f.stem.lower()
                for name in matched:
                    if name in stem or stem in name:
                        candidates.append(f)
                        break

    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def auto_create_compiled(company: str, theme: str = None):
    """yfinance 自动创建基础股价数据"""
    try:
        import yfinance as yf
    except ImportError:
        return None

    stock_map = {
        "寒武纪": "688256.SS", "贵州茅台": "600519.SS",
        "小米": "1810.HK", "腾讯": "0700.HK",
        "英伟达": "NVDA", "苹果": "AAPL", "特斯拉": "TSLA",
        "微软": "MSFT", "谷歌": "GOOGL", "Meta": "META",
        "亚马逊": "AMZN", "奈飞": "NFLX",
    }
    symbol = stock_map.get(company)
    if not symbol:
        return None

    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info
        hist = ticker.history(period="6mo")
        if hist.empty:
            return None

        current_price = float(hist["Close"].iloc[-1])
        start_price = float(hist["Close"].iloc[0])
        period_return = round((current_price - start_price) / start_price * 100, 2)
        high_52w = info.get("fiftyTwoWeekHigh")
        low_52w = info.get("fiftyTwoWeekLow")

        data = {
            "theme": company,
            "sector": theme or info.get("industry", ""),
            "compiled_at": datetime.now().isoformat(),
            "lookback_days": 180,
            "company_profile": {
                "name": company,
                "symbol": symbol,
                "business_summary": info.get("longBusinessSummary", ""),
            },
            "market_summary": {
                "current_price": current_price,
                "start_price": start_price,
                "period_return_pct": period_return,
                "high_52w": high_52w,
                "low_52w": low_52w,
                "latest_date": datetime.now().strftime("%Y-%m-%d"),
                "market_cap": info.get("marketCap"),
            },
            "market_history": [
                {"date": str(idx.date()), "close": round(float(row["Close"]), 2), "volume": int(row["Volume"])}
                for idx, row in hist.iterrows()
            ],
            "narrative": f"近180天，{company}股价涨跌 {period_return}%（从 {start_price} 到 {current_price}）。",
        }

        filename = f"{datetime.now().strftime('%Y-%m-%d')}_{company}.json"
        output_path = COMPILED_DIR / filename
        output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"   🆕 自动创建基础数据：{filename}")
        return output_path
    except Exception as e:
        print(f"   ⚠️ 自动创建基础数据失败：{e}")
        return None


def is_data_fresh(data: dict, max_age_hours: int = 24) -> bool:
    """校验编译数据是否新鲜有效"""
    try:
        compiled_at = data.get("compiled_at", "")
        if compiled_at:
            compiled_time = datetime.fromisoformat(compiled_at)
            if (datetime.now() - compiled_time).total_seconds() > max_age_hours * 3600:
                return False
        ms = data.get("market_summary", {})
        price = ms.get("current_price")
        low = ms.get("low_52w")
        if price is None or price <= 0:
            return False
        if low and price < low * 0.5:
            return False
        return True
    except Exception:
        return False


def fetch_realtime_stock_data(company: str, hours: int = 168):
    """实时获取股价 + K线 + 新闻"""
    print(f"   [2/5] 获取实时股价数据...")
    try:
        from get_stock_data import get_stock_code, fetch_cn_stock_realtime, fetch_hk_stock_realtime, fetch_us_stock_realtime
        from get_stock_data import guess_market
        from smart_news_fetch import find_latest_news, fetch_fresh_news, merge_news
    except ImportError as e:
        print(f"   ⚠️ 股票模块导入失败：{e}")
        return None

    symbol = get_stock_code(company)
    if not symbol:
        print(f"   ⚠️ 未找到股票代码")
        return None

    market = guess_market(symbol)
    market_names = {"cn": "A 股", "hk": "港股", "us": "美股"}
    print(f"   🏷️  代码：{symbol} ({market_names.get(market, market)})")

    # 实时行情
    fetchers = {"cn": fetch_cn_stock_realtime, "hk": fetch_hk_stock_realtime, "us": fetch_us_stock_realtime}
    quote = fetchers.get(market, lambda _: None)(symbol)
    if not quote:
        print(f"   ⚠️ 实时行情获取失败")
        return None

    # 历史 K 线
    print(f"   [3/5] 获取历史 K 线 (180天)...")
    from get_stock_data import fetch_cn_stock_history, fetch_hk_stock_history, fetch_us_stock_history
    history_fetchers = {"cn": fetch_cn_stock_history, "hk": fetch_hk_stock_history, "us": fetch_us_stock_history}
    history = history_fetchers.get(market, lambda _, __: None)(symbol, 180)

    # 新闻
    print(f"   [4/5] 获取智能新闻...")
    news = []
    try:
        historical_news, _ = find_latest_news(company)
        fresh_news = fetch_fresh_news(company, symbol, market, days=max(1, hours // 24))
        news = merge_news(historical_news, fresh_news, max_total=10)
    except Exception as e:
        print(f"   ⚠️ 新闻获取失败：{e}")

    result = {
        "company": company, "theme": company, "sector": "",
        "compiled_at": datetime.now().isoformat(), "lookback_days": 180,
        "company_profile": {"name": company, "symbol": symbol},
        "market_summary": quote, "market_history": history or [],
        "news": news, "narrative": "",
    }

    if history:
        prices = [d["close"] for d in history if d.get("close")]
        if prices:
            result["market_summary"]["start_price"] = prices[0]
            result["market_summary"]["period_return_pct"] = round((prices[-1] - prices[0]) / prices[0] * 100, 2)
            result["market_summary"]["high_52w"] = max(prices)
            result["market_summary"]["low_52w"] = min(prices)

    ms = result["market_summary"]
    if ms.get("period_return_pct") is not None:
        result["narrative"] = f"近 180 天，{company}股价涨跌 {ms['period_return_pct']}%（从 {ms.get('start_price', 0)} 到 {ms.get('current_price', 0)}）。"

    print(f"   ✅ 实时数据获取成功 (股价 + {len(news)} 条新闻)")
    return result


def load_external_data(company: str, hours: int = 720):
    """
    加载外部数据（已编译 > yfinance 自动创建 > 实时获取）

    Args:
        company: 公司名
        hours: 新闻时间范围（小时）
    """
    path = find_latest_compiled(company)
    if path:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if is_data_fresh(data):
                print(f"   📊 已加载外部数据：{path.name}")
                return data
            print(f"   ⏰ 编译数据已过期，重新获取")
        except Exception as e:
            print(f"   ⚠️ 加载外部数据失败：{e}")

    # yfinance fallback
    yf_path = auto_create_compiled(company)
    if yf_path:
        return json.loads(yf_path.read_text(encoding="utf-8"))

    # 实时获取
    return fetch_realtime_stock_data(company, hours=hours)


# ── Prompt 构建 ─────────────────────────────────────────

def build_prompt(ctx, external_data=None):
    """组装风格注入 Prompt"""
    lines = [
        "你是一位投资博主'陈小全'的 AI 分身。你的任务是根据下面的风格素材和框架素材，",
        "为一家公司写一段投资分析口播稿。",
        "",
        "【核心要求】",
        "1. 必须保留陈小全的口语风格：不要说书面语，保留语气词、重复强调、口头禅",
        "2. 段落要有节奏感，像是对着镜头说话",
        "3. 开头要有自然的开场白，结尾要有总结或号召",
        "4. 分析框架要自然融入口语，不要像念 PPT",
        "5. 可以引用风格素材中的原话或类似表达方式",
        "",
        f"【目标公司】{ctx['company']} (行业：{ctx['theme']})",
        "",
    ]

    if ctx["company_hits"]:
        lines.append("【陈小全之前聊过的相关内容】")
        for hit in ctx["company_hits"][:3]:
            lines.append(f"- {hit['title']} ({hit['theme']})")
        lines.append("")

    if ctx["style_exprs"]:
        lines.append("【参考风格表达】")
        for item in ctx["style_exprs"]:
            lines.append(f"> {item['content']}")
        lines.append("")

    if ctx["moods"]:
        lines.append("【参考情绪/语气】")
        for item in ctx["moods"]:
            lines.append(f"> {item['mood']} - {item['description']}")
        lines.append("")

    if ctx["cases"]:
        lines.append("【参考案例/观点】")
        for item in ctx["cases"]:
            lines.append(f"> {item['type']} ({item['title']}): {item.get('content', '')[:300]}")
        lines.append("")

    if ctx["frameworks"]:
        lines.append("【可参考的分析框架】")
        for item in ctx["frameworks"]:
            lines.append(f"> {item.get('content', '')[:300]}")
        lines.append("")

    if ctx["quotes"]:
        lines.append("【可引用的金句/口头禅】")
        for item in ctx["quotes"]:
            lines.append(f'> "{item["content"]}"')
        lines.append("")

    # 开场白模板池
    openings = [
        "兄弟们，今天咱们聊点实在的。",
        "各位，我是陈小全。最近很多人问我这家公司怎么看，今天咱们摊开说。",
        "兄弟们，最近后台问这家公司的人太多了，今天陈小全专门出一期，把话说明白。",
        "我跟你说，最近这个市场，这家公司火得不行。今天咱们不绕弯子，直接聊。",
        "各位，今天陈小全带你们看一家公司。别急着买，先听我把逻辑讲清楚。",
        "兄弟们，投资最怕什么？没看懂就下手。今天这家公司，咱们好好掰扯掰扯。",
        "最近有新闻说这家公司动静不小，很多人慌了。慌什么？看完这期你心里就有底了。",
    ]

    # 外部数据
    if external_data:
        lines.append("")
        lines.append("【#外部数据 / 近期市场信息#】")
        lines.append("以下内容来自公开财经数据，请在分析中自然引用。")

        ms = external_data.get("market_summary", {})
        if ms and ms.get("current_price") is not None:
            lines.append(f"\n📈 股价概况：")
            lines.append(f"  - 当前价格：{ms.get('current_price')}")
            lines.append(f"  - {external_data.get('lookback_days', 180)}天涨跌幅：{ms.get('period_return_pct')}%")
            if ms.get("high_52w"):
                lines.append(f"  - 区间：最高 {ms['high_52w']}，最低 {ms.get('low_52w')}")

        narrative = external_data.get("narrative", "")
        if narrative:
            lines.append(f"\n📰 动态摘要：{narrative}")

        news_items = external_data.get("news", [])
        if news_items:
            lines.append("\n📰 近期相关新闻（请自然引用，不要暴露来源名称）：")
            for item in news_items[:6]:
                lines.append(f"  - [{item.get('date', '')}] {item.get('title', '')}")
                if item.get("summary"):
                    lines.append(f"    摘要：{item['summary']}")

        symbol = (external_data.get("company_profile") or {}).get("symbol", "")
        is_us = bool(symbol and not symbol.startswith(("sh", "sz")) and len(symbol) <= 5 and symbol.isalpha())

        lines.append("\n【外部数据使用要求】")
        lines.append("- 结合外部数据和陈小全风格，分析'商业模式、护城河、估值、看懂'四个维度")
        lines.append("- 引用新闻时自然带过，如'最近我看到一条消息'、'有新闻说'")
        lines.append("- 不要暴露具体来源名称")
        if is_us:
            lines.append("- ⚠️ 美股股价直接说数字，不要说'块'、'元'。正确：'股价在 28 左右晃悠'")
        else:
            lines.append("- 引用股价时自然带过，如'股价在 XX 块晃悠'")
        lines.append("")

    selected_opening = random.choice(openings)
    lines.extend([
        "【输出要求】",
        f"- 开场白用这句（或微调）：{selected_opening}",
        "- 每次生成的开场白、过渡句、结尾都要有明显变化",
        "- 字数：1200-2000 字",
        "- 格式：纯口播文本，不要 Markdown 标题",
        "- 语气：像陈小全在镜头前直接对观众说话",
        "- 不要出现'首先''其次''综上所述'这类书面连接词",
        "- 每个观点要展开说，多举例子，多打比方",
    ])

    return "\n".join(lines)


def call_api(prompt):
    """调用 API 生成口播稿"""
    print(f"   [调用 API] 生成口播稿 (最长等待 180 秒)...")
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": "你是一位投资口播博主，说话风格非常接地气、有感染力。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=2500,
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"❌ API 调用失败：{e}")
        return None


# ── 主流程 ──────────────────────────────────────────────

def main():
    import argparse
    parser = argparse.ArgumentParser(description="陈小全风格口播稿生成器")
    parser.add_argument("company", help="公司名称")
    parser.add_argument("theme", nargs="?", help="行业/主题（可选）")
    parser.add_argument("--hours", type=int, default=168, help="新闻时间范围（小时），默认 168（7天）")
    parser.add_argument("--no-news", action="store_true", help="跳过新闻采集")

    args = parser.parse_args()
    company = args.company
    theme = args.theme
    hours = args.hours if not args.no_news else 0

    print(f"\n🎤 正在生成《{company}》的陈小全风格口播稿...")
    if theme:
        print(f"   主题定位：{theme}")

    # 1. 检索知识库
    ctx = retrieve_context(company, theme)

    # 2. 外部数据
    external_data = load_external_data(company, hours=hours) if not args.no_news else None

    # 3. 构建 Prompt
    prompt = build_prompt(ctx, external_data=external_data)

    # 4. 保存 prompt（调试用）
    debug_file = OUTPUT_ROOT / "prompts" / _safe_name(company) / f"{datetime.now().strftime('%Y%m%d_%H%M')}_prompt.txt"
    debug_file.parent.mkdir(parents=True, exist_ok=True)
    debug_file.write_text(prompt, encoding="utf-8")

    print(f"\n   风格素材：{len(ctx['style_exprs'])} 条 | 案例 {len(ctx['cases'])} 条 | 框架 {len(ctx['frameworks'])} 条 | 金句 {len(ctx['quotes'])} 条")
    print(f"   调用 API 生成...")

    # 5. 生成
    result = call_api(prompt)
    if not result:
        print("❌ 生成失败，请检查 API 配置")
        sys.exit(1)

    # 6. 按公司分文件夹保存
    safe_name = re.sub(r'[\\/:*?\"<>|]', "_", company)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    output_dir = OUTPUT_ROOT / "podcasts" / safe_name
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{timestamp}.md"

    metadata = {
        "company": company, "theme": theme,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "model": MODEL, "hours": hours,
    }
    output_file.write_text(
        f"---\n{json.dumps(metadata, ensure_ascii=False, indent=2)}\n---\n\n{result}",
        encoding="utf-8",
    )

    print(f"\n✅ 生成完成！")
    print(f"   输出文件：{output_file}")
    print(f"   字数：{len(result)}")

    # 7. 缓存编译数据
    if external_data:
        try:
            COMPILED_DIR.mkdir(parents=True, exist_ok=True)
            external_data["last_generated"] = datetime.now().isoformat()
            cache_path = COMPILED_DIR / f"{datetime.now().strftime('%Y-%m-%d')}_{safe_name}.json"
            cache_path.write_text(json.dumps(external_data, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"   💾 数据已缓存")
        except Exception as e:
            print(f"   ⚠️ 缓存保存失败：{e}")

    # 8. 更新公司档案
    try:
        from update_company_profile import load_profile, update_profile
        data, prof_file = load_profile(company)
        if external_data and "symbol" in (external_data.get("company_profile") or {}):
            data.setdefault("symbol", external_data["company_profile"]["symbol"])
        if theme and "sector" not in data:
            data["sector"] = theme
        update_profile(data, prof_file, theme)
        print(f"   📝 公司档案已更新")
    except Exception as e:
        print(f"   ⚠️ 公司档案更新失败：{e}")


if __name__ == "__main__":
    main()
