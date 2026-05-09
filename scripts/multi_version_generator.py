#!/usr/bin/env python3
"""
多版本生成 + A/B 测试系统

生成 3 个不同风格的版本:
- 版本 A: 偏重技术分析 (适合科技圈受众)
- 版本 B: 偏重投资逻辑 (适合股民受众)
- 版本 C: 偏重故事叙述 (适合大众受众)

用户选择/自动评分 → 最佳版本
"""

import os
import sys
import json
import random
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

from kb_config import OUTPUT_ROOT, DATE_DIR, PODCASTS_DIR

from common import setup_env
setup_env()

# API 配置
API_KEY = os.getenv("API_KEY") or os.getenv("KIMI_API_KEY") or os.getenv("DEEPSEEK_API_KEY")
BASE_URL = os.getenv("BASE_URL") or os.getenv("KIMI_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL")
MODEL = os.getenv("MODEL") or os.getenv("KIMI_MODEL") or os.getenv("DEEPSEEK_MODEL") or "gpt-4o"

client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=180.0)


# 三个版本的风格定义
VERSION_STYLES = {
    "A": {
        "name": "技术分析版",
        "audience": "科技圈受众",
        "style_prompt": """
【版本 A - 技术分析版】
- 重点：技术参数、产品竞争力、行业地位、护城河分析
- 风格：专业、理性、数据驱动
- 适合：科技爱好者、行业分析师
- 语气：客观冷静，多用专业术语
- 结构：技术亮点 → 竞争优势 → 市场空间 → 风险提示
""",
    },
    "B": {
        "name": "投资逻辑版",
        "audience": "股民受众",
        "style_prompt": """
【版本 B - 投资逻辑版】
- 重点：估值水平、盈利预期、催化剂、买卖点
- 风格：直接、实用、结果导向
- 适合：价值投资者、股民
- 语气：像陈小全一样通俗易懂，用生活化类比
- 结构：当前价格 → 估值分析 → 上涨逻辑 → 目标价 → 操作建议
""",
    },
    "C": {
        "name": "故事叙述版",
        "audience": "大众受众",
        "style_prompt": """
【版本 C - 故事叙述版】
- 重点：创业故事、人物命运、行业变迁、情感共鸣
- 风格：生动、有情节、引人入胜
- 适合：普通观众、泛财经受众
- 语气：像讲故事，有起伏、有悬念
- 结构：开场悬念 → 发展历程 → 关键转折 → 现状 → 未来展望
""",
    },
}


def generate_script_version(
    company: str,
    theme: Optional[str],
    version: str,
    context: Dict[str, Any],
    style_samples: List[str],
    news: List[str],
) -> str:
    """生成指定版本的口播稿"""
    
    style_info = VERSION_STYLES.get(version, VERSION_STYLES["B"])
    
    # 构建 prompt
    prompt = f"""
{style_info['style_prompt']}

【公司信息】
- 公司：{company}
- 主题：{theme or '综合分析'}

【陈小全风格参考】
以下是陈小全原文的风格样本，请模仿其语气和表达方式:
{chr(10).join(style_samples[:5])}

【最新数据】
{json.dumps(context.get('company_data', {}), ensure_ascii=False, indent=2)}

【相关新闻】
{chr(10).join(news[:5]) if news else '无最新新闻'}

【生成要求】
1. 时长：3-5 分钟口播 (约 800-1200 字)
2. 必须体现{style_info['name']}的特点
3. 保持陈小全的口语化风格
4. 数据准确，不夸大
5. 有明确的观点和建议

请直接输出完整口播稿，不要解释:
"""
    
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7 + (0.1 if version == "C" else 0),  # 故事版温度稍高
            max_tokens=2000,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"❌ 生成{style_info['name']}失败：{e}")
        return f"【{style_info['name']}生成失败】"


