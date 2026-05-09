#!/usr/bin/env python3
"""
口播稿质量评估系统

评估维度:
- 风格匹配度 (用 embedding 对比原文风格)
- 事实准确性 (检索验证数据)
- 流畅度 (LLM 打分)
- 信息密度 (字数/有效信息比)

输出：每篇口播稿附带 quality_report.json
"""

import os
import sys
import json
import re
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

from kb_config import STYLE_BANK, OUTPUT_ROOT, DATE_DIR, QUALITY_REPORTS_DIR

from common import setup_env
setup_env()

# 加载.env 文件
load_dotenv(OUTPUT_ROOT.parent.parent / ".env")

# API 配置
API_KEY = os.getenv("API_KEY") or os.getenv("KIMI_API_KEY") or os.getenv("DEEPSEEK_API_KEY")
BASE_URL = os.getenv("BASE_URL") or os.getenv("KIMI_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL")
MODEL = os.getenv("MODEL") or os.getenv("KIMI_MODEL") or os.getenv("DEEPSEEK_MODEL") or "gpt-4o"

client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=120.0)


def load_style_samples() -> List[str]:
    """加载陈小全原文风格样本"""
    style_file = STYLE_BANK / "style_bank.json"
    if style_file.exists():
        data = json.loads(style_file.read_text(encoding="utf-8"))
        # 从风格表达和金句中提取样本
        samples = []
        for item in data.get("风格表达", [])[:20]:
            samples.append(item.get("content", ""))
        for item in data.get("金句", [])[:10]:
            samples.append(item.get("content", ""))
        return samples
    return []


def calculate_embedding_similarity(text1: str, text2: str) -> float:
    """使用 embedding 计算两段文本的风格相似度"""
    try:
        # 获取两个文本的 embedding
        emb1 = client.embeddings.create(model="text-embedding-3-small", input=text1[:8000]).data[0].embedding
        emb2 = client.embeddings.create(model="text-embedding-3-small", input=text2[:8000]).data[0].embedding
        
        # 计算余弦相似度
        dot_product = sum(a * b for a, b in zip(emb1, emb2))
        norm1 = sum(a * a for a in emb1) ** 0.5
        norm2 = sum(b * b for b in emb2) ** 0.5
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        similarity = dot_product / (norm1 * norm2)
        return round(similarity, 4)
    except Exception as e:
        print(f"⚠️ Embedding 计算失败：{e}")
        return 0.5  # 返回默认值


def evaluate_style_match(script: str, style_samples: List[str]) -> Dict[str, Any]:
    """评估风格匹配度"""
    if not style_samples:
        return {"score": 0.5, "details": "无风格样本可供对比"}
    
    # 计算与每个风格样本的相似度，取平均
    similarities = []
    for sample in style_samples[:10]:  # 限制样本数量
        sim = calculate_embedding_similarity(script, sample)
        similarities.append(sim)
    
    avg_similarity = sum(similarities) / len(similarities) if similarities else 0.5
    
    # 风格特征检测
    style_features = {
        "has_colloquialisms": bool(re.search(r'(我跟你说 | 说白了 | 记住这句话 | 晃悠 | 整 | 搞)', script)),
        "has_rhetorical_questions": bool(re.search(r'\?|？', script)),
        "has_repetitions": bool(re.search(r'(.{2,4})\1', script)),
        "has_mood_words": bool(re.search(r'(真的 | 确实 | 绝对 | 肯定 | 必须)', script)),
        "avg_sentence_length": len(script) / max(1, script.count('。') + script.count('！') + script.count('？')),
    }
    
    # 理想特征
    ideal_features = {
        "has_colloquialisms": True,
        "has_rhetorical_questions": True,
        "has_repetitions": True,
        "has_mood_words": True,
        "avg_sentence_length": (30, 80),  # 口语化句子不宜过长
    }
    
    feature_score = sum([
        1 if style_features["has_colloquialisms"] else 0,
        1 if style_features["has_rhetorical_questions"] else 0,
        1 if style_features["has_repetitions"] else 0,
        1 if style_features["has_mood_words"] else 0,
        1 if ideal_features["avg_sentence_length"][0] <= style_features["avg_sentence_length"] <= ideal_features["avg_sentence_length"][1] else 0,
    ]) / 5
    
    # 综合得分 (embedding 相似度占 60%, 特征匹配占 40%)
    final_score = 0.6 * avg_similarity + 0.4 * feature_score
    
    return {
        "score": round(final_score, 4),
        "embedding_similarity": round(avg_similarity, 4),
        "feature_match": round(feature_score, 4),
        "style_features": style_features,
        "details": f"与陈小全原文风格相似度：{avg_similarity:.2%}, 特征匹配度：{feature_score:.2%}"
    }


