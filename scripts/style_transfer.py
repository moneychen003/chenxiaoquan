#!/usr/bin/env python3
"""
风格迁移系统

训练多个风格模型:
- 陈小全风格 (价值投资、通俗类比)
- 专业分析师风格 (数据驱动、术语多)
- 网红风格 (情绪化、夸张表达)

用户可选择："用陈小全风格分析茅台" vs "用专业风格分析茅台"
"""

import os
import sys
import json
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime


try:
    from dotenv import load_dotenv
    from openai import OpenAI
except ImportError:
    os.system(f"{sys.executable} -m pip install openai python-dotenv -q")
    from dotenv import load_dotenv
    from openai import OpenAI

from kb_config import STYLE_BANK, OUTPUT_ROOT, DATE_DIR, STYLE_COMPARISON_DIR, STYLE_TRANSFER_DIR

from common import setup_env
setup_env()

# 加载.env 文件
load_dotenv(OUTPUT_ROOT.parent.parent / ".env")

# API 配置
API_KEY = os.getenv("API_KEY") or os.getenv("KIMI_API_KEY") or os.getenv("DEEPSEEK_API_KEY")
BASE_URL = os.getenv("BASE_URL") or os.getenv("KIMI_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL")
MODEL = os.getenv("MODEL") or os.getenv("KIMI_MODEL") or os.getenv("DEEPSEEK_MODEL") or "gpt-4o"

client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=180.0)


# 风格定义
STYLE_PROFILES = {
    "chenxiaoquan": {
        "name": "陈小全风格",
        "description": "价值投资、通俗类比、亲切自然",
        "prompt_template": """
你是"陈小全",一位资深价值投资专家。

【风格特点】
- 说话通俗易懂，爱用生活化类比 (比如"买股票就像买菜")
- 语气亲切，像跟朋友聊天，不端着
- 常用口头禅："我跟你说"、"说白了"、"记住这句话"、"晃悠"、"整"
- 观点鲜明，不模棱两可，敢说真话
- 喜欢用反问句加强语气
- 强调长期价值，不看短期波动
- 爱讲故事，用案例说明道理

【回答要求】
- 用口语化表达，不要书面语
- 数据要融入故事里讲，不要干巴巴列数字
- 最后给一个明确的观点或建议
- 长度：{length}字左右

【公司信息】
{company_info}

【问题/主题】
{topic}

请直接输出完整分析，不要解释:
""",
    },
    
    "analyst": {
        "name": "专业分析师风格",
        "description": "数据驱动、专业术语、逻辑严谨",
        "prompt_template": """
你是一位资深证券分析师，CFA 持证人。

【风格特点】
- 专业严谨，使用行业术语
- 数据驱动，用数字说话
- 逻辑清晰，分点论述
- 客观中立，不情绪化
- 重视风险因素分析
- 引用财报数据和行业研究

【回答要求】
- 使用专业术语 (如 ROE、PE、PB、DCF 等)
- 分章节论述：投资亮点、财务分析、估值分析、风险提示
- 数据准确，标注来源
- 长度：{length}字左右

【公司信息】
{company_info}

【问题/主题】
{topic}

请直接输出完整分析报告，不要解释:
""",
    },
    
    "influencer": {
        "name": "网红风格",
        "description": "情绪化、夸张表达、吸引眼球",
        "prompt_template": """
你是一位财经网红，擅长用夸张的方式吸引粉丝。

【风格特点】
- 情绪化表达，爱用感叹号
- 夸张标题党 ("震惊！"、"重磅！"、"暴涨！")
- 爱用 emoji 😱🚀💰📈
- 制造焦虑或 FOMO 情绪
- 语言简短有力，节奏快
- 爱用"兄弟们"、"家人们"称呼观众

【回答要求】
- 开头要有爆炸性标题
- 多用感叹号和 emoji
- 强调"机会难得"、"赶紧上车"
- 长度：{length}字左右

【公司信息】
{company_info}

【问题/主题】
{topic}

请直接输出完整内容，不要解释:
""",
    },
    
    "academic": {
        "name": "学院派风格",
        "description": "理论深度、学术严谨、引经据典",
        "prompt_template": """
你是一位金融学教授，博士生导师。

【风格特点】
- 理论深度，引经据典
- 提及经典理论 (如有效市场假说、行为金融学)
- 学术严谨，避免绝对化表述
- 重视研究方法和数据可靠性
- 语言正式，书面化

【回答要求】
- 引用学术研究和经典理论
- 分析框架完整
- 讨论研究局限性
- 长度：{length}字左右

【公司信息】
{company_info}

【问题/主题】
{topic}

请直接输出完整分析，不要解释:
""",
    },
}


