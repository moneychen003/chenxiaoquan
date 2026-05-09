#!/usr/bin/env python3
"""独立的市场数据获取模块，隔离 akshare 调用避免副作用"""

import os
import sys
import json
import pandas as pd

from common import setup_env
setup_env()

for key in ["HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"]:
    os.environ.pop(key, None)


def fetch_us_stock_history(symbol: str, start_date: str, end_date: str):
    """美股历史数据 - 雅虎财经 / 东方财富 fallback"""
    import akshare as ak
    raw_symbol = str(symbol)
    clean_symbol = raw_symbol.replace("105.", "") if raw_symbol.startswith("105.") else raw_symbol

    try:
        df = ak.stock_us_daily(symbol=clean_symbol, adjust="qfq")
        if df is not None and not df.empty:
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
            df = df[(df["date"] >= start_date) & (df["date"] <= end_date)]
            if not df.empty:
                print(f"[market] 美股 {clean_symbol} 来自雅虎财经 ({len(df)} 条)")
                return df[["date", "open", "high", "low", "close", "volume"]]
    except Exception as e:
        print(f"[market] 雅虎财经 {clean_symbol} 失败: {e}")

    try:
        df = ak.stock_us_hist(symbol=raw_symbol, period="daily", start_date=start_date, end_date=end_date, adjust="qfq")
        if df is not None and not df.empty:
            df = df.rename(columns={"日期": "date", "开盘": "open", "收盘": "close", "最高": "high", "最低": "low",
                            "成交量": "volume", "成交额": "amount", "振幅": "amplitude",
                            "涨跌幅": "pct_change", "涨跌额": "change", "换手率": "turnover"})
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
            print(f"[market] 美股 {clean_symbol} 来自东方财富 ({len(df)} 条)")
            return df
    except Exception as e:
        print(f"[market] 东方财富 {clean_symbol} 失败: {e}")
    return None


def fetch_cn_stock_history(symbol: str, start_date: str, end_date: str):
    """A股历史数据 - 新浪财经 > 腾讯证券 fallback"""
    import akshare as ak
    if not str(symbol).startswith(("sh", "sz")) and str(symbol).isdigit() and len(str(symbol)) == 6:
        symbol_prefix = "sh" + str(symbol) if str(symbol).startswith(("6", "9")) else "sz" + str(symbol)
    else:
        symbol_prefix = str(symbol)

    try:
        df = ak.stock_zh_a_daily(symbol=symbol_prefix, start_date=start_date, end_date=end_date, adjust="qfq")
        if df is not None and not df.empty:
            df = df.rename(columns={"date": "date", "open": "open", "close": "close", "high": "high",
                            "low": "low", "volume": "volume", "amount": "amount"})
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
            print(f"[market] A股 {symbol} 来自新浪财经 ({len(df)} 条)")
            return df
    except Exception as e:
        print(f"[market] 新浪财经 {symbol} 失败: {e}")

    try:
        tx_symbol = "sh" + str(symbol) if str(symbol).startswith(("6", "9")) else "sz" + str(symbol)
        df = ak.stock_zh_a_hist_tx(symbol=tx_symbol, start_date=start_date, end_date=end_date, adjust="qfq")
        if df is not None and not df.empty:
            df = df.rename(columns={"date": "date", "open": "open", "close": "close", "high": "high",
                            "low": "low", "amount": "amount"})
            if "volume" not in df.columns:
                df["volume"] = None
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
            print(f"[market] A股 {symbol} 来自腾讯证券 ({len(df)} 条)")
            return df
    except Exception as e:
        print(f"[market] 腾讯证券 {symbol} 失败: {e}")
    return None


def fetch_hk_stock_history(symbol: str, start_date: str, end_date: str):
    """港股历史数据 - 新浪财经"""
    import akshare as ak
    try:
        df = ak.stock_hk_daily(symbol=str(symbol), adjust="qfq")
        if df is not None and not df.empty:
            df = df.rename(columns={"date": "date", "open": "open", "close": "close", "high": "high",
                            "low": "low", "volume": "volume", "amount": "amount"})
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
            df = df[(df["date"] >= start_date) & (df["date"] <= end_date)]
            if not df.empty:
                print(f"[market] 港股 {symbol} 来自新浪财经 ({len(df)} 条)")
                return df
    except Exception as e:
        print(f"[market] 新浪财经港股 {symbol} 失败: {e}")
    return None


def fetch_cn_spot(symbols: list):
    """A股实时行情 - 新浪财经(stock_zh_a_spot)"""
    import akshare as ak
    results = {}
    try:
        df = ak.stock_zh_a_spot()
        if df is not None and not df.empty:
            for sym in symbols:
                # 新浪财经接口代码带 sh/sz 前缀
                prefix = "sh" + sym if sym.startswith(("6", "9")) else "sz" + sym
                row = df[df["代码"] == prefix]
                if not row.empty:
                    r = row.iloc[0]
                    results[sym] = {
                        "current_price": float(r.get("最新价", 0)) if pd.notna(r.get("最新价")) else None,
                        "previous_close": float(r.get("昨收", 0)) if pd.notna(r.get("昨收")) else None,
                        "open": float(r.get("今开", 0)) if pd.notna(r.get("今开")) else None,
                        "high": float(r.get("最高", 0)) if pd.notna(r.get("最高")) else None,
                        "low": float(r.get("最低", 0)) if pd.notna(r.get("最低")) else None,
                        "change_pct": float(r.get("涨跌幅", 0)) if pd.notna(r.get("涨跌幅")) else None,
                        "change": float(r.get("涨跌额", 0)) if pd.notna(r.get("涨跌额")) else None,
                        "volume": int(r.get("成交量", 0)) if pd.notna(r.get("成交量")) else None,
                    }
    except Exception as e:
        print(f"[market] 新浪财经A股实时行情失败: {e}")
    return results

def fetch_hk_spot(symbols: list):
    """港股实时行情 - 用历史数据最后一笔 close 作为近似实时价"""
    results = {}
    for sym in symbols:
        try:
            import akshare as ak
            df = ak.stock_hk_daily(symbol=str(sym), adjust="qfq")
            if df is not None and not df.empty:
                latest = df.iloc[-1]
                results[sym] = {
                    "current_price": float(latest["close"]) if pd.notna(latest.get("close")) else None,
                    "previous_close": float(latest["close"]) if pd.notna(latest.get("close")) else None,
                    "open": float(latest["open"]) if pd.notna(latest.get("open")) else None,
                    "high": float(latest["high"]) if pd.notna(latest.get("high")) else None,
                    "low": float(latest["low"]) if pd.notna(latest.get("low")) else None,
                    "change_pct": None,
                    "change": None,
                    "volume": int(latest["volume"]) if pd.notna(latest.get("volume")) else None,
                }
        except Exception as e:
            print(f"[market] 港股实时行情失败 {sym}: {e}")
    return results


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "us":
        df = fetch_us_stock_history(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "cn":
        df = fetch_cn_stock_history(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "hk":
        df = fetch_hk_stock_history(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == "cn_spot":
        df = fetch_cn_spot(sys.argv[2:])
    elif cmd == "hk_spot":
        df = fetch_hk_spot(sys.argv[2:])
    else:
        print("unknown cmd")
        sys.exit(1)
    if isinstance(df, pd.DataFrame):
        print(json.dumps(df.to_dict(orient="records") if df is not None else []))
    else:
        print(json.dumps(df))
