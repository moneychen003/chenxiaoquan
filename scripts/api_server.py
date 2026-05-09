#!/usr/bin/env python3
"""
AI 陈小全 - Web API 服务

启动:
    cd ~/projects/chenxiaoquan
    python3 scripts/api_server.py

接口:
    POST /api/compile   - 编译外部数据
    POST /api/generate  - 生成口播稿（自动补数据）
    GET  /health        - 健康检查
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime, timedelta


sys.path.insert(0, str(Path(__file__).parent))
from fastapi import FastAPI
from pydantic import BaseModel

from compile_topic import compile_topic, find_company_profile
from generate import retrieve_context, build_prompt, call_api, load_external_data, OUTPUT_DIR
import uvicorn

from common import setup_env
setup_env()

app = FastAPI(title="AI 陈小全 API", version="1.0.0")


class CompileRequest(BaseModel):
    company: str
    lookback: int = 180
    max_news: int = 10


class GenerateRequest(BaseModel):
    company: str
    theme: str | None = None
    auto_compile: bool = True
    max_news: int = 10


@app.get("/health")
def health():
    return {"status": "ok", "time": datetime.now().isoformat()}


@app.post("/api/compile")
def api_compile(req: CompileRequest):
    try:
        t0 = time.time()
        compiled, output_path = compile_topic(
            company_name=req.company,
            lookback_days=req.lookback,
            max_news=req.max_news,
        )
        return {
            "success": True,
            "company": compiled["theme"],
            "output_path": str(output_path),
            "elapsed_sec": round(time.time() - t0, 2),
            "market_summary": compiled.get("market_summary", {}),
            "news_count": len(compiled.get("news_highlights", [])),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/api/generate")
def api_generate(req: GenerateRequest):
    t0 = time.time()
    company = req.company
    theme = req.theme

    # 可选: 自动编译
    if req.auto_compile:
        external_data = load_external_data(company)
        if not external_data:
            try:
                print(f"[api] 未找到 {company} 的 compiled 数据，自动触发编译...")
                compile_topic(company_name=company, lookback_days=180, max_news=req.max_news)
            except Exception as e:
                print(f"[api] 自动编译失败: {e}")

    external_data = load_external_data(company)
    ctx = retrieve_context(company, theme)
    prompt = build_prompt(ctx, external_data=external_data)

    # 调用 API 生成
    result = call_api(prompt)
    if not result:
        return {"success": False, "error": "API 生成失败"}

    # 保存文件
    safe_name = __import__("re").sub(r'[\\/:*?"<>|]', "_", company)
    output_file = OUTPUT_DIR / f"{safe_name}_口播稿.txt"
    output_file.write_text(result, encoding="utf-8")

    return {
        "success": True,
        "company": company,
        "theme": ctx.get("theme"),
        "podcast": result,
        "word_count": len(result),
        "output_file": str(output_file),
        "has_external_data": external_data is not None,
        "elapsed_sec": round(time.time() - t0, 2),
    }


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8321)