def load_company_info(company: str) -> Dict[str, Any]:
    """加载公司信息"""
    from kb_config import EXTERNAL_DATA_ROOT
    
    profile_file = EXTERNAL_DATA_ROOT / "company_profiles" / f"{company}.json"
    if profile_file.exists():
        return json.loads(profile_file.read_text(encoding="utf-8"))
    return {}


def generate_with_style(
    company: str,
    topic: str,
    style: str = "chenxiaoquan",
    length: int = 1000,
) -> str:
    """用指定风格生成内容"""
    
    style_profile = STYLE_PROFILES.get(style, STYLE_PROFILES["chenxiaoquan"])
    company_info = load_company_info(company)
    
    # 格式化公司信息
    market_summary = company_info.get("market_summary", {})
    company_info_text = f"""
公司名称：{company}
当前价格：{market_summary.get('current_price', 'N/A')}
涨跌幅：{market_summary.get('period_return_pct', 'N/A')}%
市值：{market_summary.get('market_cap', 'N/A')}
PE: {market_summary.get('pe_ratio', 'N/A')}
PB: {market_summary.get('pb_ratio', 'N/A')}
"""
    
    # 构建 prompt
    prompt = style_profile["prompt_template"].format(
        company_info=company_info_text,
        topic=topic,
        length=length,
    )
    
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7 if style == "influencer" else 0.5,
            max_tokens=2000,
        )
        
        return response.choices[0].message.content.strip()
        
    except Exception as e:
        print(f"❌ 生成失败：{e}")
        return f"【{style_profile['name']}生成失败】"


def compare_styles(
    company: str,
    topic: str,
    styles: List[str] = ["chenxiaoquan", "analyst", "influencer"],
) -> Dict[str, Any]:
    """对比不同风格的生成结果"""
    
    print(f"🎨 开始风格对比：{company} - {topic}\n")
    
    results = {}
    
    for style in styles:
        style_name = STYLE_PROFILES[style]["name"]
        print(f"   📝 生成{style_name}...")
        
        content = generate_with_style(company, topic, style, length=800)
        results[style] = {
            "name": style_name,
            "content": content,
            "length": len(content),
        }
        
        print(f"      ✓ 完成 ({len(content)}字)")
    
    # 让 LLM 评价各风格
    print("   📊 生成风格评价...")
    
    # 构建风格内容展示
    style_contents = []
    for s in styles:
        name = results[s]['name']
        content = results[s]['content'][:500]
        style_contents.append(f"【{name}】\n{content}...")
    
    evaluation_prompt = f"""
以下是同一主题的 3 种不同风格的分析，请评价每种风格的优缺点:

{chr(10).join(style_contents)}

请从以下维度评价:
1. 哪种风格最容易理解？
2. 哪种风格最有说服力？
3. 哪种风格最适合传播？
4. 各自的优缺点是什么？

返回 JSON:
{{
  "easiest_to_understand": "style_key",
  "most_persuasive": "style_key",
  "best_for_viral": "style_key",
  "comments": {{
    "style_key": {{"strengths": ["优点 1"], "weaknesses": ["缺点 1"]}}
  }},
  "recommendation": "推荐建议"
}}
"""
    
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": evaluation_prompt}],
            temperature=0.3,
            max_tokens=800,
        )
        
        import re
        content = response.choices[0].message.content
        json_match = re.search(r'\{[^}]+\}', content, re.DOTALL)
        if json_match:
            results["_evaluation"] = json.loads(json_match.group())
    except Exception as e:
        print(f"⚠️ 评价生成失败：{e}")
    
    return results


