#!/usr/bin/env python3
"""
初始化标注数据库 (SQLite)
存储陈小全价值投资转录稿的结构化标注数据
"""

import sqlite3
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).parent.parent
DB_PATH = PROJECT_ROOT / "metadata" / "annotations.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 创建标注表
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS annotations (
        id TEXT PRIMARY KEY,
        title TEXT,
        upload_date TEXT,
        transcript_path TEXT,
        annotation_path TEXT,
        content TEXT,
        frameworks TEXT,
        cases TEXT,
        quotes TEXT,
        companies TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # 创建风格库表
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS style_bank (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        annotation_id TEXT,
        category TEXT,  -- framework/case/quote/company
        content TEXT,
        source_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (annotation_id) REFERENCES annotations(id)
    )
    """)
    
    # 创建索引
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_annotations_title ON annotations(title)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_style_category ON style_bank(category)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_style_annotation ON style_bank(annotation_id)")
    
    conn.commit()
    conn.close()
    print(f"✅ 数据库初始化完成：{DB_PATH}")

if __name__ == "__main__":
    init_db()
