#!/usr/bin/env python3
"""
主题聚类与自动发现系统

功能:
- 自动分析最近热点 (雪球/微博/知乎热门股票话题)
- 检测知识库中哪些公司有最新数据
- 自动生成选题建议："建议生成：宁德时代 (利好消息 +3)"
"""

import os
import sys
import json
import re
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from collections import Counter


try:
    import requests
except ImportError:
    os.system(f"{sys.executable} -m pip install requests -q")
    import requests

from kb_config import COMPANY_INDEX, EXTERNAL_DATA_ROOT, COMPILED_DIR

from common import setup_env
setup_env()


class HotTopicDetector:
    """热点话题检测器"""
    
    def __init__(self):
        self.proxy = os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY") or ""
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        }
    
    def fetch_xueqiu_hot(self) -> List[Dict[str, Any]]:
        """获取雪球热门股票话题"""
        hot_topics = []
        
        try:
            # 雪球热门股票
            url = "https://xueqiu.com/v4/statuses/hot_list.json"
            response = requests.get(url, headers=self.headers, proxies={"http": self.proxy, "https": self.proxy}, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                for item in data.get("hot_list", [])[:20]:
                    hot_topics.append({
                        "source": "雪球",
                        "title": item.get("title", ""),
                        "stock_symbol": item.get("symbol", ""),
                        "stock_name": item.get("stock_name", ""),
                        "heat": item.get("heat", 0),
                        "change_percent": item.get("change_percent", 0),
                    })
        except Exception as e:
            print(f"⚠️ 获取雪球热门失败：{e}")
        
        return hot_topics
    
    def fetch_weibo_finance(self) -> List[Dict[str, Any]]:
        """获取微博财经热门话题"""
        hot_topics = []
        
        try:
            # 微博热搜 (财经相关)
            url = "https://weibo.com/ajax/side/hotSearch"
            response = requests.get(url, headers=self.headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                for item in data.get("data", {}).get("realtime", [])[:30]:
                    title = item.get("note", "")
                    # 筛选财经相关
                    if any(kw in title for kw in ["股票", "基金", "财经", "股市", "A 股", "涨停", "跌停"]):
                        hot_topics.append({
                            "source": "微博",
                            "title": title,
                            "heat": item.get("num", 0),
                            "trend": item.get("trend_icon", ""),
                        })
        except Exception as e:
            print(f"⚠️ 获取微博热门失败：{e}")
        
        return hot_topics
    
    def fetch_zhihu_stocks(self) -> List[Dict[str, Any]]:
        """获取知乎股票话题"""
        hot_topics = []
        
        try:
            # 知乎热榜 (财经分类)
            url = "https://www.zhihu.com/api/v3/feed/topstory/hot-lists/finance?limit=20"
            response = requests.get(url, headers=self.headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                for item in data.get("data", [])[:20]:
                    target = item.get("target", {})
                    hot_topics.append({
                        "source": "知乎",
                        "title": target.get("title", ""),
                        "heat": target.get("follower_count", 0),
                        "url": target.get("url", ""),
                    })
        except Exception as e:
            print(f"⚠️ 获取知乎热门失败：{e}")
        
        return hot_topics
    
    def get_all_hot_topics(self) -> Dict[str, List[Dict]]:
        """获取所有平台的热门话题"""
        print("🔥 正在获取热门话题...")
        
        xueqiu = self.fetch_xueqiu_hot()
        print(f"   ✓ 雪球：{len(xueqiu)}个热门")
        
        weibo = self.fetch_weibo_finance()
        print(f"   ✓ 微博：{len(weibo)}个财经热门")
        
        zhihu = self.fetch_zhihu_stocks()
        print(f"   ✓ 知乎：{len(zhihu)}个财经话题")
        
        return {
            "xueqiu": xueqiu,
            "weibo": weibo,
            "zhihu": zhihu,
            "timestamp": datetime.now().isoformat(),
        }


class CompanyDataMonitor:
    """公司数据监控器"""
    
    def __init__(self):
        self.company_index = self.load_company_index()
        self.external_data_dir = EXTERNAL_DATA_ROOT / "company_profiles"
    
    def load_company_index(self) -> Dict:
        """加载公司索引"""
        index_file = COMPANY_INDEX / "company_index.json"
        if index_file.exists():
            return json.loads(index_file.read_text(encoding="utf-8"))
        return {}
    
    def check_company_updates(self) -> List[Dict[str, Any]]:
        """检查哪些公司有最新数据更新"""
        updates = []
        
        if not self.external_data_dir.exists():
            return updates
        
        # 扫描最近 7 天更新的公司数据
        seven_days_ago = datetime.now() - timedelta(days=7)
        
        for company_file in self.external_data_dir.glob("*.json"):
            try:
                mtime = datetime.fromtimestamp(company_file.stat().st_mtime)
                if mtime > seven_days_ago:
                    data = json.loads(company_file.read_text(encoding="utf-8"))
                    
                    # 检查是否有新数据
                    news_count = len(data.get("news", []))
                    has_price_update = "market_summary" in data
                    
                    if news_count > 0 or has_price_update:
                        updates.append({
                            "company": company_file.stem,
                            "update_time": mtime.isoformat(),
                            "news_count": news_count,
                            "has_price_update": has_price_update,
                            "market_summary": data.get("market_summary", {}),
                        })
            except Exception as e:
                print(f"⚠️ 读取{company_file}失败：{e}")
        
        # 按更新时间排序
        updates.sort(key=lambda x: x["update_time"], reverse=True)
        
        return updates
    
    def detect_positive_news(self, company_data: Dict) -> int:
        """检测利好消息数量"""
        positive_count = 0
        
        # 检查涨跌幅
        market_summary = company_data.get("market_summary", {})
        if market_summary.get("period_return_pct", 0) > 0:
            positive_count += 1
        
        # 检查新闻标题中的利好关键词
        positive_keywords = ["增长", "上涨", "突破", "利好", "超预期", "盈利", "扩张", "新品", "签约", "合作"]
        for news in company_data.get("news", [])[:20]:
            title = news.get("title", "")
            if any(kw in title for kw in positive_keywords):
                positive_count += 1
        
        return positive_count


class TopicRecommendationEngine:
    """选题推荐引擎"""
    
    def __init__(self):
        self.hot_detector = HotTopicDetector()
        self.data_monitor = CompanyDataMonitor()
    
    def extract_stock_names(self, topics: List[Dict]) -> Counter:
        """从热门话题中提取股票名称"""
        stock_counter = Counter()
        
        for topic in topics:
            # 从雪球直接获取
            if "stock_name" in topic:
                stock_counter[topic["stock_name"]] += topic.get("heat", 1)
            
            # 从标题提取 (简单规则)
            title = topic.get("title", "")
            # 匹配常见股票名模式
            patterns = [
                r'([A 股][\u4e00-\u9fa5]{2,4})',
                r'([\u4e00-\u9fa5]{2,4}股份)',
                r'([\u4e00-\u9fa5]{2,4}集团)',
                r'([\u4e00-\u9fa5]{2,4}科技)',
                r'(茅台 | 宁德 | 比亚迪 | 小米 | 华为 | 腾讯 | 阿里)',
            ]
            for pattern in patterns:
                matches = re.findall(pattern, title)
                for match in matches:
                    stock_counter[match] += 1
        
        return stock_counter
    
    def generate_recommendations(self) -> List[Dict[str, Any]]:
        """生成选题建议"""
        print("🎯 正在生成选题建议...\n")
        
        # 获取热门话题
        hot_topics = self.hot_detector.get_all_hot_topics()
        
        # 提取热门股票
        all_topics = hot_topics["xueqiu"] + hot_topics["weibo"] + hot_topics["zhihu"]
        stock_counter = self.extract_stock_names(all_topics)
        
        # 获取公司数据更新
        company_updates = self.data_monitor.check_company_updates()
        
        # 合并信息生成推荐
        recommendations = []
        
        # 1. 热门股票推荐
        for stock_name, heat_score in stock_counter.most_common(10):
            # 检查知识库中是否有该公司
            has_data = any(u["company"] == stock_name for u in company_updates)
            
            # 检测利好消息
            positive_news = 0
            if has_data:
                for update in company_updates:
                    if update["company"] == stock_name:
                        # 加载完整数据
                        profile_file = self.data_monitor.external_data_dir / f"{stock_name}.json"
                        if profile_file.exists():
                            data = json.loads(profile_file.read_text(encoding="utf-8"))
                            positive_news = self.data_monitor.detect_positive_news(data)
                        break
            
            recommendation_score = heat_score * 0.6 + (positive_news * 100) * 0.4
            
            recommendations.append({
                "type": "热门股票",
                "company": stock_name,
                "reason": f"全网热度：{heat_score}, 利好消息：+{positive_news}",
                "priority": "高" if recommendation_score > 500 else "中",
                "recommendation_score": recommendation_score,
                "has_data": has_data,
            })
        
        # 2. 数据更新公司推荐
        for update in company_updates[:10]:
            if not any(r["company"] == update["company"] for r in recommendations):
                positive_news = self.data_monitor.detect_positive_news({
                    "market_summary": update.get("market_summary", {}),
                })
                
                recommendations.append({
                    "type": "数据更新",
                    "company": update["company"],
                    "reason": f"最新数据：{update['news_count']}条新闻，股价更新：{'是' if update['has_price_update'] else '否'}",
                    "priority": "中",
                    "recommendation_score": update["news_count"] * 50,
                    "has_data": True,
                })
        
        # 按推荐分数排序
        recommendations.sort(key=lambda x: x["recommendation_score"], reverse=True)
        
        return recommendations
    
    def print_recommendations(self, recommendations: List[Dict]):
        """打印推荐列表"""
        print(f"\n{'='*60}")
        print(f"📋 选题建议 (按优先级排序)")
        print(f"{'='*60}\n")
        
        for i, rec in enumerate(recommendations[:15], 1):
            priority_icon = "🔥" if rec["priority"] == "高" else "📊"
            data_icon = "✅" if rec["has_data"] else "⚠️"
            
            print(f"{i}. {priority_icon} {rec['company']} {data_icon}")
            print(f"   类型：{rec['type']}")
            print(f"   理由：{rec['reason']}")
            print(f"   优先级：{rec['priority']}")
            print()
        
        print(f"{'='*60}")
        print(f"💡 使用方式:")
        print(f"   python3 scripts/generate.py \"公司名\"")
        print(f"   python3 scripts/multi_version_generator.py \"公司名\"")
        print(f"{'='*60}")
    
    def save_recommendations(self, recommendations: List[Dict], output_path: Optional[Path] = None):
        """保存推荐列表"""
        output_path = output_path or (EXTERNAL_DATA_ROOT / "topic_recommendations.json")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        output_path.write_text(json.dumps({
            "timestamp": datetime.now().isoformat(),
            "recommendations": recommendations,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        
        print(f"📄 推荐列表已保存：{output_path}")


def main():
    """命令行入口"""
    print("🚀 主题聚类与自动发现系统\n")
    
    engine = TopicRecommendationEngine()
    recommendations = engine.generate_recommendations()
    engine.print_recommendations(recommendations)
    engine.save_recommendations(recommendations)


if __name__ == "__main__":
    main()
