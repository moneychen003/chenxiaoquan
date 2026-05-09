#!/usr/bin/env python3
"""
陈小全 AI 问答机器人 - Telegram 版本

功能:
- 用户： "陈小全怎么看小米汽车？"
- RAG 检索 → 陈小全历史观点 + 最新数据
- 实时生成回答 (文字/语音)

部署：Telegram Bot (your_bot_username)
"""

import os
import sys
import json
import re
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime


try:
    import requests
except ImportError:
    os.system(f"{sys.executable} -m pip install requests -q")
    import requests

try:
    from openai import OpenAI
except ImportError:
    os.system(f"{sys.executable} -m pip install openai -q")
    from openai import OpenAI

from kb_config import (

from common import setup_env
setup_env()
    STYLE_BANK, FRAMEWORK_BANK, CASE_BANK, QUOTE_BANK,
    COMPANY_INDEX, COMPILED_DIR, EXTERNAL_DATA_ROOT
)

# Telegram 配置 (从 .env 读取)
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# API 配置
API_KEY = os.getenv("API_KEY") or os.getenv("KIMI_API_KEY") or os.getenv("DEEPSEEK_API_KEY")
BASE_URL = os.getenv("BASE_URL") or os.getenv("KIMI_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL")
MODEL = os.getenv("MODEL") or os.getenv("KIMI_MODEL") or os.getenv("DEEPSEEK_MODEL") or "gpt-4o"

client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=120.0)


class ChenxiaoquanRAG:
    """陈小全知识库 RAG 检索"""
    
    def __init__(self):
        self.style_bank = self.load_json(STYLE_BANK / "style_bank.json")
        self.framework_bank = self.load_json(FRAMEWORK_BANK / "framework_bank.json")
        self.case_bank = self.load_json(CASE_BANK / "case_bank.json")
        self.quote_bank = self.load_json(QUOTE_BANK / "quote_bank.json")
        self.company_index = self.load_json(COMPANY_INDEX / "company_index.json")
    
    def load_json(self, path: Path) -> Dict:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return {}
    
    def search_company(self, company_name: str) -> Dict[str, Any]:
        """检索公司相关信息"""
        result = {
            "company_profile": None,
            "related_cases": [],
            "related_quotes": [],
            "market_data": None,
        }
        
        # 1. 检索公司索引
        for entry in self.company_index.get("companies", []):
            if company_name in entry.get("name", "") or company_name in entry.get("keywords", []):
                result["company_profile"] = entry
                break
        
        # 2. 检索相关案例
        for case in self.case_bank.get("cases", [])[:10]:
            if company_name in case.get("company", "") or company_name in case.get("content", ""):
                result["related_cases"].append(case)
        
        # 3. 检索相关金句
        for quote in self.quote_bank.get("quotes", [])[:5]:
            if any(kw in quote.get("content", "") for kw in [company_name, "价值投资", "护城河"]):
                result["related_quotes"].append(quote)
        
        # 4. 检索最新市场数据
        profile_file = EXTERNAL_DATA_ROOT / "company_profiles" / f"{company_name}.json"
        if profile_file.exists():
            result["market_data"] = json.loads(profile_file.read_text(encoding="utf-8"))
        
        return result
    
    def search_viewpoint(self, topic: str) -> List[Dict]:
        """检索陈小全对某主题的历史观点"""
        viewpoints = []
        
        # 从风格库中检索相关表达
        for item in self.style_bank.get("风格表达", []):
            content = item.get("content", "")
            if topic in content:
                viewpoints.append({
                    "type": "风格表达",
                    "content": content,
                    "context": item.get("context", ""),
                })
        
        # 从框架库中检索分析框架
        for item in self.framework_bank.get("frameworks", [])[:5]:
            if topic in item.get("name", "") or topic in item.get("description", ""):
                viewpoints.append({
                    "type": "分析框架",
                    "content": item.get("description", ""),
                    "steps": item.get("steps", []),
                })
        
        return viewpoints[:10]


