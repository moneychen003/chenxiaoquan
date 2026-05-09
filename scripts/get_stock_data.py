#!/usr/bin/env python3
"""
实时获取股价数据 - 直连新浪 API (无需代理)

用法:
    python3 scripts/get_stock_data.py "贵州茅台"
    python3 scripts/get_stock_data.py "小米集团" --lookback 90
"""

import os
import sys
import json
import urllib.request
import urllib.parse
from datetime import datetime, timedelta
from pathlib import Path


# 清除代理设置（新浪 API 不需要代理）
for key in ["HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"]:
    os.environ.pop(key, None)

# 加载 .env 文件
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent.parent / ".env")
except Exception:
    pass

SCRIPT_DIR = Path(__file__).parent
sys.path.insert(0, str(SCRIPT_DIR))
from data_config import COMPILED_DIR, COMPANY_PROFILES_DIR

from common import setup_env
setup_env()

# Finnhub API Key
FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY", "")


def finnhub_request(endpoint: str, params: dict = None):
    """发送 Finnhub API 请求"""
    if not FINNHUB_API_KEY:
        return None
    
    url = f"https://finnhub.io/api/v1{endpoint}?token={FINNHUB_API_KEY}"
    if params:
        url += "&" + "&".join(f"{k}={v}" for k, v in params.items())
    
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        return None


# 常见公司股票代码映射
STOCK_CODES = {
    # A 股
    "贵州茅台": "sh600519",
    "五粮液": "sz000858",
    "泸州老窖": "sz000568",
    "洋河股份": "sz002304",
    "山西汾酒": "sh600809",
    "宁德时代": "sz300750",
    "比亚迪": "sz002594",
    "中国平安": "sh601318",
    "招商银行": "sh600036",
    "东方财富": "sz300059",
    "中信证券": "sh600030",
    "紫金矿业": "sh601899",
    "海尔智家": "sh600690",
    "美的集团": "sz000333",
    "格力电器": "sz000651",
    "药明康德": "sh603259",
    "迈瑞医疗": "sz300760",
    "恒瑞医药": "sh600276",
    "海康威视": "sz002415",
    "立讯精密": "sz002475",
    "隆基绿能": "sh601012",
    "阳光电源": "sz300274",
    "通威股份": "sh600438",
    "长城汽车": "sh601633",
    "上汽集团": "sh600104",

    # 港股
    "小米集团": "01810",
    "腾讯控股": "00700",
    "美团": "03690",
    "京东": "09618",
    "网易": "09999",
    "百度": "09888",
    "小鹏汽车": "09868",
    "理想汽车": "02015",
    "蔚来": "09866",
    "老铺黄金": "06181",
    "快手": "01024",
    "中芯国际": "00981",
    "华虹半导体": "01347",
    "舜宇光学": "02382",
    "比亚迪电子": "00285",
    "海底捞": "06862",
    "农夫山泉": "09633",
    "百胜中国": "09987",
    "安踏体育": "02020",
    "李宁": "02331",

    # 美股
    "台积电": "TSM",
    "苹果": "AAPL",
    "特斯拉": "TSLA",
    "英伟达": "NVDA",
    "微软": "MSFT",
    "谷歌": "GOOGL",
    "亚马逊": "AMZN",
    "Meta": "META",
    "拼多多": "PDD",
    "美光科技": "MU",
    "西部数据": "WDC",
    "闪迪": "SNDK",
    "超微电脑": "SMCI",
    "AMD": "AMD",
    "英特尔": "INTC",
    "高通": "QCOM",
    "博通": "AVGO",
    "阿斯麦": "ASML",
    "应用材料": "AMAT",
    "拉姆研究": "LRCX",
    "科磊": "KLAC",
    "恩智浦": "NXPI",
    "德州仪器": "TXN",
    "ADI": "ADI",
    "英特尔": "INTC",
    "戴尔": "DELL",
    "惠普": "HPQ",
    "甲骨文": "ORCL",
    "IBM": "IBM",
    "思科": "CSCO",
    "迪士尼": "DIS",
    "奈飞": "NFLX",
    "Netflix": "NFLX",
    "Salesforce": "CRM",
    "Adobe": "ADBE",
    "比亚迪": "BYDDY",  # 美股 ADR
    "阿里巴巴": "BABA",
    "京东": "JD",
    "百度": "BIDU",
    "蔚来": "NIO",
    "小鹏汽车": "XPEV",
    "理想汽车": "LI",
    "好未来": "TAL",
    "新东方": "EDU",
    "贝壳": "BEKE",
    "哔哩哔哩": "BILI",
}

