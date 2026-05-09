#!/usr/bin/env python3
"""
创建陈小全知识库 SQLite 数据库
"""
import sqlite3
from pathlib import Path

DB_PATH = Path("~/projects/chenxiaoquan/chenxiaoquan.db")

# 删除旧库（如果需要重置）
if DB_PATH.exists():
    DB_PATH.unlink()
    print(f"🗑️  已删除旧数据库：{DB_PATH}")

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# 视频/转录基本信息表
cursor.execute("""
CREATE TABLE videos (
    video_id TEXT PRIMARY KEY,
    title TEXT,
    raw_text TEXT,
    word_count INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

# 结构化标注模块表
cursor.execute("""
CREATE TABLE annotations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT REFERENCES videos(video_id),
    module_type TEXT,
    style_expression TEXT,
    technique_tag TEXT,
    emotion_tag TEXT,
    narrative_tag TEXT,
    usage_scenario TEXT,
    function_tag TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

# 进度追踪表
cursor.execute("""
CREATE TABLE progress (
    video_id TEXT PRIMARY KEY,
    status TEXT,
    annotated_at TIMESTAMP,
    imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

# 创建索引加速查询
cursor.execute("CREATE INDEX idx_annotations_video ON annotations(video_id)")
cursor.execute("CREATE INDEX idx_annotations_module ON annotations(module_type)")
cursor.execute("CREATE INDEX idx_annotations_emotion ON annotations(emotion_tag)")

conn.commit()
conn.close()

print(f"✅ 数据库创建完成：{DB_PATH}")
print("📊 表结构:")
print("  - videos: 视频/转录基本信息")
print("  - annotations: 结构化标注模块")
print("  - progress: 进度追踪")
