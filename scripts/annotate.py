#!/usr/bin/env python3
"""
陈小全价值投资 - 转录稿风格标注脚本
调用 Qwen API，将原始转录稿拆分为结构化风格模块

用法:
    cd ~/projects/chenxiaoquan
    python3 scripts/annotate.py [input_dir]

环境:
    需要 .env 文件包含 API_KEY, BASE_URL, MODEL
"""

import os
import sys
import re
import time
import json
import sqlite3
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from common import setup_env, get_client, PROJECT_ROOT

setup_env()

client, MODEL = get_client(timeout=120.0, max_retries=1)

# 目录配置
DEFAULT_RAW_DIR = PROJECT_ROOT / "transcripts" / "raw"
DEFAULT_ANNOTATED_DIR = PROJECT_ROOT / "transcripts" / "annotated"
DEFAULT_PROGRESS_FILE = PROJECT_ROOT / "metadata" / "annotated_progress.json"

# 支持命令行参数指定输入目录
if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
    RAW_DIR = Path(sys.argv[1])
    ANNOTATED_DIR = RAW_DIR.parent / (RAW_DIR.name + "_annotated")
    PROGRESS_FILE = PROJECT_ROOT / "metadata" / f"annotated_progress_{RAW_DIR.name}.json"
else:
    RAW_DIR = DEFAULT_RAW_DIR
    ANNOTATED_DIR = DEFAULT_ANNOTATED_DIR
    PROGRESS_FILE = DEFAULT_PROGRESS_FILE

ANNOTATED_DIR.mkdir(parents=True, exist_ok=True)
RAW_DIR.mkdir(parents=True, exist_ok=True)

# 系统 Prompt
SYSTEM_PROMPT = """你是一位专业的语言风格分析助手。你的任务是将投资博主的口播转录稿拆解为结构化的风格模块。

**核心原则：保留原汁原味的口语风格**。不要去口语化、不要改写为书面语。口头禅、语气词、重复强调都是风格的一部分，必须保留。

请对输入的转录稿输出以下标签结构：

```markdown
## [视频标题]

**[主题]**
这段在讲什么公司/行业/投资概念（一句话）

**[核心观点]**
1-2句话概括博主的论断（看涨/看跌/观望/提醒）

**[分析框架]**
- 用了哪些分析维度（如：护城河/估值/现金流/管理层/商业模式/宏观经济等）

**[风格表达]**
直接摘录 2-4 段原汁原味的口语表达，保留所有口头禅和语气词。这是最重要的部分。

**[案例类比]**
博主用了哪些生活中的或其他公司的类比（如有）

**[金句/口头禅]**
列出这段出现的重复说法或让人印象深刻的句子

**[情绪/语气]**
笃定/谨慎/乐观/警示/嘲讽/鼓励 等
```

**注意事项：**
1. 如果转录稿很短或内容很零散，就如实标注，不要硬编
2. 风格表达部分必须直接引用原文，不要润色
3. 用 Markdown 格式输出
"""


def get_raw_files():
    """获取所有原始转录文件，按文件名排序"""
    if not RAW_DIR.exists():
        return []
    return sorted(RAW_DIR.glob("*.txt"))


def load_progress():
    """加载已处理的文件记录"""
    if PROGRESS_FILE.exists():
        return set(json.loads(PROGRESS_FILE.read_text()))
    return set()


def save_progress(processed):
    """保存处理进度"""
    PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PROGRESS_FILE.write_text(json.dumps(sorted(processed), ensure_ascii=False, indent=2))


def chunk_text(text, max_chars=8000):
    """
    如果转录稿过长，按段落分割成多个 chunk。
    """
    if len(text) <= max_chars:
        return [text]

    chunks = []
    current = ""
    for para in text.split("\n\n"):
        if len(current) + len(para) + 2 > max_chars:
            if current:
                chunks.append(current.strip())
            current = para
        else:
            current += "\n\n" + para if current else para
    if current:
        chunks.append(current.strip())
    return chunks


def _api_call(messages):
    """内部 API 调用函数，用于线程池超时控制"""
    return client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.3,
        max_tokens=4096,
    )


def annotate_with_kimi(text, title="未知视频", max_retries=3):
    """调用 Qwen API 进行风格标注，带 120 秒硬超时 + 重试机制"""
    user_content = "视频标题：{}\n\n转录稿内容:\n\n{}".format(title, text)
    user_content = "视频标题：{}\n\n转录稿内容:\n\n{}".format(title, text)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]

    for attempt in range(max_retries):
        try:
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(_api_call, messages)
                response = future.result(timeout=120)  # 延长到 120 秒
            return response.choices[0].message.content
        except FuturesTimeoutError:
            if attempt < max_retries - 1:
                print(f"  ⚠️ API 调用超时 (120s)，重试 {attempt+1}/{max_retries}: {title}")
                time.sleep(5)  # 重试前等待 5 秒
            else:
                print(f"  ❌ API 调用超时 (120s)，重试 {max_retries} 次后放弃：{title}")
                return None
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"  ⚠️ API 调用失败 ({e})，重试 {attempt+1}/{max_retries}: {title}")
                time.sleep(5)
            else:
                print(f"  ❌ API 调用失败 ({e})，重试 {max_retries} 次后放弃：{title}")
                return None
    
    return None