# 公司英文名反向映射（用于搜索）
COMPANY_ENGLISH_NAMES = {
    "台积电": "TSMC",
    "英伟达": "NVIDIA",
    "特斯拉": "Tesla",
    "微软": "Microsoft",
    "苹果": "Apple",
    "谷歌": "Alphabet",
    "亚马逊": "Amazon",
    "Meta": "Meta",
    "奈飞": "Netflix",
    "迪士尼": "Walt Disney",
    "高通": "Qualcomm",
    "博通": "Broadcom",
    "阿斯麦": "ASML",
    "应用材料": "Applied Materials",
    "拉姆研究": "Lam Research",
    "科磊": "KLA",
    "恩智浦": "NXP",
    "德州仪器": "Texas Instruments",
    "美光": "Micron",
    "甲骨文": "Oracle",
    "思科": "Cisco",
    "IBM": "IBM",
    "戴尔": "Dell",
    "AMD": "AMD",
    "英特尔": "Intel",
    "超微电脑": "Super Micro Computer",
    "拼多多": "PDD Holdings",
    "比亚迪": "BYD",
    "小米": "Xiaomi",
    "腾讯": "Tencent",
    "阿里巴巴": "Alibaba",
    "美团": "Meituan",
    "京东": "JD.com",
    "百度": "Baidu",
    "快手": "Kuaishou",
    "中芯国际": "Semiconductor Manufacturing International",
    "海底捞": "Haidilao",
    "农夫山泉": "Nongfu Spring",
}


def load_symbol_db(force_refresh=False):
    """
    加载本地缓存的股票符号数据库
    如果本地不存在或需要刷新，从 Finnhub 下载
    """
    db_file = SCRIPT_DIR.parent / "external_data" / "symbol_db.json"
    db_file.parent.mkdir(parents=True, exist_ok=True)

    if not force_refresh and db_file.exists():
        return json.loads(db_file.read_text(encoding="utf-8"))

    # 从 Finnhub 下载
    print(f"   📥 下载股票符号数据库...")
    data = finnhub_request("/stock/symbol", {"exchange": "US"})
    if data:
        db_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print(f"   ✅ 已缓存 {len(data)} 个美股符号")
        return data
    return []


def search_symbol_via_finnhub(company_name: str, symbol_db: list = None) -> str:
    """通过 Finnhub 符号数据库搜索股票代码"""
    queries = set()
    queries.add(company_name.lower())

    # 中文名 → 英文名
    en_name = COMPANY_ENGLISH_NAMES.get(company_name, "")
    if en_name:
        queries.add(en_name.lower())

    # 去空格
    for q in list(queries):
        queries.add(q.replace(" ", ""))

    if not symbol_db:
        return ""

    # 搜索描述字段
    for q in queries:
        for s in symbol_db:
            desc = (s.get("description") or "").lower()
            symbol = s.get("symbol", "")
            if q in desc:
                print(f"   🔍 搜索到：{symbol} - {s.get('description')}")
                return symbol
    return ""


def save_symbol_cache(company_name: str, symbol: str):
    """将查到的股票代码缓存到公司档案"""
    if not symbol:
        return
    safe_name = company_name.replace("/", "_").replace(" ", "_")
    cache_file = COMPANY_PROFILES_DIR / f"{safe_name}.yaml"
    data = {"name": company_name, "symbol": symbol, "aliases": []}
    if cache_file.exists():
        import yaml
        try:
            existing = yaml.safe_load(cache_file.read_text(encoding="utf-8")) or {}
            existing["symbol"] = symbol
            data = existing
        except Exception:
            pass
    cache_file.write_text(
        "name: " + company_name + "\n" + "symbol: " + symbol + "\naliases: []\n",
        encoding="utf-8"
    )
    print(f"   💾 已缓存股票代码：{company_name} → {symbol}")


