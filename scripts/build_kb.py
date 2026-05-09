#!/usr/bin/env python3
"""
从 AI 标注文件构建陈小全风格知识库

用法:
    cd ~/projects/chenxiaoquan
    python3 scripts/build_kb.py

说明:
    读取 docx_articles_annotated/ 和 transcripts/annotated/ 下的 .md 文件，
    提取结构化模块，分类写入 knowledge_base/ 的各个 JSON 银行中。
"""

import os
import sys
import re
import json
from pathlib import Path
from collections import defaultdict

from common import setup_env
setup_env()

from kb_config import (
    ANNOTATED_DIR, YT_ANNOTATED_DIR, KB_ROOT,
    STYLE_BANK, FRAMEWORK_BANK, CASE_BANK, QUOTE_BANK, COMPANY_INDEX, VECTOR_STORE
)

# ---------- 正则提取器 ----------
SECTION_RE = re.compile(
    r"\*\*\[(.+?)\]\*\*\s*\n(.+?)(?=\n\*\*\[|\Z)",
    re.DOTALL
)


def extract_sections(text):
    """从标注 Markdown 中提取各个板块"""
    sections = {}
    for match in SECTION_RE.finditer(text):
        key = match.group(1).strip()
        val = match.group(2).strip()
        sections[key] = val
    return sections


def parse_title(text):
    """提取视频/文章标题"""
    m = re.search(r"## \[(.+?)\]", text)
    if m:
        return m.group(1).strip()
    m = re.search(r"## (.+)", text)
    if m:
        return m.group(1).strip()
    return "未知标题"


def clean_quotes(text):
    """清理引号、多余的星号等"""
    return text.replace('"', '').replace("'", "").strip()


def discover_companies(text):
    """简单的公司名称发现: A股/港股/美股常见后缀 + 大写英文"""
    # 匹配：茅台、比亚迪、特斯拉、Apple、腾讯控股 等
    patterns = [
        r"[\u4e00-\u9fa5]{2,10}(?:集团|股份|控股|科技|汽车|银行|证券|保险|能源|地产|酒业|食品|医药)",
        r"[A-Z][a-zA-Z0-9\s]{1,20}(?: Inc\.?| Corp\.?| Ltd\.?| Group| Motors| Energy| Bank)?",
    ]
    found = set()
    for pat in patterns:
        for m in re.finditer(pat, text):
            found.add(m.group().strip())
    return list(found)


def extract_frameworks(text):
    """从分析框架板块提取框架关键词"""
    frameworks = []
    keywords = ["护城河", "估值", "现金流", "管理层", "商业模式", "宏观", "竞争格局",
                "ROE", "PE", "PB", "毛利率", "净利率", "负债率", "成长性", "股息",
                "品牌力", "渠道", "产品力", "研发", "市场份额", "周期性"]
    lower = text.lower()
    for kw in keywords:
        if kw in lower:
            frameworks.append(kw)
    return frameworks


def split_bullets(text):
    """把 bullet list 或换行文本拆成独立条目"""
    items = []
    for line in text.splitlines():
        line = re.sub(r"^[-*•・]\s*", "", line).strip()
        if len(line) > 5:
            items.append(line)
    return items


def split_numbered(text):
    """把数字编号列表拆成独立条目"""
    items = []
    for line in text.splitlines():
        line = re.sub(r"^\d+[\.、]\s*", "", line).strip()
        if len(line) > 5:
            items.append(line)
    return items