class ChenxiaoquanChatBot:
    """陈小全 AI 问答机器人"""
    
    def __init__(self):
        self.rag = ChenxiaoquanRAG()
        self.conversation_history = []
    
    def extract_company_from_query(self, query: str) -> Optional[str]:
        """从用户问题中提取公司名称"""
        # 常见公司关键词
        companies = [
            "茅台", "五粮液", "洋河", "宁德时代", "比亚迪", "小米",
            "腾讯", "阿里", "华为", "苹果", "特斯拉", "蔚来", "小鹏",
            "理想", "星巴克", "麦当劳", "泡泡玛特", "名创优品", "海康威视",
            "恒瑞医药", "药明康德", "招商银行", "平安", "万科", "格力",
            "美的", "海尔", "伊利", "蒙牛", "农夫山泉", "顺丰", "京东",
        ]
        
        for company in companies:
            if company in query:
                return company
        
        return None
    
    def generate_answer(self, query: str) -> str:
        """生成回答"""
        print(f"🤔 理解问题：{query}")
        
        # 1. 提取公司/主题
        company = self.extract_company_from_query(query)
        topic = company or query
        
        # 2. RAG 检索
        print(f"🔍 检索知识库：{topic}")
        company_data = self.rag.search_company(topic) if company else {}
        viewpoints = self.rag.search_viewpoint(topic)
        
        # 3. 获取最新数据
        market_data = company_data.get("market_data", {})
        market_summary = market_data.get("market_summary", {})
        recent_news = market_data.get("news", [])[:5]
        
        # 4. 构建 prompt
        prompt = f"""
你是"陈小全",一位资深价值投资专家。请用陈小全的风格回答用户问题。

【陈小全风格特点】
- 说话通俗易懂，爱用生活化类比
- 语气亲切，像跟朋友聊天
- 常用口头禅："我跟你说"、"说白了"、"记住这句话"、"晃悠"
- 观点鲜明，不模棱两可
- 喜欢用反问句加强语气

【陈小全历史观点参考】
{chr(10).join([f"- {v['content']}" for v in viewpoints[:5]]) if viewpoints else '无相关历史观点'}

{f'''
【{company}最新数据】
当前价格：{market_summary.get("current_price", "N/A")}
涨跌幅：{market_summary.get("period_return_pct", "N/A")}%
市值：{market_summary.get("market_cap", "N/A")}
PE: {market_summary.get("pe_ratio", "N/A")}
''' if market_summary else '无最新数据'}

{f'''
【相关新闻】
{chr(10).join([f"- {n.get('title', '')}" for n in recent_news]) if recent_news else '无最新新闻'}
''' if recent_news else ''}

【用户问题】
{query}

【回答要求】
1. 用陈小全的口吻，像跟朋友聊天一样
2. 如果有数据，要融入回答中
3. 观点要明确，不要模棱两可
4. 长度：200-400 字
5. 最后可以给一个总结性的建议

请直接输出回答，不要解释:
"""
        
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=800,
            )
            
            answer = response.choices[0].message.content.strip()
            print(f"✅ 生成回答完成")
            return answer
            
        except Exception as e:
            print(f"❌ 生成失败：{e}")
            return f"抱歉，暂时无法回答这个问题。请稍后再试。"
    
    def chat(self, query: str) -> Dict[str, str]:
        """处理用户聊天请求"""
        # 保存历史
        self.conversation_history.append({
            "role": "user",
            "content": query,
            "timestamp": datetime.now().isoformat(),
        })
        
        # 生成回答
        answer = self.generate_answer(query)
        
        # 保存回答
        self.conversation_history.append({
            "role": "assistant",
            "content": answer,
            "timestamp": datetime.now().isoformat(),
        })
        
        # 限制历史长度
        if len(self.conversation_history) > 20:
            self.conversation_history = self.conversation_history[-20:]
        
        return {
            "query": query,
            "answer": answer,
            "timestamp": datetime.now().isoformat(),
        }


class TelegramBot:
    """Telegram Bot 控制器"""
    
    def __init__(self, bot_token: str):
        self.bot_token = bot_token
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
        self.chat_bot = ChenxiaoquanChatBot()
    
    def send_message(self, chat_id: str, text: str, parse_mode: str = "Markdown") -> bool:
        """发送消息"""
        url = f"{self.base_url}/sendMessage"
        
        # 分割长消息
        max_length = 4096
        messages = [text[i:i+max_length] for i in range(0, len(text), max_length)]
        
        for msg in messages:
            try:
                # 注意：Telegram API 在中国大陆需要代理，可在 .env 设 HTTPS_PROXY
                proxy_url = os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY") or ""
                proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None

                response = requests.post(
                    url,
                    json={
                        "chat_id": chat_id,
                        "text": msg,
                        "parse_mode": parse_mode,
                    },
                    proxies=proxies,
                    timeout=30,
                )
                
                if response.status_code == 200:
                    print(f"✅ 消息已发送")
                else:
                    print(f"⚠️ 发送失败：{response.text}")
                    return False
                    
            except Exception as e:
                print(f"❌ 发送异常：{e}")
                return False
        
        return True
    
    def get_updates(self, offset: Optional[int] = None) -> List[Dict]:
        """获取更新"""
        url = f"{self.base_url}/getUpdates"
        params = {"offset": offset, "timeout": 30} if offset else {"timeout": 30}
        
        try:
            proxy_url = os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY") or ""
            proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None

            response = requests.get(url, params=params, proxies=proxies, timeout=40)
            if response.status_code == 200:
                return response.json().get("result", [])
        except Exception as e:
            print(f"❌ 获取更新失败：{e}")
        
        return []
    
    def handle_message(self, message: Dict):
        """处理单条消息"""
        chat_id = str(message["chat"]["id"])
        text = message.get("text", "")
        
        print(f"\n📨 收到消息 from {chat_id}: {text[:50]}...")
        
        # 生成回答
        result = self.chat_bot.chat(text)
        answer = result["answer"]
        
        # 发送回答
        self.send_message(chat_id, answer)
    
    def run_polling(self):
        """轮询模式运行"""
        print("🤖 陈小全 AI 问答机器人启动...")
        print(f"   Bot Token: {self.bot_token[:20]}...")
        print(f"   按 Ctrl+C 停止\n")
        
        offset = None
        
        while True:
            try:
                updates = self.get_updates(offset)
                
                for update in updates:
                    offset = update["update_id"] + 1
                    
                    if "message" in update:
                        self.handle_message(update["message"])
                
            except KeyboardInterrupt:
                print("\n👋 机器人已停止")
                break
            except Exception as e:
                print(f"❌ 错误：{e}")
                import time
                time.sleep(5)


def send_telegram_test_message():
    """发送测试消息"""
    bot = TelegramBot(TELEGRAM_BOT_TOKEN)
    
    test_query = "陈小全怎么看小米汽车？"
    print(f"🧪 测试问题：{test_query}\n")
    
    result = bot.chat_bot.chat(test_query)
    
    print(f"\n📝 回答:\n{result['answer']}\n")
    
    # 发送到指定聊天
    bot.send_message(TELEGRAM_CHAT_ID, f"🧪 测试消息\n\n问题：{test_query}\n\n回答:\n{result['answer']}")


def main():
    """命令行入口"""
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        send_telegram_test_message()
    else:
        # 运行机器人
        bot = TelegramBot(TELEGRAM_BOT_TOKEN)
        bot.run_polling()


if __name__ == "__main__":
    main()