def get_stock_code(company_name: str) -> str:
    """获取股票代码：静态映射 > 本地符号库搜索 > 缓存"""
    # 1. 静态映射（最常用，优先）
    for name, code in STOCK_CODES.items():
        if name in company_name:
            print(f"   📋 静态映射：{name} → {code}")
            return code

    # 2. 检查已有缓存（公司档案）
    safe_name = company_name.replace("/", "_").replace(" ", "_")
    cache_file = COMPANY_PROFILES_DIR / f"{safe_name}.yaml"
    if cache_file.exists():
        import yaml
        try:
            data = yaml.safe_load(cache_file.read_text(encoding="utf-8")) or {}
            if data.get("symbol"):
                print(f"   📂 从缓存找到股票代码：{data['symbol']}")
                return data["symbol"]
        except Exception:
            pass

    # 3. 公司档案别名匹配
    for prof_file in COMPANY_PROFILES_DIR.glob("*.yaml"):
        try:
            import yaml
            data = yaml.safe_load(prof_file.read_text(encoding="utf-8")) or {}
            aliases = [str(a) for a in data.get("aliases", [])]
            official = str(data.get("name", ""))
            if company_name in [official] + aliases:
                symbol = data.get("symbol", "")
                if symbol:
                    print(f"   📂 从公司档案找到股票代码：{symbol}")
                    return symbol
        except Exception:
            continue

    # 4. Finnhub 符号数据库搜索
    symbol_db = load_symbol_db()
    if symbol_db:
        symbol = search_symbol_via_finnhub(company_name, symbol_db)
        if symbol:
            save_symbol_cache(company_name, symbol)
            return symbol

    return ""


def fetch_cn_stock_realtime(symbol: str):
    """
    获取 A 股实时行情 - 新浪 API
    返回：{current_price, change_pct, open, high, low, previous_close, volume, date, time}
    """
    try:
        url = f"http://hq.sinajs.cn/list={symbol}"
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "http://finance.sina.com.cn/",
        })
        with urllib.request.urlopen(req, timeout=10) as resp:
            content = resp.read().decode("gbk")
        
        # 解析：var hq_str_sh600519="贵州茅台，1465.02,1460.00,1450.00,..."
        if '=' in content:
            data = content.split('=')[1].strip('"').split(',')
            if len(data) >= 32:
                current = float(data[3]) if data[3] else 0
                open_price = float(data[1]) if data[1] else 0
                high = float(data[4]) if data[4] else 0
                low = float(data[5]) if data[5] else 0
                prev_close = float(data[2]) if data[2] else 0
                volume = float(data[8]) if data[8] else 0
                amount = float(data[9]) if data[9] else 0
                date = data[30] if len(data) > 30 else ""
                time = data[31] if len(data) > 31 else ""
                
                change_pct = ((current - prev_close) / prev_close * 100) if prev_close else 0
                
                print(f"   ✅ 实时行情：¥{current:.2f} ({change_pct:+.2f}%)")
                
                return {
                    "current_price": current,
                    "change_pct": round(change_pct, 2),
                    "change": round(current - prev_close, 2),
                    "open": open_price,
                    "high": high,
                    "low": low,
                    "previous_close": prev_close,
                    "volume": int(volume),
                    "turnover": amount,
                    "date": date,
                    "time": time,
                }
    except Exception as e:
        print(f"   ⚠️ A 股行情获取失败：{e}")
    
    return None


