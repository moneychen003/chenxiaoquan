#!/usr/bin/env python3
"""
反向生成系统：从口播稿到深度文章

功能:
口播稿 → 扩展为深度文章
自动添加:
  - 小标题
  - 数据表格
  - 引用来源
  - 延伸阅读

输出：公众号文章/知乎回答/雪球帖子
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

from kb_config import OUTPUT_ROOT, DATE_DIR, ARTICLES_DIR

from common import setup_env
setup_env()

# 加载.env 文件
load_dotenv(OUTPUT_ROOT.parent.parent / ".env")

# API 配置
API_KEY = os.getenv("API_KEY") or os.getenv("KIMI_API_KEY") or os.getenv("DEEPSEEK_API_KEY")
BASE_URL = os.getenv("BASE_URL") or os.getenv("KIMI_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL")
MODEL = os.getenv("MODEL") or os.getenv("KIMI_MODEL") or os.getenv("DEEPSEEK_MODEL") or "gpt-4o"

client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=180.0)


def expand_to_article(
    script: str,
    company: str,
    platform: str = "wechat",
    external_data: Optional[Dict] = None,
) -> Dict[str, Any]:
    """
    将口播稿扩展为深度文章
    
    Args:
        script: 口播稿原文
        company: 公司名称
        platform: 目标平台 (wechat/zhihu/xueqiu)
        external_data: 外部数据 (用于添加数据表格)
    
    Returns:
        文章内容和结构
    """
    
    # 平台风格配置
    platform_styles = {
        "wechat": {
            "name": "微信公众号",
            "format": "markdown",
            "style": "正式但不失亲和，适合深度阅读",
            "features": ["小标题", "加粗重点", "数据表格", "引用块", "结尾引导关注"],
        },
        "zhihu": {
            "name": "知乎回答",
            "format": "markdown",
            "style": "专业严谨，引经据典，逻辑清晰",
            "features": ["问题重述", "分点论述", "数据来源", "参考文献", "延伸阅读"],
        },
        "xueqiu": {
            "name": "雪球帖子",
            "format": "markdown",
            "style": "投资者视角，注重实操，数据驱动",
            "features": ["核心观点", "财务数据", "估值分析", "操作建议", "风险提示"],
        },
    }
    
    platform_info = platform_styles.get(platform, platform_styles["wechat"])
    
    # 构建 prompt
    prompt = f"""
请将以下口播稿扩展为一篇深度文章，发布到{platform_info['name']}。

【平台特点】
- 风格：{platform_info['style']}
- 必需元素：{', '.join(platform_info['features'])}

【口播稿原文】
{script}

{f'''
【参考数据】
{json.dumps(external_data, ensure_ascii=False, indent=2)[:2000]}
''' if external_data else ''}

【文章要求】
1. 结构完整：
   - 吸引人的标题 (3-5 个备选)
   - 导语/摘要 (100-200 字)
   - 正文 (分 3-5 个小节，每节有小标题)
   - 数据表格 (如有财务数据)
   - 总结/建议
   - 延伸阅读/参考文献

2. 内容扩展:
   - 将口语化表达转为书面语
   - 补充背景信息和数据
   - 添加案例和引用
   - 深化分析和论证

3. 格式要求:
   - 使用 Markdown 格式
   - 小标题用 ## 标记
   - 重点内容加粗
   - 数据用表格呈现
   - 引用用 > 标记

4. 字数：{2000 if platform == "wechat" else 1500 if platform == "zhihu" else 1800}字左右

请直接输出完整文章，按以下 JSON 格式:
{{
  "titles": ["标题 1", "标题 2", "标题 3"],
  "abstract": "摘要内容",
  "content": "完整文章内容 (Markdown 格式)",
  "sections": ["小节 1 标题", "小节 2 标题", ...],
  "data_tables": ["表格 1 的 Markdown", ...],
  "references": ["参考来源 1", "参考来源 2", ...],
  "word_count": 2000
}}
"""
    
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.5,
            max_tokens=4000,
        )
        
        content = response.choices[0].message.content
        
        # 提取 JSON
        import re
        json_match = re.search(r'\{[\s\S]*\}', content)
        if json_match:
            result = json.loads(json_match.group())
            return result
        else:
            # 返回原始内容
            return {
                "titles": [f"{company}深度分析"],
                "abstract": "",
                "content": content,
                "sections": [],
                "data_tables": [],
                "references": [],
                "word_count": len(content),
            }
            
    except Exception as e:
        print(f"❌ 生成失败：{e}")
        return {
            "titles": [f"{company}深度分析"],
            "abstract": "",
            "content": f"【文章生成失败】{str(e)}",
            "sections": [],
            "data_tables": [],
            "references": [],
            "word_count": 0,
        }


def format_for_platform(article: Dict[str, Any], platform: str) -> str:
    """为不同平台格式化文章"""
    
    if platform == "wechat":
        # 微信公众号格式
        formatted = f"""# {article['titles'][0]}