def evaluate_versions(versions: Dict[str, str], quality_reports: Dict[str, Dict]) -> Dict[str, Any]:
    """评估多个版本，推荐最佳版本"""
    
    # 使用 LLM 进行 A/B 测试评估
    prompt = f"""
以下是同一主题的 3 个口播稿版本，请评估并推荐最佳版本:

【版本 A - 技术分析版】
{versions.get('A', '')[:800]}

【版本 B - 投资逻辑版】
{versions.get('B', '')[:800]}

【版本 C - 故事叙述版】
{versions.get('C', '')[:800]}

【质量评分】
{json.dumps(quality_reports, ensure_ascii=False, indent=2)}

请从以下维度评估:
1. 哪个版本最吸引人？
2. 哪个版本信息最清晰？
3. 哪个版本最适合传播？
4. 综合推荐哪个版本？

返回 JSON:
{{
  "winner": "A/B/C",
  "reasons": ["原因 1", "原因 2"],
  "scores": {{
    "A": {{"appeal": 0.8, "clarity": 0.9, "virality": 0.7}},
    "B": {{"appeal": 0.7, "clarity": 0.8, "virality": 0.9}},
    "C": {{"appeal": 0.9, "clarity": 0.7, "virality": 0.8}}
  }},
  "suggestions": "改进建议"
}}
"""
    
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=800,
        )
        
        content = response.choices[0].message.content
        import re
        json_match = re.search(r'\{[^}]+\}', content, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
    except Exception as e:
        print(f"⚠️ A/B 测试评估失败：{e}")
    
    # 默认推荐质量分最高的版本
    if quality_reports:
        best_version = max(quality_reports.keys(), key=lambda v: quality_reports[v].get('overall_score', 0))
        return {
            "winner": best_version,
            "reasons": ["质量评分最高"],
            "scores": {v: {"overall": quality_reports[v].get('overall_score', 0)} for v in quality_reports},
            "suggestions": ""
        }
    
    return {"winner": "B", "reasons": ["默认推荐投资逻辑版"], "scores": {}, "suggestions": ""}


def generate_multi_versions(
    company: str,
    theme: Optional[str] = None,
    context: Optional[Dict] = None,
    news: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """生成多个版本并评估"""
    
    print(f"🎯 开始多版本生成：{company}")
    
    # 加载风格样本
    from kb_config import STYLE_BANK
    style_file = STYLE_BANK / "style_bank.json"
    style_samples = []
    if style_file.exists():
        data = json.loads(style_file.read_text(encoding="utf-8"))
        for item in data.get("风格表达", [])[:10]:
            style_samples.append(item.get("content", ""))
    
    context = context or {}
    news = news or []
    
    # 生成三个版本
    versions = {}
    quality_reports = {}
    
    for version_key in ["A", "B", "C"]:
        style_name = VERSION_STYLES[version_key]["name"]
        print(f"   📝 生成{style_name}...")
        
        script = generate_script_version(company, theme, version_key, context, style_samples, news)
        versions[version_key] = script
        
        # 质量评估
        from quality_evaluator import generate_quality_report
        report = generate_quality_report(script, context.get('company_data'))
        quality_reports[version_key] = report
        
        print(f"      ✓ {style_name}: {report['overall_score']:.2f} ({report['grade']})")
    
    # A/B 测试评估
    print("   📊 进行 A/B 测试评估...")
    ab_result = evaluate_versions(versions, quality_reports)
    
    result = {
        "timestamp": datetime.now().isoformat(),
        "company": company,
        "theme": theme,
        "versions": versions,
        "quality_reports": quality_reports,
        "ab_test_result": ab_result,
        "recommended_version": ab_result["winner"],
    }
    
    return result


def save_multi_versions(result: Dict[str, Any], output_dir: Optional[Path] = None) -> List[Path]:
    """保存多个版本的口播稿"""
    
    # 使用日期组织的目录
    output_dir = output_dir or DATE_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    
    company = result["company"]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    saved_files = []
    
    # 保存每个版本
    for version_key, script in result["versions"].items():
        version_name = VERSION_STYLES[version_key]["name"]
        filename = f"{company}_{version_key}版_{version_name}_{timestamp}.txt"
        filepath = output_dir / filename
        filepath.write_text(script, encoding="utf-8")
        saved_files.append(filepath)
        print(f"   📄 已保存：{filepath.relative_to(OUTPUT_ROOT)}")
    
    # 保存 A/B 测试结果
    ab_filename = f"{company}_AB 测试报告_{timestamp}.json"
    ab_filepath = output_dir / ab_filename
    ab_filepath.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    saved_files.append(ab_filepath)
    print(f"   📊 已保存 A/B 测试报告：{ab_filepath.relative_to(OUTPUT_ROOT)}")
    
    # 保存推荐版本
    recommended = result["recommended_version"]
    recommended_script = result["versions"][recommended]
    recommended_filename = f"{company}_推荐版本_{VERSION_STYLES[recommended]['name']}_{timestamp}.txt"
    recommended_filepath = output_dir / recommended_filename
    recommended_filepath.write_text(recommended_script, encoding="utf-8")
    saved_files.append(recommended_filepath)
    print(f"   ⭐ 已保存推荐版本：{recommended_filepath.relative_to(OUTPUT_ROOT)}")
    
    return saved_files


def main():
    """命令行入口"""
    if len(sys.argv) < 2:
        print("用法：python3 scripts/multi_version_generator.py <公司名> [主题]")
        print("示例：python3 scripts/multi_version_generator.py 小米汽车 新能源汽车")
        sys.exit(1)
    
    company = sys.argv[1]
    theme = sys.argv[2] if len(sys.argv) > 2 else None
    
    # 生成多版本
    result = generate_multi_versions(company, theme)
    
    # 保存
    saved_files = save_multi_versions(result)
    
    # 输出总结
    print(f"\n{'='*60}")
    print(f"🎉 多版本生成完成")
    print(f"   公司：{company}")
    print(f"   推荐版本：{VERSION_STYLES[result['recommended_version']]['name']}")
    print(f"   理由：{', '.join(result['ab_test_result']['reasons'])}")
    print(f"   保存文件：{len(saved_files)}个")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