def fetch_hk_stock_realtime(symbol: str):
    """
    获取港股实时行情 - 腾讯 API (备选新浪 API)
    """
    # 方案 A: 腾讯行情 API (GBK 编码)
    try:
        url = f"http://qt.gtimg.cn/q=hk{symbol}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            content = resp.read().decode("gbk")

        # 格式: v_hk01024="100~快手-W~01024~43.720~44.140~43.620~..."
        # field [3]=当前价 [4]=昨收 [5]=开盘 [33]=最高 [34]=最低
        if '~' in content:
            parts = content.split('"')[1].split('~')
            if len(parts) >= 6:
                current = float(parts[3]) if parts[3] else 0
                prev_close = float(parts[4]) if parts[4] else 0
                open_price = float(parts[5]) if parts[5] else 0
                change = round(current - prev_close, 3)
                change_pct = round((current - prev_close) / prev_close * 100, 2) if prev_close else 0
                high = float(parts[33]) if len(parts) > 33 and parts[33] else 0
                low = float(parts[34]) if len(parts) > 34 and parts[34] else 0
                volume = float(parts[6]) if len(parts) > 6 and parts[6] else 0

                print(f"   ✅ 港股行情：HK${current:.2f} ({change_pct:+.2f}%)")
                return {
                    "current_price": current,
                    "change_pct": change_pct,
                    "change": change,
                    "open": open_price,
                    "high": high,
                    "low": low,
                    "previous_close": prev_close,
                    "volume": int(volume),
                    "source": "tencent",
                }
    except Exception as e:
        print(f"   ⚠️ 腾讯港股行情失败：{e}")
        pass

    # 方案 B: 新浪 API (备用)
    try:
        url = f"http://hq.sinajs.cn/list=rt_hk{symbol}"
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://finance.sina.com.cn/",
        })
        with urllib.request.urlopen(req, timeout=10) as resp:
            content = resp.read().decode("gbk")

        if '=' in content:
            data = content.split('=')[1].strip('"').split(',')
            if len(data) >= 20:
                current = float(data[1]) if data[1] else 0
                prev_close = float(data[10]) if data[10] else 0
                change_pct = ((current - prev_close) / prev_close * 100) if prev_close else 0
                print(f"   ✅ 实时行情：HK${current:.2f} ({change_pct:+.2f}%)")
                return {
                    "current_price": current,
                    "change_pct": round(change_pct, 2),
                    "change": round(current - prev_close, 2),
                    "previous_close": prev_close,
                    "source": "sina",
                }
    except Exception as e:
        print(f"   ⚠️ 港股行情获取失败：{e}")

    return None


def fetch_us_stock_realtime(symbol: str):
    """获取美股实时行情 - Finnhub API"""
    data = finnhub_request("/quote", {"symbol": symbol})
    
    if data:
        current = data.get("c", 0)
        change = data.get("d", 0)
        change_pct = data.get("dp", 0)
        prev_close = data.get("pc", 0)
        
        print(f"   ✅ 实时行情：${current:.2f} ({change_pct:+.2f}%)")
        
        return {
            "current_price": current,
            "change_pct": round(change_pct, 2),
            "change": round(change, 2),
            "previous_close": prev_close,
            "open": data.get("o", 0),
            "high": data.get("h", 0),
            "low": data.get("l", 0),
        }
    
    return None


def fetch_cn_stock_history(symbol: str, lookback_days: int = 180):
    """
    获取 A 股历史 K 线 - 腾讯证券 API (无需代理)
    """
    try:
        # 腾讯 API - 获取最近 N 条数据
        url = f"http://ifzq.gtimg.cn/appstock/app/fqkline/get?param={symbol},day,,,{lookback_days},qfq"
        
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            content = resp.read().decode("utf-8")
        
        data = json.loads(content)
        
        # 解析数据
        if "data" in data and symbol in data["data"]:
            stock_data = data["data"][symbol]
            if "qfqday" in stock_data:
                klines = stock_data["qfqday"]
            elif "day" in stock_data:
                klines = stock_data["day"]
            else:
                return None
            
            history = []
            for line in klines[-lookback_days:]:
                if len(line) >= 6:
                    history.append({
                        "date": line[0],
                        "open": float(line[1]),
                        "close": float(line[2]),
                        "high": float(line[3]),
                        "low": float(line[4]),
                        "volume": int(float(line[5])),
                    })
            
            if history:
                print(f"   ✅ 历史 K 线：{len(history)} 条")
                print(f"   📅 最新日期：{history[-1]['date']}")
                print(f"   📈 最新收盘：{history[-1]['close']}")
                return history
    
    except Exception as e:
        print(f"   ⚠️ 历史数据获取失败：{e}")
    
    return None


def fetch_hk_stock_history(symbol: str, lookback_days: int = 180):
    """获取港股历史 K 线"""
    # 港股用腾讯 API
    return fetch_cn_stock_history(f"hk{symbol}", lookback_days)