def save_to_database(video_id, title, txt_file, output_file, content):
    """将标注结果保存到 SQLite 数据库"""
    DB_PATH = PROJECT_ROOT / "metadata" / "annotations.db"
    
    if not DB_PATH.exists():
        return
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 提取结构化数据
    frameworks = re.findall(r'## 🧠 分析框架\n(.*?)(?=##|  $|\Z)', content, re.DOTALL)
    cases = re.findall(r'## 📊 案例拆解\n(.*?)(?=##|  $|\Z)', content, re.DOTALL)
    quotes = re.findall(r'## 💬 金句摘录\n(.*?)(?=##|  $|\Z)', content, re.DOTALL)
    companies = re.findall(r'## 🏢 公司分析\n(.*?)(?=##|  $|\Z)', content, re.DOTALL)
    
    # 插入或更新
    cursor.execute("""
    INSERT OR REPLACE INTO annotations 
    (id, title, transcript_path, annotation_path, content, frameworks, cases, quotes, companies, updated_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
    """, (
        video_id,
        title,
        str(txt_file),
        str(output_file),
        content,
        '\n'.join(frameworks) if frameworks else '',
        '\n'.join(cases) if cases else '',
        '\n'.join(quotes) if quotes else '',
        '\n'.join(companies) if companies else ''
    ))
    
    conn.commit()
    conn.close()

def process_file(txt_file, processed):
    """处理单个转录文件"""
    file_id = txt_file.stem
    output_file = ANNOTATED_DIR / f"{file_id}.md"

    if file_id in processed and output_file.exists():
        print(f"  [跳过] {file_id}")
        return True

    raw_text = txt_file.read_text(encoding="utf-8").strip()
    if not raw_text:
        print(f"  [空文件] {file_id}")
        processed.add(file_id)
        return True

    title = txt_file.stem

    try:
        print(f"  [标注] {file_id} ({len(raw_text)} 字符)")

        chunks = chunk_text(raw_text, max_chars=12000)
        annotated_parts = []

        for idx, chunk in enumerate(chunks):
            if len(chunks) > 1:
                print(f"    → 分块 {idx + 1}/{len(chunks)}")
            result = annotate_with_kimi(chunk, title=title)
            if result is None:
                return False
            annotated_parts.append(result)
            if idx < len(chunks) - 1:
                time.sleep(1)

        full_result = "\n\n---\n\n".join(annotated_parts)
        output_file.write_text(full_result, encoding="utf-8")
        processed.add(file_id)
        save_progress(processed)
        
        # 写入数据库
        try:
            save_to_database(file_id, title, txt_file, output_file, full_result)
        except Exception as db_err:
            print(f"  ⚠️  数据库写入失败：{db_err}")
        
        return True

    except Exception as e:
        print(f"  ❌ [失败] {file_id}: {e}")
        return False


def main():
    raw_files = get_raw_files()
    if not raw_files:
        print(f"⚠️  未找到原始转录文件，请确认目录存在: {RAW_DIR}")
        sys.exit(0)

    processed = load_progress()
    total = len(raw_files)
    remaining = [f for f in raw_files if f.stem not in processed]

    print("========================================")
    print("  陈小全价值投资 - 风格标注")
    print("========================================")
    print(f"  API: {BASE_URL}")
    print(f"  模型: {MODEL}")
    print(f"  总文件: {total}")
    print(f"  已完成: {len(processed)}")
    print(f"  待处理: {len(remaining)}")
    print("========================================\n")

    success = 0
    fail = 0

    for idx, txt_file in enumerate(remaining, start=1):
        try:
            ok = process_file(txt_file, processed)
            if ok:
                success += 1
            else:
                fail += 1
        except Exception as e:
            print(f"  ❌ 主循环异常: {txt_file.stem}, 错误: {e}")
            fail += 1

        if idx % 10 == 0 and idx < len(remaining):
            print(f"\n  → 已处理 {idx}/{len(remaining)}，暂停 3 秒...\n")
            time.sleep(3)

    print("\n========================================")
    print("  风格标注完成!")
    print(f"  成功: {success}")
    print(f"  失败: {fail}")
    print(f"  总计: {len(processed)} / {total}")
    print("========================================")


if __name__ == "__main__":
    main()
