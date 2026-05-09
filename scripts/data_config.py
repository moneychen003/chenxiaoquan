"""
外部数据层 - 配置与路径
"""

from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent

EXTERNAL_DATA_ROOT = PROJECT_ROOT / "external_data"
NEWS_DIR = EXTERNAL_DATA_ROOT / "news"
MARKET_DATA_DIR = EXTERNAL_DATA_ROOT / "market_data"
COMPANY_PROFILES_DIR = EXTERNAL_DATA_ROOT / "company_profiles"
COMPILED_DIR = EXTERNAL_DATA_ROOT / "compiled"

# 确保目录存在
for d in [NEWS_DIR / "jinshi", NEWS_DIR / "cailianshe", NEWS_DIR / "36kr",
          MARKET_DATA_DIR / "daily", MARKET_DATA_DIR / "realtime",
          COMPANY_PROFILES_DIR, COMPILED_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# 数据缓存策略
CACHE_DAYS = {
    "market_daily": 1,      # 日线数据每天更新一次
    "market_realtime": 0,   # 实时数据每次重新拉
    "news": 1,              # 新闻缓存1天（可增量补充）
}
