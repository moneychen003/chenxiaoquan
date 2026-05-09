#!/usr/bin/env python3
"""
更新公司档案 - 记录生成历史

用法:
    python3 scripts/update_company_profile.py "拼多多" --theme "电商"
"""

import os
import sys
import yaml
from pathlib import Path
from datetime import datetime


sys.path.insert(0, str(Path(__file__).parent))
from kb_config import COMPANY_PROFILES_DIR

from common import setup_env
setup_env()

COMPANY_PROFILES_DIR.mkdir(parents=True, exist_ok=True)


def load_profile(company_name: str):
    """加载公司档案，如果不存在则创建"""
    # 尝试通过别名查找现有档案
    for prof_file in COMPANY_PROFILES_DIR.glob("*.yaml"):
        try:
            data = yaml.safe_load(prof_file.read_text(encoding="utf-8")) or {}
            aliases = [str(a).lower() for a in data.get("aliases", [])]
            official = str(data.get("name", "")).lower()
            all_names = [official] + aliases
            
            if company_name.lower() in all_names or any(name in company_name.lower() for name in all_names):
                print(f"   📁 找到现有档案：{prof_file.name}")
                return data, prof_file
        except Exception:
            continue
    
    # 创建新档案
    print(f"   📝 创建新档案：{company_name}")
    return {
        "name": company_name,
        "aliases": [company_name],
        "sector": "",
        "generation_history": [],
    }, None


def update_profile(data: dict, prof_file: Path, theme: str = None):
    """更新公司档案"""
    # 更新生成历史
    history = data.get("generation_history", [])
    new_entry = {
        "date": datetime.now().isoformat(),
        "theme": theme or "通用",
        "status": "completed",
    }
    history.append(new_entry)
    
    # 只保留最近 10 次记录
    data["generation_history"] = history[-10:]
    
    # 保存
    if prof_file:
        output_path = prof_file
    else:
        safe_name = data["name"].replace("/", "_").replace("\\", "_")
        output_path = COMPANY_PROFILES_DIR / f"{safe_name}.yaml"
    
    with open(output_path, 'w', encoding='utf-8') as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False)
    
    print(f"   ✅ 档案已更新：{output_path.name}")
    print(f"   📊 生成次数：{len(history)}")
    if history:
        print(f"   📅 最近生成：{history[-1]['date'][:10]} ({history[-1]['theme']})")
    
    return output_path


def main():
    if len(sys.argv) < 2:
        print("用法：python3 scripts/update_company_profile.py <公司名> [--theme <主题>]")
        sys.exit(1)
    
    company = sys.argv[1]
    theme = None
    if "--theme" in sys.argv:
        idx = sys.argv.index("--theme")
        if idx + 1 < len(sys.argv):
            theme = sys.argv[idx + 1]
    
    print(f"📝 更新公司档案：{company}")
    if theme:
        print(f"   主题：{theme}")
    
    data, prof_file = load_profile(company)
    update_profile(data, prof_file, theme)


if __name__ == "__main__":
    main()
