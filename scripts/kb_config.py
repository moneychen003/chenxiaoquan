"""
陈小全风格知识库 - 配置与路径 (v2.0 更新版)
"""

from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).parent.parent

# 输入目录
ANNOTATED_DIR = PROJECT_ROOT / "docx_articles_annotated"
YT_ANNOTATED_DIR = PROJECT_ROOT / "transcripts" / "annotated"

# 知识库目录
KB_ROOT = PROJECT_ROOT / "knowledge_base"
STYLE_BANK = KB_ROOT / "style_bank"
FRAMEWORK_BANK = KB_ROOT / "framework_bank"
CASE_BANK = KB_ROOT / "case_bank"
QUOTE_BANK = KB_ROOT / "quote_bank"
COMPANY_INDEX = KB_ROOT / "company_index"
VECTOR_STORE = KB_ROOT / "vectors"

# 输出目录 (v2.0 - 按日期组织)
OUTPUT_ROOT = PROJECT_ROOT / "outputs"
OUTPUT_DIR = OUTPUT_ROOT  # 兼容旧版导入
PODCASTS_DIR = OUTPUT_ROOT / "podcasts"

# 按日期组织的输出目录
TODAY = datetime.now()
DATE_STR = TODAY.strftime("%Y%m%d")
DATE_DIR = OUTPUT_ROOT / "outputs_by_date" / f"{DATE_STR}"

# 不同功能的输出子目录
ARTICLES_DIR = DATE_DIR / "articles"
STYLE_COMPARISON_DIR = DATE_DIR / "style_comparison"
STYLE_TRANSFER_DIR = DATE_DIR / "style_transfer"
KNOWLEDGE_GRAPH_DIR = DATE_DIR / "knowledge_graph"
QUALITY_REPORTS_DIR = DATE_DIR / "quality_reports"

# 外部数据目录
EXTERNAL_DATA_ROOT = PROJECT_ROOT / "external_data"
COMPILED_DIR = EXTERNAL_DATA_ROOT / "compiled"
COMPANY_PROFILES_DIR = EXTERNAL_DATA_ROOT / "company_profiles"

# 确保所有目录存在
for d in [
    STYLE_BANK, FRAMEWORK_BANK, CASE_BANK, QUOTE_BANK, 
    COMPANY_INDEX, VECTOR_STORE, PODCASTS_DIR, DATE_DIR,
    ARTICLES_DIR, STYLE_COMPARISON_DIR, STYLE_TRANSFER_DIR,
    KNOWLEDGE_GRAPH_DIR, QUALITY_REPORTS_DIR,
    COMPILED_DIR, COMPANY_PROFILES_DIR
]:
    d.mkdir(parents=True, exist_ok=True)

# 知识库版本
KB_VERSION = "2.0.0"

# 辅助函数
def get_today_output_dir():
    """获取今日输出目录"""
    return DATE_DIR

def get_output_subdir(subdir_name: str):
    """获取指定子目录"""
    base = DATE_DIR
    subdir = base / subdir_name
    subdir.mkdir(parents=True, exist_ok=True)
    return subdir