def fetch_us_stock_history(symbol: str, lookback_days: int = 180):
    """获取美股历史 K 线 - Yahoo Finance API (免费)"""
    try:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=lookback_days)
        
        # Yahoo Finance API (无需 API Key)
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?period1={int(start_date.timestamp())}&period2={int(end_date.timestamp())}&interval=1d"
        
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
        })
        with urllib.request.urlopen(req, timeout=15) as resp:
            content = resp.read().decode("utf-8")
        
        data = json.loads(content)
        
        if "chart" in data and "result" in data["chart"] and data["chart"]["result"]:
            result = data["chart"]["result"][0]
            if "timestamp" in result and "indicators" in result:
                quotes = result["indicators"]["quote"][0]
                timestamps = result["timestamp"]
                
                history = []
                for i in range(len(timestamps)):
                    history.append({
                        "date": datetime.fromtimestamp(timestamps[i]).strftime("%Y-%m-%d"),
                        "open": float(quotes["open"][i]) if i < len(quotes["open"]) and quotes["open"][i] else 0,
                        "close": float(quotes["close"][i]) if i < len(quotes["close"]) and quotes["close"][i] else 0,
                        "high": float(quotes["high"][i]) if i < len(quotes["high"]) and quotes["high"][i] else 0,
                        "low": float(quotes["low"][i]) if i < len(quotes["low"]) and quotes["low"][i] else 0,
                        "volume": int(quotes["volume"][i]) if i < len(quotes["volume"]) and quotes["volume"][i] else 0,
                    })
                
                if history:
                    print(f"   ✅ 历史 K 线：{len(history)} 条")
                    print(f"   📅 最新日期：{history[-1]['date']}")
                    print(f"   📈 最新收盘：{history[-1]['close']}")
                    return history
    
    except Exception as e:
        print(f"   ⚠️ Yahoo Finance 失败：{e}")
    
    return None


def guess_market(symbol: str) -> str:
    """根据股票代码猜测市场"""
    if symbol.startswith("sh") or symbol.startswith("sz"):
        return "cn"
    elif symbol.startswith("0") and len(symbol) == 5:
        return "hk"
    else:
        return "us"


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="获取实时股价数据")
    parser.add_argument("company", help="公司名称")
    parser.add_argument("--lookback", type=int, default=180, help="历史数据天数")
    parser.add_argument("--output", help="输出文件路径")
    args = parser.parse_args()
    
    company = args.company
    lookback = args.lookback
    
    print("=" * 70)
    print(f"📈 获取 {company} 的实时数据")
    print("=" * 70)
    
    # 1. 获取股票代码
    print(f"\n[1/4] 识别股票代码...")
    symbol = get_stock_code(company)
    if not symbol:
        print(f"   ⚠️ 未找到股票代码，请手动添加到 STOCK_CODES")
        return
    
    market = guess_market(symbol)
    market_names = {"cn": "A 股", "hk": "港股", "us": "美股"}
    print(f"   🏷️  代码：{symbol} ({market_names.get(market, market)})")
    
    # 2. 获取实时行情
    print(f"\n[2/4] 获取实时行情...")
    quote = None
    if market == "cn":
        quote = fetch_cn_stock_realtime(symbol)
    elif market == "hk":
        quote = fetch_hk_stock_realtime(symbol)
    elif market == "us":
        quote = fetch_us_stock_realtime(symbol)
    
    # 3. 获取历史数据
    print(f"\n[3/5] 获取历史 K 线 ({lookback} 天)...")
    history = None
    if market == "cn":
        history = fetch_cn_stock_history(symbol, lookback)
    elif market == "hk":
        history = fetch_hk_stock_history(symbol, lookback)
    elif market == "us":
        history = fetch_us_stock_history(symbol, lookback)
    
    # 4. 获取新闻
    print(f"\n[4/5] 获取相关新闻...")
    try:
        from news_fetcher import fetch_news
        news = fetch_news(company, symbol, market, num=5)
        if news:
            print(f"   ✅ 获取 {len(news)} 条新闻")
            for n in news[:2]:
                print(f"      - {n['title'][:50]}...")
        else:
            print(f"   ℹ️  暂无新闻")
            news = []
    except Exception as e:
        print(f"   ⚠️ 新闻获取失败：{e}")
        news = []
    
    # 5. 组装数据
    print(f"\n[5/5] 组装数据...")
    
    result = {
        "theme": company,
        "compiled_at": datetime.now().isoformat(),
        "lookback_days": lookback,
        "company_profile": {"name": company, "symbol": symbol},
        "market_summary": quote or {},
        "market_history": history or [],
        "news": news,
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
