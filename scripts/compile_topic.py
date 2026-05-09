#!/usr/bin/env python3
"""
topic 数据编译器

用法:
    cd ~/projects/chenxiaoquan
    python3 scripts/compile_topic.py --company "闪迪" --lookback 365

功能:
    1. 根据公司名称匹配 company_profiles/*.yaml
    2. 拉取股价历史数据（akshare）
    3. 拉取相关新闻（财联社财经新闻关键词过滤）
    4. 汇总生成 compiled JSON，供 generate.py 直接消费
"""

import os
import sys
import json
import yaml
import argparse
import subprocess
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path


try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent.parent / ".env")
except Exception:
    pass

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from data_config import COMPILED_DIR, COMPANY_PROFILES_DIR, MARKET_DATA_DIR

from common import setup_env
setup_env()

FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY", "")


def finnhub_request(endpoint: str, params: dict = None):
    if not FINNHUB_API_KEY:
        return None
    url = f"https://finnhub.io/api/v1{endpoint}?token={FINNHUB_API_KEY}"
    if params:
        url += "&" + "&".join(f"{k}={v}" for k, v in params.items())
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[warn] Finnhub 请求失败 ({endpoint}): {e}")
        return None


def fetch_finnhub_quote(symbol: str):
    data = finnhub_request("/quote", {"symbol": symbol})
    if not data:
        return None
    return {
        "current_price": data.get("c"),
        "previous_close": data.get("pc"),
        "open": data.get("o"),
        "high": data.get("h"),
        "low": data.get("l"),
        "change": data.get("d"),
        "change_pct": data.get("dp"),
        "timestamp": data.get("t"),
    }


def fetch_finnhub_news(symbol: str, from_date: str, to_date: str, max_news: int = 10):
    data = finnhub_request("/company-news", {"symbol": symbol, "from": from_date, "to": to_date})
    if not data or not isinstance(data, list):
        return []
    results = []
    for item in data[:max_news]:
        ts = item.get("datetime")
        date_str = ""
        if ts:
            try:
                date_str = datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
            except Exception:
                pass
        results.append({
            "source": f"finnhub/{item.get('source', 'unknown')}",
            "date": date_str,
            "title": item.get("headline", ""),
            "summary": item.get("summary", "")[:400],
            "url": item.get("url", ""),
        })
    return results


def parse_yaml_frontmatter(path: Path):
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        lines = lines[1:]
        yaml_lines = []
        for line in lines:
            if line.strip() == "---":
                break
            yaml_lines.append(line)
        return yaml.safe_load("\n".join(yaml_lines)) or {}
    return yaml.safe_load(text) or {}


def find_company_profile(name: str):
    name_lower = name.lower()
    best = None
    best_score = 0
    best_path = None

    for f in COMPANY_PROFILES_DIR.glob("*.yaml"):
        data = parse_yaml_frontmatter(f)
        aliases = [str(a).lower() for a in data.get("aliases", [])]
        official = str(data.get("name", "")).lower()
        candidates = [official] + aliases

        for cand in candidates:
            if name_lower == cand:
                return data, f
            if name_lower in cand or cand in name_lower:
                score = len(cand)
                if score > best_score:
                    best_score = score
                    best = data
                    best_path = f

    if best is None:
        raise ValueError(f"未找到公司配置文件: {name}")
    return best, best_path


def fetch_us_stock_history(symbol: str, start_date: str, end_date: str):
    """美股历史数据 - 隔离调用避免 akshare 副作用"""
    import subprocess, json
    try:
        result = subprocess.run(
            [sys.executable, str(Path(__file__).parent / "market_data_fetcher.py"), "us", symbol, start_date, end_date],
            capture_output=True, text=True, timeout=60
        )
        # 过滤日志行，只取最后一行JSON
        lines = [l for l in result.stdout.strip().splitlines() if l.strip().startswith("[") or l.strip().startswith("{")]
        if lines:
            records = json.loads(lines[-1])
            if records:
                df = pd.DataFrame(records)
                print(f"[compile] 美股历史数据来自雅虎财经: {symbol} ({len(df)} 条)")
                return df
    except Exception as e:
        print(f"[warn] 美股历史数据子进程失败: {e}")
    return None