> {article['abstract']}

---

{article['content']}

---

**延伸阅读:**
{chr(10).join([f"- {ref}" for ref in article.get('references', [])])}

---

*如果觉得文章有帮助，欢迎分享到朋友圈/公众号*
"""
    
    elif platform == "zhihu":
        # 知乎格式
        formatted = f"""# {article['titles'][0]}

{article['abstract']}

---

{article['content']}

---

**参考文献:**
{chr(10).join([f"1. {ref}" for ref in article.get('references', [])])}

---

*以上是我的分析，欢迎讨论。*
"""
    
    elif platform == "xueqiu":
        # 雪球格式
        formatted = f"""# {article['titles'][0]}

{article['abstract']}

---

{article['content']}

---

**风险提示:** 本文仅供参考，不构成投资建议。股市有风险，投资需谨慎。

---

*关注我看更多深度分析*
"""
    
    else:
        formatted = article['content']
    
    return formatted


def save_article(
    article: Dict[str, Any],
    company: str,
    platform: str,
    output_dir: Optional[Path] = None,
) -> List[Path]:
    """保存文章"""
    
    # 使用日期组织的目录
    output_dir = output_dir or ARTICLES_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    saved_files = []
    
    # 1. 保存完整 JSON
    json_file = output_dir / f"{company}_{platform}_文章_{timestamp}.json"
    json_file.write_text(json.dumps(article, ensure_ascii=False, indent=2), encoding="utf-8")
    saved_files.append(json_file)
    
    # 2. 保存格式化版本
    formatted = format_for_platform(article, platform)
    md_file = output_dir / f"{company}_{platform}_文章_{timestamp}.md"
    md_file.write_text(formatted, encoding="utf-8")
    saved_files.append(md_file)
    
    # 3. 保存纯文本版本
    txt_file = output_dir / f"{company}_{platform}_文章_{timestamp}.txt"
    txt_file.write_text(article['content'], encoding="utf-8")
    saved_files.append(txt_file)
    
    # 4. 保存标题列表
    titles_file = output_dir / f"{company}_标题建议_{timestamp}.txt"
    titles_file.write_text(
        "标题建议:\n\n" + "\n\n".join([f"{i+1}. {t}" for i, t in enumerate(article['titles'])]),
        encoding="utf-8",
    )
    saved_files.append(titles_file)
    
    # 打印相对路径
    print(f"\n📄 已保存 {len(saved_files)} 个文件:")
    for f in saved_files:
        print(f"   - {f.relative_to(OUTPUT_ROOT)}")
    
    return saved_files


def main():
    """命令行入口"""
    if len(sys.argv) < 3:
        print("用法：python3 scripts/article_generator.py <口播稿文件> <平台>")
        print("平台选项：wechat(默认), zhihu, xueqiu")
        print("示例:")
        print("  python3 scripts/article_generator.py outputs/podcasts/小米汽车_口播稿.txt wechat")
        print("  python3 scripts/article_generator.py outputs/podcasts/茅台_口播稿.txt zhihu")
        sys.exit(1)
    
    script_path = Path(sys.argv[1])
    platform = sys.argv[2] if len(sys.argv) > 2 else "wechat"
    
    if not script_path.exists():
        print(f"❌ 文件不存在：{script_path}")
        sys.exit(1)
    
    # 读取口播稿
    script = script_path.read_text(encoding="utf-8")
    company = script_path.stem.split("_")[0]
    
    # 尝试加载外部数据
    external_data = None
    data_path = script_path.parent / f"{script_path.stem}_data.json"
    if data_path.exists():
        external_data = json.loads(data_path.read_text(encoding="utf-8"))
    
    print(f"📝 开始生成{platform}文章...")
    print(f"   公司：{company}")
    print(f"   口播稿：{len(script)}字")
    
    # 生成文章
    article = expand_to_article(script, company, platform, external_data)
    
    print(f"\n✅ 文章生成完成")
    print(f"   标题：{article['titles'][0]}")
    print(f"   字数：{article['word_count']}")
    print(f"   小节：{len(article['sections'])}个")
    print(f"   表格：{len(article['data_tables'])}个")
    print(f"   参考：{len(article['references'])}个")
    
    # 保存
    saved_files = save_article(article, company, platform)
    print(f"\n📄 已保存 {len(saved_files)} 个文件:")
    for f in saved_files:
        print(f"   - {f.name}")
    
    # 打印标题建议
    print(f"\n💡 标题建议:")
    for i, title in enumerate(article['titles'][:5], 1):
        print(f"   {i}. {title}")


if __name__ == "__main__":
    main()
