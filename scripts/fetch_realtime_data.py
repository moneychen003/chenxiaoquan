#!/usr/bin/env python3
"""
实时获取股价和新闻数据

用法:
    python3 scripts/fetch_realtime_data.py "贵州茅台"
    python3 scripts/fetch_realtime_data.py "小米集团" --lookback 90
"""

import os
import sys
import json
import yaml
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

# 清除可能冲突的环境变量

# 添加脚本目录到路径
SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))

try:
    import akshare as ak
    import pandas as pd
except ImportError:
    os.system(f"{sys.executable} -m pip install akshare pandas -q")
    import akshare as ak
    import pandas as pd

from data_config import COMPILED_DIR, COMPANY_PROFILES_DIR, MARKET_DATA_DIR

from common import setup_env
setup_env()

# Finnhub API
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY", "")


def finnhub_request(endpoint: str, params: dict = None):
    """发送 Finnhub API 请求"""
    if not FINNHUB_API_KEY:
        print(f"   ⚠️ 未设置 FINNHUB_API_KEY")
        return None
    
    url = f"https://finnhub.io/api/v1{endpoint}?token={FINNHUB_API_KEY}"
    if params:
        url += "&" + "&".join(f"{k}={v}" for k, v in params.items())
    
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"   ⚠️ Finnhub 请求失败 ({endpoint}): {e}")
        return None


def get_company_info(company_name: str):
    """从 company_profiles 获取公司信息"""
    if not COMPANY_PROFILES_DIR.exists():
        return None
    
    # 尝试匹配公司
    for yaml_file in COMPANY_PROFILES_DIR.glob("*.yaml"):
        try:
            data = yaml.safe_load(yaml_file.read_text(encoding="utf-8")) or {}
            name = data.get("name", "")
            aliases = data.get("aliases", [])
            
            if company_name in [name] + aliases or name in company_name:
                return data
        except Exception as e:
            continue
    
    # 如果没有找到，返回基本信息
    return {
        "name": company_name,
        "business_summary": f"{company_name}是一家公司。",
        "peers": [],
        "key_metrics": []
    }


def fetch_cn_stock_quote(symbol: str):
    """获取 A 股实时行情"""
    try:
        # 新浪财经实时行情
        if not symbol.startswith(("sh", "sz")) and symbol.isdigit() and len(symbol) == 6:
            prefix = "sh" if symbol.startswith(("6", "9")) else "sz"
            symbol = f"{prefix}{symbol}"
        
        df = ak.stock_zh_a_spot_em()
        if df is not None and not df.empty:
            row = df[df["代码"] == symbol.split("sh")[-1].split("sz")[-1]]
            if not row.empty:
                return {
                    "current_price": float(row.iloc[0]["最新价"]),
                    "change_pct": float(row.iloc[0]["涨跌幅"]),
                    "change": float(row.iloc[0]["涨跌额"]),
                    "volume": int(row.iloc[0]["成交量"]),
                    "turnover": float(row.iloc[0]["成交额"]),
                    "high": float(row.iloc[0]["最高"]),
                    "low": float(row.iloc[0]["最低"]),
                    "open": float(row.iloc[0]["今开"]),
                    "previous_close": float(row.iloc[0]["昨收"]),
                }
    except Exception as e:
        print(f"   ⚠️ A 股行情获取失败：{e}")
    
    return None


def fetch_us_stock_quote(symbol: str):
    """获取美股实时行情"""
    # 先用 Finnhub
    data = finnhub_request("/quote", {"symbol": symbol})
    if data:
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
    
    return None


def fetch_hk_stock_quote(symbol: str):
    """获取港股实时行情"""
    # Finnhub 支持港股
    data = finnhub_request("/quote", {"symbol": symbol})
    if data:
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
    
    return None


def fetch_stock_history(symbol: str, market: str, lookback_days: int = 180):
    """获取历史 K 线数据"""
    end_date = datetime.now()
    start_date = end_date - timedelta(days=lookback_days)
    
    start_str = start_date.strftime("%Y%m%d")
    end_str = end_date.strftime("%Y%m%d")
    
    try:
        if market == "cn":
            # A 股
            if not symbol.startswith(("sh", "sz")) and symbol.isdigit() and len(symbol) == 6:
                prefix = "sh" if symbol.startswith(("6", "9")) else "sz"
                symbol = f"{prefix}{symbol}"
            
            df = ak.stock_zh_a_hist(symbol=symbol, period="daily", start_date=start_str, end_date=end_str, adjust="qfq")
        
        elif market == "hk":
            # 港股
            df = ak.stock_hk_daily(symbol=symbol, adjust="qfq")
            if df is not None and not df.empty:
                df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
                df = df[(df["date"] >= start_date.strftime("%Y-%m-%d")) & 
                       (df["date"] <= end_date.strftime("%Y-%m-%d"))]
        
        elif market == "us":
            # 美股
            df = ak.stock_us_hist(symbol=symbol, period="daily", start_date=start_str, end_date=end_str, adjust="qfq")
        
        else:
            return None
        
        if df is None or df.empty:
            return None
        
        # 标准化列名
        if market != "hk":
            df = df.rename(columns={
                "日期": "date", "开盘": "open", "收盘": "close", 
                "最高": "high", "最低": "low", "成交量": "volume",
                "成交额": "amount", "振幅": "amplitude",
                "涨跌幅": "pct_change", "涨跌额": "change", "换手率": "turnover"
            })
        
        # 转换为列表
        history = []
        for _, row in df.tail(lookback_days).iterrows():
            history.append({
                "date": str(row.get("date", "")),
                "open": float(row.get("open", 0)),
                "close": float(row.get("close", 0)),
                "high": float(row.get("high", 0)),
                "low": float(row.get("low", 0)),
                "volume": int(row.get("volume", 0)) if row.get("volume") else 0,
            })
        
        return history
    
    except Exception as e:
        print(f"   ⚠️ 历史数据获取失败：{e}")
        return None