def fetch_cn_stock_history(symbol: str, start_date: str, end_date: str):
    """A股历史数据 - 隔离调用避免 akshare 副作用"""
    import subprocess, json
    try:
        result = subprocess.run(
            [sys.executable, str(Path(__file__).parent / "market_data_fetcher.py"), "cn", symbol, start_date, end_date],
            capture_output=True, text=True, timeout=60
        )
        lines = [l for l in result.stdout.strip().splitlines() if l.strip().startswith("[") or l.strip().startswith("{")]
        if lines:
            records = json.loads(lines[-1])
            if records:
                df = pd.DataFrame(records)
                print(f"[compile] A股历史数据来自新浪财经: {symbol} ({len(df)} 条)")
                return df
    except Exception as e:
        print(f"[warn] A股历史数据子进程失败: {e}")
    return None


def fetch_hk_stock_history(symbol: str, start_date: str, end_date: str):
    """港股历史数据 - 隔离调用避免 akshare 副作用"""
    import subprocess, json
    try:
        result = subprocess.run(
            [sys.executable, str(Path(__file__).parent / "market_data_fetcher.py"), "hk", symbol, start_date, end_date],
            capture_output=True, text=True, timeout=60
        )
        lines = [l for l in result.stdout.strip().splitlines() if l.strip().startswith("[") or l.strip().startswith("{")]
        if lines:
            records = json.loads(lines[-1])
            if records:
                df = pd.DataFrame(records)
                print(f"[compile] 港股历史数据来自新浪财经: {symbol} ({len(df)} 条)")
                return df
    except Exception as e:
        print(f"[warn] 港股历史数据子进程失败: {e}")
    return None


def load_cached_daily(ticker_safe: str, start_date: str, end_date: str):
    """从本地 CSV 缓存读取日线数据"""
    pattern = f"{ticker_safe}_{start_date}_{end_date}.csv"
    csv_path = MARKET_DATA_DIR / "daily" / pattern
    if csv_path.exists():
        try:
            df = pd.read_csv(csv_path)
            print(f"[compile] 命中本地缓存: {csv_path.name}")
            return df
        except Exception:
            return None
    return None


def fetch_stock_history(profile: dict, start_date: str, end_date: str):
    official_name = profile.get("name", "unknown")
    ticker_safe = official_name.replace(" / ", "_").replace(" ", "_").replace("/", "_")

    ak_symbol = profile.get("akshare_symbol")
    tickers = profile.get("tickers", {})

    df = None
    if ak_symbol and str(ak_symbol).startswith("105."):
        df = fetch_us_stock_history(ak_symbol, start_date, end_date)
    elif ak_symbol and str(ak_symbol).startswith("116."):
        # 港股 akshare 格式: 116.xxxxx
        hk_code = str(ak_symbol).replace("116.", "")
        df = fetch_hk_stock_history(hk_code, start_date, end_date)
    elif ak_symbol and str(ak_symbol).isdigit() and len(str(ak_symbol)) == 6:
        df = fetch_cn_stock_history(ak_symbol, start_date, end_date)
    elif tickers.get("cn"):
        df = fetch_cn_stock_history(tickers["cn"], start_date, end_date)
    elif tickers.get("hk"):
        df = fetch_hk_stock_history(tickers["hk"], start_date, end_date)

    if df is not None and not df.empty:
        return df

    # fallback: 读本地缓存
    cached = load_cached_daily(ticker_safe, start_date, end_date)
    if cached is not None and not cached.empty:
        return cached

    return None


def fetch_eastmoney_news(keywords: list, max_news: int = 10):
    import akshare as ak
    results = []

    try:
        df = ak.stock_news_main_cx()
        if df is not None and not df.empty:
            for _, row in df.iterrows():
                title = str(row.get("tag", ""))
                content = str(row.get("summary", ""))
                if any(kw in title or kw in content for kw in keywords):
                    results.append({
                        "source": "cailianshe",
                        "date": "",
                        "title": title,
                        "summary": content[:300] if content else "",
                        "url": str(row.get("url", "")),
                    })
                if len(results) >= max_news * 2:
                    break
    except Exception as e:
        print(f"[warn] 拉取 cailianshe 新闻失败: {e}")

    return results[:max_news]


