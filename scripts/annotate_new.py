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
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

from common import setup_env
setup_env()

# 清理 CoPaw 环境变量污染


# 尝试加载 openai 库
try:
    from dotenv import load_dotenv
    from openai import OpenAI
except ImportError:
    print("❌ 缺少 openai/python-dotenv 库，正在安装...")
    ret = os.system(f"{sys.executable} -m pip install openai python-dotenv -q")
    if ret != 0:
        ret = os.system("/Applications/CoPaw.app/Contents/Resources/env/bin/python3 -m pip install openai python-dotenv -q")
    from dotenv import load_dotenv
    from openai import OpenAI

# 加载环境变量
load_dotenv(Path(__file__).parent.parent / ".env")

# 兼容多种环境变量命名（Kimi / Qwen / DeepSeek / Generic）
API_KEY = os.getenv("API_KEY") or os.getenv("KIMI_API_KEY") or os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY")
BASE_URL = os.getenv("BASE_URL") or os.getenv("KIMI_BASE_URL") or os.getenv("DEEPSEEK_BASE_URL") or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1"
MODEL = os.getenv("MODEL") or os.getenv("KIMI_MODEL") or os.getenv("DEEPSEEK_MODEL") or "gpt-4o"

if not API_KEY:
    print("❌ 错误: 未找到 API_KEY，请检查 .env 文件")
    print("   需要配置: API_KEY, BASE_URL, MODEL")
    sys.exit(1)

# 初始化客户端
client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=120.0, max_retries=1)

# 目录配置
PROJECT_ROOT = Path(__file__).parent.parent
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