def evaluate_factual_accuracy(script: str, external_data: Optional[Dict] = None) -> Dict[str, Any]:
    """评估事实准确性"""
    issues = []
    
    # 检测数字/数据声明
    number_patterns = re.findall(r'(\d+(?:\.\d+)?(?:%|倍 | 亿 | 万 | 千)?)', script)
    
    if external_data:
        # 验证股价数据
        ms = external_data.get("market_summary", {})
        if ms.get("current_price"):
            price_str = str(ms["current_price"])
            if price_str not in script and str(round(ms["current_price"], 2)) not in script:
                issues.append(f"股价数据 ({price_str}) 未在口播稿中体现")
        
        # 验证涨跌幅
        if ms.get("period_return_pct"):
            return_str = str(ms["period_return_pct"])
            if return_str not in script:
                issues.append(f"涨跌幅数据 ({return_str}%) 未在口播稿中体现")
    
    # 检测绝对化表述 (需要谨慎)
    absolute_statements = re.findall(r'(一定 | 肯定 | 绝对 | 100%|必然)', script)
    if len(absolute_statements) > 3:
        issues.append(f"包含过多绝对化表述 ({len(absolute_statements)}处)")
    
    # 检测矛盾表述
    if re.search(r'涨.*跌', script) or re.search(r'好.*坏', script):
        issues.append("可能存在矛盾表述，需人工审核")
    
    accuracy_score = max(0, 1.0 - len(issues) * 0.15)
    
    return {
        "score": round(accuracy_score, 4),
        "issues": issues,
        "data_points_found": len(number_patterns),
        "details": f"发现 {len(number_patterns)} 个数据点，{len(issues)} 个潜在问题"
    }


