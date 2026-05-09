"""
陈小全项目公共模块 - 环境配置、API 初始化、路径、共享工具

用法:
    from common import setup_env, get_client, PROJECT_ROOT, load_json, sample_items
"""

import os
import sys
import json
import random
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI


# 项目根目录（自动检测，支持 scripts/ 内或根目录运行）
PROJECT_ROOT = Path(__file__).parent.parent


def setup_env():
    """清理环境变量污染 (CoPaw/QwenPaw)"""
    os.environ.pop("PYTHONHOME", None)
    os.environ.pop("PYTHONPATH", None)


def get_client(timeout=180.0, max_retries=3):
    """
    从 .env 创建 OpenAI 兼容客户端

    Returns:
        tuple: (OpenAI client, model_name)
    """
    load_dotenv(PROJECT_ROOT / ".env")

    api_key = (
        os.getenv("API_KEY")
        or os.getenv("KIMI_API_KEY")
        or os.getenv("DEEPSEEK_API_KEY")
        or os.getenv("OPENAI_API_KEY")
    )
    base_url = (
        os.getenv("BASE_URL")
        or os.getenv("KIMI_BASE_URL")
        or os.getenv("DEEPSEEK_BASE_URL")
        or os.getenv("OPENAI_BASE_URL")
        or "https://api.openai.com/v1"
    )
    model = (
        os.getenv("MODEL")
        or os.getenv("KIMI_MODEL")
        or os.getenv("DEEPSEEK_MODEL")
        or "gpt-4o"
    )

    if not api_key:
        print("❌ 错误: 未找到 API_KEY，请检查 .env 文件")
        sys.exit(1)

    client = OpenAI(api_key=api_key, base_url=base_url, timeout=timeout, max_retries=max_retries)
    return client, model


def load_json(path):
    """安全加载 JSON 文件，文件不存在时返回 {}"""
    path = Path(path)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def sample_items(items, n=3):
    """随机采样 n 条，不超过列表长度"""
    if not items:
        return []
    if len(items) <= n:
        return items
    return random.sample(items, n)


def ensure_dir(path):
    """确保目录存在"""
    Path(path).mkdir(parents=True, exist_ok=True)
    return Path(path)