# ---------- 核心构建逻辑 ----------
def build_kb():
    sources = []
    if ANNOTATED_DIR.exists():
        sources.extend(sorted(ANNOTATED_DIR.glob("*.md")))
    if YT_ANNOTATED_DIR.exists():
        sources.extend(sorted(YT_ANNOTATED_DIR.glob("*.md")))

    if not sources:
        print("❌ 未找到标注文件，请确认标注已完成")
        sys.exit(1)

    print(f"📚 发现 {len(sources)} 个标注文件，开始构建知识库...")

    # 内存中的银行
    style_bank = {
        "开场白": [],
        "口头禅": [],
        "强调句式": [],
        "情绪模板": [],
        "风格表达": [],  # 直接摘录的口语段落
    }
    framework_bank = defaultdict(list)
    case_bank = defaultdict(list)
    quote_bank = []
    company_index = defaultdict(list)

    processed = 0

    for src in sources:
        text = src.read_text(encoding="utf-8")
        sections = extract_sections(text)
        title = parse_title(text)
        file_id = src.stem

        # 1. 主题 / 行业
        theme = "通用"
        theme_text = sections.get("主题", "")
        if "白酒" in theme_text:
            theme = "白酒"
        elif "新能源" in theme_text or "汽车" in theme_text or "电动车" in theme_text:
            theme = "新能源"
        elif "医药" in theme_text or "医疗" in theme_text:
            theme = "医药"
        elif "科技" in theme_text or "互联网" in theme_text or "AI" in theme_text:
            theme = "科技"
        elif "银行" in theme_text or "金融" in theme_text or "保险" in theme_text:
            theme = "金融"
        elif "消费" in theme_text or "零售" in theme_text:
            theme = "消费"

        # 2. 核心观点
        if "核心观点" in sections:
            case_bank[theme].append({
                "file_id": file_id,
                "title": title,
                "type": "核心观点",
                "content": sections["核心观点"]
            })

        # 3. 分析框架
        if "分析框架" in sections:
            frameworks = extract_frameworks(sections["分析框架"])
            for fw in frameworks:
                framework_bank[fw].append({
                    "file_id": file_id,
                    "title": title,
                    "content": sections["分析框架"]
                })

        # 4. 风格表达（最重要）
        if "风格表达" in sections:
            expressions = split_bullets(sections["风格表达"])
            for expr in expressions:
                if len(expr) > 20:
                    style_bank["风格表达"].append({
                        "file_id": file_id,
                        "title": title,
                        "content": expr
                    })

        # 5. 金句 / 口头禅
        if "金句/口头禅" in sections:
            quotes = split_bullets(sections["金句/口头禅"])
            for q in quotes:
                if len(q) > 5:
                    quote_bank.append({
                        "file_id": file_id,
                        "title": title,
                        "content": q
                    })

        # 6. 案例类比
        if "案例类比" in sections:
            case_bank[theme].append({
                "file_id": file_id,
                "title": title,
                "type": "案例类比",
                "content": sections["案例类比"]
            })

        # 7. 情绪/语气
        if "情绪/语气" in sections:
            mood = sections["情绪/语气"]
            for m in ["笃定", "谨慎", "乐观", "警示", "嘲讽", "鼓励"]:
                if m in mood:
                    style_bank["情绪模板"].append({
                        "file_id": file_id,
                        "title": title,
                        "mood": m,
                        "description": mood
                    })

        # 8. 公司索引
        full_text = " ".join(sections.values())
        companies = discover_companies(full_text)
        for comp in companies:
            company_index[comp].append({
                "file_id": file_id,
                "title": title,
                "theme": theme
            })

        processed += 1
        if processed % 50 == 0:
            print(f"  → 已处理 {processed}/{len(sources)}")

    # ---------- 保存到 disk ----------
    print("\n💾 正在保存知识库...")

    (STYLE_BANK / "style_bank.json").write_text(
        json.dumps(style_bank, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (FRAMEWORK_BANK / "framework_bank.json").write_text(
        json.dumps(dict(framework_bank), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (QUOTE_BANK / "quote_bank.json").write_text(
        json.dumps(quote_bank, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (COMPANY_INDEX / "company_index.json").write_text(
        json.dumps(dict(company_index), ensure_ascii=False, indent=2), encoding="utf-8"
    )

    for theme, items in case_bank.items():
        safe_theme = re.sub(r'[\\/:*?"<>|]', "_", theme)
        (CASE_BANK / f"{safe_theme}.json").write_text(
            json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    # 统计
    print(f"\n✅ 知识库构建完成!")
    print(f"   处理文件: {processed}")
    print(f"   风格表达: {len(style_bank['风格表达'])}")
    print(f"   情绪模板: {len(style_bank['情绪模板'])}")
    print(f"   分析框架: {len(framework_bank)} 类")
    print(f"   金句/口头禅: {len(quote_bank)}")
    print(f"   案例主题: {len(case_bank)} 个")
    print(f"   发现公司: {len(company_index)} 家")
    print(f"\n   输出目录: {KB_ROOT}")


if __name__ == "__main__":
    build_kb()