def evaluate_fluency(script: str) -> Dict[str, Any]:
    """使用 LLM 评估流畅度"""
    prompt = f"""
请评估以下口播稿的流畅度，打分 0-1:

评分标准:
- 1 分：非常流畅，像真人在说话，节奏感强
- 0.7 分：比较流畅，少量书面语
- 0.5 分：一般，有明显书面语痕迹
- 0.3 分：较差，读起来像文章
- 0 分：非常生硬，无法朗读

口播稿:
{script[:3000]}

只需返回 JSON:
{{
  "score": 0.85,
  "comments": ["优点 1", "优点 2", "改进建议"]
}}
"""
    
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=500,
        )
        
        content = response.choices[0].message.content
        # 提取 JSON
        json_match = re.search(r'\{[^}]+\}', content, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            return {
                "score": round(float(result.get("score", 0.5)), 4),
                "comments": result.get("comments", []),
                "details": f"LLM 流畅度评分：{result.get('score', 0.5):.2f}"
            }
    except Exception as e:
        print(f"⚠️ 流畅度评估失败：{e}")
    
    return {"score": 0.5, "comments": ["评估失败"], "details": "LLM 评估失败，使用默认分"}


def evaluate_information_density(script: str) -> Dict[str, Any]:
    """评估信息密度"""
    total_chars = len(script)
    
    # 计算有效信息 (去除语气词、重复、废话)
    filler_patterns = [
        r'(这个 | 那个 | 然后 | 就是 | 其实 | 基本上 | 相对来说)',
        r'(我跟大家说 | 我跟你说 | 说白了 | 记住这句话)',
        r'[\s\n]+',
    ]
    
    filler_count = 0
    for pattern in filler_patterns:
        filler_count += len(re.findall(pattern, script))
    
    # 有效信息字数
    effective_chars = total_chars - filler_count
    
    # 信息密度 = 有效信息 / 总字数
    density = effective_chars / max(1, total_chars)
    
    # 理想密度范围：0.6-0.85 (太高质量信息太多不适合口播，太低废话太多)
    if 0.6 <= density <= 0.85:
        density_score = 1.0
    elif density < 0.6:
        density_score = density / 0.6
    else:
        density_score = 1.0 - (density - 0.85) / 0.15
    
    return {
        "score": round(density_score, 4),
        "density": round(density, 4),
        "total_chars": total_chars,
        "effective_chars": effective_chars,
        "filler_ratio": round(1 - density, 4),
        "details": f"信息密度：{density:.2%} (理想 60%-85%)"
    }


def generate_quality_report(script: str, external_data: Optional[Dict] = None, save_path: Optional[Path] = None) -> Dict[str, Any]:
    """生成完整的质量评估报告"""
    print("🔍 开始质量评估...")
    
    style_samples = load_style_samples()
    
    # 四个维度评估
    style_result = evaluate_style_match(script, style_samples)
    print(f"   ✓ 风格匹配度：{style_result['score']:.2f}")
    
    accuracy_result = evaluate_factual_accuracy(script, external_data)
    print(f"   ✓ 事实准确性：{accuracy_result['score']:.2f}")
    
    fluency_result = evaluate_fluency(script)
    print(f"   ✓ 流畅度：{fluency_result['score']:.2f}")
    
    density_result = evaluate_information_density(script)
    print(f"   ✓ 信息密度：{density_result['score']:.2f}")
    
    # 综合得分 (加权平均)
    weights = {
        "style": 0.35,
        "accuracy": 0.25,
        "fluency": 0.25,
        "density": 0.15,
    }
    
    overall_score = (
        style_result["score"] * weights["style"] +
        accuracy_result["score"] * weights["accuracy"] +
        fluency_result["score"] * weights["fluency"] +
        density_result["score"] * weights["density"]
    )
    
    # 等级评定
    if overall_score >= 0.85:
        grade = "S"
    elif overall_score >= 0.75:
        grade = "A"
    elif overall_score >= 0.65:
        grade = "B"
    elif overall_score >= 0.55:
        grade = "C"
    else:
        grade = "D"
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "overall_score": round(overall_score, 4),
        "grade": grade,
        "dimensions": {
            "style_match": style_result,
            "factual_accuracy": accuracy_result,
            "fluency": fluency_result,
            "information_density": density_result,
        },
        "weights": weights,
        "recommendations": []
    }
    
    # 生成改进建议
    if style_result["score"] < 0.7:
        report["recommendations"].append("风格匹配度较低，建议增加口语化表达和陈小全特色语气词")
    if accuracy_result["score"] < 0.7:
        report["recommendations"].append(f"发现 {len(accuracy_result['issues'])} 个事实准确性问题，建议核实")
    if fluency_result["score"] < 0.7:
        report["recommendations"].append("流畅度不足，建议调整句式，减少书面语")
    if density_result["score"] < 0.7:
        report["recommendations"].append(f"信息密度偏低 ({density_result['density']:.2%}), 建议精简废话")
    
    # 保存报告
    if save_path:
        # 使用日期组织的目录
        save_path = QUALITY_REPORTS_DIR / save_path.name
        save_path.parent.mkdir(parents=True, exist_ok=True)
        save_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"   📄 报告已保存：{save_path.relative_to(OUTPUT_ROOT)}")
    
    return report


def main():
    """测试质量评估系统"""
    if len(sys.argv) < 2:
        print("用法：python3 scripts/quality_evaluator.py <口播稿文件>")
        print("示例：python3 scripts/quality_evaluator.py outputs/podcasts/小米汽车_口播稿.txt")
        sys.exit(1)
    
    script_path = Path(sys.argv[1])
    if not script_path.exists():
        print(f"❌ 文件不存在：{script_path}")
        sys.exit(1)
    
    script = script_path.read_text(encoding="utf-8")
    
    # 尝试加载对应的外部数据
    external_data = None
    data_path = script_path.parent / f"{script_path.stem}_data.json"
    if data_path.exists():
        external_data = json.loads(data_path.read_text(encoding="utf-8"))
    
    # 生成报告
    report_path = script_path.parent / f"{script_path.stem}_quality_report.json"
    report = generate_quality_report(script, external_data, save_path=report_path)
    
    print(f"\n{'='*50}")
    print(f"📊 质量评估完成")
    print(f"   综合得分：{report['overall_score']:.2f}")
    print(f"   等级：{report['grade']}")
    print(f"   建议：{', '.join(report['recommendations']) if report['recommendations'] else '无需改进'}")
    print(f"{'='*50}")


if __name__ == "__main__":
    main()