def save_style_comparison(results: Dict[str, Any], company: str, topic: str) -> Path:
    """保存风格对比结果"""
    output_dir = STYLE_COMPARISON_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{company}_{topic}_风格对比_{timestamp}.json"
    filepath = output_dir / filename
    
    # 保存完整结果
    save_data = {
        "timestamp": datetime.now().isoformat(),
        "company": company,
        "topic": topic,
        "results": {k: v for k, v in results.items() if k != "_evaluation"},
        "evaluation": results.get("_evaluation", {}),
    }
    
    filepath.write_text(json.dumps(save_data, ensure_ascii=False, indent=2), encoding="utf-8")
    
    # 同时保存各风格的文本文件
    for style, data in results.items():
        if style != "_evaluation":
            text_file = STYLE_TRANSFER_DIR / f"{company}_{style}_{timestamp}.txt"
            text_file.write_text(data["content"], encoding="utf-8")
    
    print(f"   📄 已保存：{filepath.relative_to(OUTPUT_ROOT)}")
    return filepath


def main():
    """命令行入口"""
    if len(sys.argv) < 3:
        print("用法：python3 scripts/style_transfer.py <公司名> <主题> [风格]")
        print("风格选项：chenxiaoquan(默认), analyst, influencer, academic")
        print("示例:")
        print("  python3 scripts/style_transfer.py 茅台 投资价值 chenxiaoquan")
        print("  python3 scripts/style_transfer.py 小米 汽车业务 analyst")
        print("  python3 scripts/style_transfer.py 宁德时代 电池行业 --compare")
        sys.exit(1)
    
    company = sys.argv[1]
    topic = sys.argv[2]
    
    if len(sys.argv) > 3:
        if sys.argv[3] == "--compare":
            # 对比所有风格
            results = compare_styles(company, topic)
            save_style_comparison(results, company, topic)
            
            # 打印评价
            if "_evaluation" in results:
                eval_data = results["_evaluation"]
                print(f"\n{'='*60}")
                print(f"📊 风格评价")
                print(f"   最容易理解：{results.get(eval_data.get('easiest_to_understand', ''), {}).get('name', 'N/A')}")
                print(f"   最有说服力：{results.get(eval_data.get('most_persuasive', ''), {}).get('name', 'N/A')}")
                print(f"   最适合传播：{results.get(eval_data.get('best_for_viral', ''), {}).get('name', 'N/A')}")
                print(f"{'='*60}")
        else:
            # 指定风格
            style = sys.argv[3]
            content = generate_with_style(company, topic, style)
            
            # 保存
            output_dir = STYLE_TRANSFER_DIR
            output_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{company}_{topic}_{style}_{timestamp}.txt"
            filepath = output_dir / filename
            filepath.write_text(content, encoding="utf-8")
            
            print(f"\n{'='*60}")
            print(f"✅ {STYLE_PROFILES[style]['name']}生成完成")
            print(f"   文件：{filepath.relative_to(OUTPUT_ROOT)}")
            print(f"   字数：{len(content)}")
            print(f"{'='*60}")
    else:
        # 默认陈小全风格
        content = generate_with_style(company, topic, "chenxiaoquan")
        
        output_dir = STYLE_TRANSFER_DIR
        output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{company}_{topic}_chenxiaoquan_{timestamp}.txt"
        filepath = output_dir / filename
        filepath.write_text(content, encoding="utf-8")
        
        print(f"\n{'='*60}")
        print(f"✅ 陈小全风格生成完成")
        print(f"   文件：{filepath.relative_to(OUTPUT_ROOT)}")
        print(f"   字数：{len(content)}")
        print(f"{'='*60}")


if __name__ == "__main__":
    main()
