# 架构

## 数据流

```
┌─────────────┐
│  公开音视频  │  YouTube / 抖音
└──────┬──────┘
       │ yt-dlp / scripts/download_*.sh
       ▼
┌─────────────┐
│  downloads/ │  *.mp3 (192K)  ← .gitignore
└──────┬──────┘
       │ faster-whisper / scripts/transcribe_fast.py
       ▼
┌─────────────────────┐
│ transcripts/raw/    │  *.txt (原始口语)  ← .gitignore
└──────┬──────────────┘
       │ scripts/annotate.py (LLM)
       ▼
┌─────────────────────────┐
│ transcripts/annotated/  │  *.md (7 类标签)  ← .gitignore
└──────┬──────────────────┘
       │ scripts/build_kb.py
       ▼
┌──────────────────────────┐
│ knowledge_base/          │  JSON 分桶
│   style_bank/            │  开场白/口头禅/情绪
│   framework_bank/        │  分析维度
│   case_bank/{行业}.json  │  案例语料
│   quote_bank/            │  金句
│   company_index/         │  公司 → 历史观点索引
└──────┬───────────────────┘
       │
       ├────────────── scripts/generate.py / generate_with_news.py
       │                   ↓
       │              outputs/podcasts/  *.md (1200-2000 字口播稿)
       │
       ├────────────── scripts/article_generator.py
       │                   ↓
       │              outputs/articles/  公众号 / 知乎适配
       │
       ├────────────── scripts/knowledge_graph.py
       │                   ↓
       │              outputs/canvas/  Obsidian Canvas / Mermaid
       │
       └────────────── scripts/api_server.py / telegram_qa_bot.py
                           ↓
                      实时问答（RAG over KB）
```

## 关键模块

### scripts/common.py

公共工具：

- `setup_env()` — 清理环境变量污染
- `get_client()` — 从 `.env` 创建 OpenAI 兼容客户端
- `PROJECT_ROOT` — 项目根目录（`Path(__file__).parent.parent`）
- `load_json` / `sample_items` / `ensure_dir` — 常用工具

### scripts/annotate.py

把 `transcripts/raw/*.txt` 拆解为 7 类标签结构化输出：

| 标签 | 内容 |
|---|---|
| `[主题]` | 公司 / 行业 / 概念 |
| `[核心观点]` | 一句话论断 |
| `[分析框架]` | 护城河 / 估值 / 商业模式 |
| `[风格表达]` | 原汁原味的口语段落 |
| `[案例类比]` | 生活类比 |
| `[金句/口头禅]` | 标志性短句 |
| `[情绪/语气]` | 笃定 / 谨慎 / 警示 |

支持断点续传（`metadata/annotated_progress.json`）和长文本分块。

### scripts/build_kb.py

把所有 annotated 文件汇总成 5 个 bank：

- `style_bank/` — 风格表达分桶
- `framework_bank/` — 分析框架分桶
- `case_bank/` — 案例分行业分桶
- `quote_bank/` — 金句汇总
- `company_index/` — 公司倒排索引

### scripts/generate.py

口播稿生成的核心：

1. `retrieve_context(company, theme)` — KB 检索（采样 + 行业映射）
2. `build_prompt(ctx, external_data)` — 拼装系统 prompt（含开场白池随机选择）
3. LLM 调用（`get_client()`）
4. 写入 `outputs/podcasts/`

### scripts/generate_with_news.py

`generate.py` 的 wrapper，先调 `news_fetcher.py` 拉新闻 + 行情，再调 `generate.py`，让口播稿带最新动态。

### scripts/news_fetcher.py

新闻聚合，支持两个源：
- 自部署的新闻 API（`NEWS_API_URL`）
- Finnhub（`FINNHUB_API_KEY`）

如果都没配，会跳过新闻部分。

### scripts/api_server.py

FastAPI 后端，封装 `generate.py` / `quality_evaluator.py` 等成 HTTP 接口。

### scripts/telegram_qa_bot.py

Telegram 长轮询问答 bot，做 RAG over KB。

## 配置层级

```
~/.bashrc        # 系统级（如 PATH）
.env             # 项目级（API key / 代理）  ← 优先
os.getenv()      # Python 读取
get_client()     # common.py 统一封装 LLM 客户端
```

所有敏感配置都走 `.env` + `os.getenv()`，**没有硬编码**。

## 路径策略

所有脚本通过 `common.PROJECT_ROOT` 拿项目根目录（不依赖 `cd`），所以可以从任何位置调用：

```bash
python3 scripts/generate.py "茅台"        # 在项目根目录跑
cd /tmp && python3 ~/projects/chenxiaoquan/scripts/generate.py "茅台"  # 从外面跑
```