def fetch_cn_individual_news(symbol: str, max_news: int = 10):
    """通过A股代理代码拉取东方财富个股新闻"""
    import akshare as ak
    results = []
    if not symbol:
        return results

    try:
        df = ak.stock_news_em(symbol=symbol)
        if df is not None and not df.empty:
            for _, row in df.head(max_news).iterrows():
                results.append({
                    "source": "eastmoney",
                    "date": str(row.get("发布时间", ""))[:10],
                    "title": str(row.get("新闻标题", "")),
                    "summary": str(row.get("新闻内容", ""))[:300],
                    "url": str(row.get("新闻链接", "")),
                })
    except Exception as e:
        print(f"[warn] 拉取东方财富个股新闻失败 (symbol={symbol}): {e}")

    return results


def compute_market_summary(df_hist: pd.DataFrame):
    if df_hist is None or df_hist.empty:
        return {}

    latest = df_hist.iloc[-1]
    first = df_hist.iloc[0]
    close_latest = float(latest["close"])
    close_first = float(first["close"])
    yoy_return = round((close_latest - close_first) / close_first * 100, 2)

    high_52w = float(df_hist["high"].max())
    low_52w = float(df_hist["low"].min())

    ma_20 = round(float(df_hist["close"].tail(20).mean()), 2) if len(df_hist) >= 20 else None
    ma_60 = round(float(df_hist["close"].tail(60).mean()), 2) if len(df_hist) >= 60 else None

    return {
        "current_price": close_latest,
        "start_price": round(close_first, 2),
        "period_return_pct": yoy_return,
        "high_52w": high_52w,
        "low_52w": low_52w,
        "ma_20": ma_20,
        "ma_60": ma_60,
        "latest_volume": int(latest.get("volume", 0)) if "volume" in latest else None,
        "latest_date": str(latest["date"]),
    }