def fetch_news(company_name: str, lookback_days: int = 30):
    """获取相关新闻"""
    if not FINNHUB_API_KEY:
        return []
    
    # Finnhub 新闻需要股票代码，这里用关键词搜索替代
    # 可以用其他新闻 API 替代
    print(f"   📰 新闻获取需要配置新闻 API (可选)")
    return []


def guess_market(company_name: str, company_info: dict) -> str:
    """猜测股票市场"""
    # 从 company_info 中获取
    if company_info:
        market = company_info.get("market", "")
        if market:
            return market
    
    # 从名称猜测
    if any(k in company_name for k in ["集团", "股份", "有限公司"]):
        return "hk"  # 港股
    
    if any(k in company_name for k in ["科技", "网络", "实业"]):
        return "cn"  # A 股
    
    # 默认 A 股
    return "cn"


def guess_symbol(company_name: str, market: str, company_info: dict) -> str:
    """猜测股票代码"""
    if company_info:
        symbol = company_info.get("symbol", "")
        if symbol:
            return symbol
    
    # 常见公司代码映射
    symbol_map = {
        "贵州茅台": "600519",
        "五粮液": "000858",
        "宁德时代": "300750",
        "小米集团": "01810",
        "腾讯控股": "00700",
        "阿里巴巴": "09988",
        "美团": "03690",
        "比亚迪": "002594",
        "苹果": "AAPL",
        "特斯拉": "TSLA",
        "英伟达": "NVDA",
        "微软": "MSFT",
    }
    
    for name, sym in symbol_map.items():
        if name in company_name:
            return sym
    
    return ""


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="获取实时股价和新闻")
    parser.add_argument("company", help="公司名称")
    parser.add_argument("--lookback", type=int, default=180, help="历史数据天数")
    parser.add_argument("--output", help="输出文件路径")
    args = parser.parse_args()
    
    company = args.company
    lookback = args.lookback
    
    print("=" * 70)
    print(f"📈 获取 {company} 的实时数据")
    print("=" * 70)
    
    # 1. 获取公司信息
    print(f"\n[1/5] 获取公司信息...")
    company_info = get_company_info(company)
    if company_info:
        print(f"   ✅ 公司：{company_info.get('name', company)}")
        print(f"   📝 业务：{company_info.get('business_summary', '未知')[:50]}...")
    
    # 2. 猜测市场和代码
    print(f"\n[2/5] 识别市场和股票代码...")
    market = guess_market(company, company_info)
    symbol = guess_symbol(company, market, company_info)
    
    market_names = {"cn": "A 股", "hk": "港股", "us": "美股"}
    print(f"   🌍 市场：{market_names.get(market, market)}")
    print(f"   🏷️  代码：{symbol or '未找到'}")
    
    # 3. 获取实时行情
    print(f"\n[3/5] 获取实时行情...")
    quote = None
    if market == "cn":
        quote = fetch_cn_stock_quote(symbol)
    elif market == "hk":
        quote = fetch_hk_stock_quote(symbol)
    elif market == "us":
        quote = fetch_us_stock_quote(symbol)
    
    if quote and quote.get("current_price"):
        print(f"   ✅ 当前价格：{quote['current_price']}")
        print(f"   📊 涨跌幅：{quote.get('change_pct', 0):.2f}%")
    else:
        print(f"   ⚠️ 实时行情获取失败")
    
    # 4. 获取历史数据
    print(f"\n[4/5] 获取历史 K 线 ({lookback} 天)...")
    history = fetch_stock_history(symbol, market, lookback)
    
    if history:
        print(f"   ✅ 获取 {len(history)} 条 K 线数据")
        if history:
            latest = history[-1]
            print(f"   📅 最新日期：{latest['date']}")
            print(f"   📈 最新收盘：{latest['close']}")
    else:
        print(f"   ⚠️ 历史数据获取失败")
    
    # 5. 获取新闻
    print(f"\n[5/5] 获取相关新闻...")
    news = fetch_news(company, lookback)
    if news:
        print(f"   ✅ 获取 {len(news)} 条新闻")
    else:
        print(f"   ℹ️  暂无新闻 (可选功能)")
    
    # 组装数据
    end_date = datetime.now()
    start_date = end_date - timedelta(days=lookback)
    
    result = {
        "theme": company,
        "sector": company_info.get("sector", "未知") if company_info else "未知",
        "compiled_at": datetime.now().isoformat(),
        "lookback_days": lookback,
        "company_profile": company_info or {"name": company},
        "market_summary": quote or {},
        "market_history": history or [],
        "news": news or [],
    }
    
    # 计算统计
    if history:
        prices = [d["close"] for d in history if d.get("close")]
        if prices:
            result["market_summary"]["start_price"] = prices[0]
            result["market_summary"]["period_return_pct"] = round((prices[-1] - prices[0]) / prices[0] * 100, 2)
            result["market_summary"]["high_52w"] = max(prices)
            result["market_summary"]["low_52w"] = min(prices)
    
    # 输出
    print(f"\n" + "=" * 70)
    
    if args.output:
        output_path = Path(args.output)
    else:
        output_dir = COMPILED_DIR
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{datetime.now().strftime('%Y-%m-%d')}_{company}.json"
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"✅ 数据已保存到：{output_path}")
    print("=" * 70)


if __name__ == "__main__":
    main()