def compile_topic(company_name: str, lookback_days: int = 365, max_news: int = 10, save_market_csv: bool = True):
    profile, profile_path = find_company_profile(company_name)
    official_name = profile.get("name", company_name)

    today = datetime.now()
    start_date = (today - timedelta(days=lookback_days)).strftime("%Y%m%d")
    end_date = today.strftime("%Y%m%d")

    print(f"[compile] 主题: {official_name} | 回溯: {lookback_days}天")

    # 1. 股价数据（akshare + 本地缓存）
    df_hist = fetch_stock_history(profile, start_date, end_date)
    market_summary = compute_market_summary(df_hist)
    history_records = []
    if df_hist is not None and not df_hist.empty:
        cols = ["date", "open", "close", "high", "low", "volume", "pct_change"]
        available = [c for c in cols if c in df_hist.columns]
        history_records = df_hist[available].to_dict(orient="records")

        # 保存日线 CSV 缓存
        if save_market_csv:
            ticker_safe = official_name.replace(" / ", "_").replace(" ", "_").replace("/", "_")
            csv_path = MARKET_DATA_DIR / "daily" / f"{ticker_safe}_{start_date}_{end_date}.csv"
            df_hist.to_csv(csv_path, index=False, encoding="utf-8-sig")
            print(f"[compile] 日线数据已保存: {csv_path}")

    # 1.5 实时数据补充
    us_ticker = profile.get("tickers", {}).get("us")
    finnhub_quote = None
    if us_ticker and FINNHUB_API_KEY:
        finnhub_quote = fetch_finnhub_quote(us_ticker)
        if finnhub_quote and finnhub_quote.get("current_price") is not None:
            market_summary["finnhub_quote"] = finnhub_quote
            market_summary["current_price"] = finnhub_quote["current_price"]
            if finnhub_quote.get("change_pct") is not None:
                market_summary["daily_change_pct"] = round(finnhub_quote["change_pct"], 2)
            print(f"[compile] Finnhub 实时价格: ${finnhub_quote['current_price']}")

    # _fallback: 无实时行情时，用日线最后一笔 close 填充 current_price
    if (not market_summary or market_summary.get("current_price") is None) and df_hist is not None and not df_hist.empty:
        latest = df_hist.iloc[-1]
        market_summary["current_price"] = float(latest["close"])
        print(f"[compile] 用最新收盘价作为 current_price: {market_summary['current_price']}")

    # 2. 新闻数据
    keywords = profile.get("data_sources", {}).get("eastmoney_keywords", []) + profile.get("data_sources", {}).get("jinshi_keywords", [])
    keywords = list(set([k for k in keywords if k]))
    news_items = fetch_eastmoney_news(keywords, max_news=max_news)

    # 如果有A股代理代码，补充个股新闻
    cn_proxy = profile.get("cn_proxy_symbol")
    if cn_proxy:
        cn_news = fetch_cn_individual_news(cn_proxy, max_news=max_news)
        news_items.extend(cn_news)

    # 如果有美股代码，补充 Finnhub 英文新闻
    if us_ticker and FINNHUB_API_KEY:
        fh_from = (today - timedelta(days=lookback_days)).strftime("%Y-%m-%d")
        fh_to = today.strftime("%Y-%m-%d")
        fh_news = fetch_finnhub_news(us_ticker, fh_from, fh_to, max_news=max_news)
        if fh_news:
            news_items.extend(fh_news)
            print(f"[compile] Finnhub 新闻: {len(fh_news)} 条")

    # 去重（按标题）
    seen = set()
    deduped = []
    for item in news_items:
        if item["title"] not in seen:
            seen.add(item["title"])
            deduped.append(item)
    news_items = deduped[:max_news]
    print(f"[compile] 相关新闻: {len(news_items)} 条")

    # 3. 组装
    compiled = {
        "theme": official_name,
        "sector": profile.get("sector", ""),
        "compiled_at": datetime.now().isoformat(),
        "lookback_days": lookback_days,
        "company_profile": {
            "name": official_name,
            "business_summary": profile.get("profile", {}).get("business", ""),
            "peers": profile.get("profile", {}).get("peers", []),
            "key_metrics": profile.get("profile", {}).get("key_metrics_to_track", []),
        },
        "market_summary": market_summary,
        "market_history": history_records,
        "news_highlights": news_items,
    }

    # 生成 narrative 摘要
    narrative_parts = [f"近{lookback_days}天，{official_name}"]
    if market_summary.get("period_return_pct") is not None:
        ret = market_summary["period_return_pct"]
        narrative_parts.append(f"股价涨跌 {ret}%（从 {market_summary.get('start_price')} 到 {market_summary.get('current_price')}）")
    if news_items:
        narrative_parts.append(f"期间相关新闻 {len(news_items)} 条，最新一条为：{news_items[0]['title']}")
    compiled["narrative"] = "。".join(narrative_parts) + "。"

    # 保存
    safe_name = official_name.replace(" / ", "_").replace(" ", "_").replace("/", "_")
    filename = f"{datetime.now().strftime('%Y-%m-%d')}_{safe_name}.json"
    output_path = COMPILED_DIR / filename
    output_path.write_text(json.dumps(compiled, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[compile] 输出: {output_path}")
    return compiled, output_path


def main():
    parser = argparse.ArgumentParser(description="编译 topic 外部数据包")
    parser.add_argument("--company", required=True, help="公司名称（支持 aliases 模糊匹配）")
    parser.add_argument("--lookback", type=int, default=365, help="回溯天数，默认 365")
    parser.add_argument("--max-news", type=int, default=10, help="最大新闻条数，默认 10")
    parser.add_argument("--no-save-csv", action="store_true", help="不保存日线 CSV")
    args = parser.parse_args()

    compile_topic(
        company_name=args.company,
        lookback_days=args.lookback,
        max_news=args.max_news,
        save_market_csv=not args.no_save_csv,
    )


if __name__ == "__main__":
    main()
