# 陈小全

> 一个把公开播客整理成结构化笔记和口播稿的 AI pipeline，附带一个虚构的 AI 投资分享者「陈小全」作为示例 persona。

---

## 这是什么

陈小全是一个**通用的播客整理 / 风格分析工具链**：

```
YouTube/抖音 公开音视频
    ↓ yt-dlp
mp3 下载
    ↓ Whisper
原始转录稿
    ↓ LLM 风格标注
结构化标签（主题/观点/框架/风格/类比/金句/语气）
    ↓ build_kb
知识库（语料分桶）
    ↓ generate
新口播稿 / 公众号文章 / 知识图谱
```

附带一个虚构 AI 角色「陈小全」作为默认输出 persona，定位为「**不收费的价值投资分享者**」。

## 为什么做这个

去年看到某抖音价值投资博主，公开账号几百万粉丝，免费视频里讲得挺好。但**私域社群一进就是 2 万元学费**，号称「深度课程」。

我把他的公开视频翻了一遍，发现**已经覆盖了 90% 他在私域讲的方法论** — 安全边际、护城河、长期主义那一套，本质上就是巴菲特、芒格、段永平的衣钵。**粉丝根本不需要花这 2 万。**

但每个粉丝自己去刷 1000+ 期视频也不现实。所以我做了这套工具：

> **任何博主的公开内容 → 批量整理 → 提炼框架 → 生成结构化笔记 / 口播稿。**

跑出来的内容由「陈小全」这个虚构角色「说出来」 — 他是一个免费的、不办私域、不收学费的虚构 AI 形象。

**不点名，但圈子里的人会知道。**

## 这工具能干什么

| 能力 | 脚本 | 输出 |
|---|---|---|
| YouTube/抖音批量下载 | `download_audio.sh` / `download_douyin.py` | mp3 |
| 本地 Whisper 转录 | `transcribe_fast.py` / `transcribe_parallel.py` | 原始转录稿 |
| AI 风格标注（拆解为 7 类标签） | `annotate.py` | 结构化 Markdown |
| 知识库构建 | `build_kb.py` | 风格库 / 框架库 / 案例库 / 金句库 |
| 单篇口播稿生成 | `generate.py` | 1200-2000 字口播稿 |
| 带实时新闻的口播稿 | `generate_with_news.py` | 含最新行情 / 新闻 |
| 多版本 A/B 生成 | `multi_version_generator.py` | 3 个风格版本对比 |
| 风格迁移 | `style_transfer.py` | 同一主题切多种风格输出 |
| 质量评估 | `quality_evaluator.py` | 4 维度自动打分 |
| 公众号 / 知乎文章 | `article_generator.py` | 平台适配的图文 |
| 知识图谱可视化 | `knowledge_graph.py` | Obsidian Canvas / Mermaid |
| 选题发现 | `topic_discovery.py` | 雪球 / 微博 / 知乎热点 |
| Telegram 问答 bot | `telegram_qa_bot.py` | RAG 实时问答 |

## 快速开始

```bash
# 1. clone
git clone https://github.com/moneychen003/chenxiaoquan.git
cd chenxiaoquan

# 2. 装依赖（建议虚拟环境）
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# yt-dlp 单独装：pipx install yt-dlp
# Whisper 单独装：pip install faster-whisper（需要它再装）

# 3. 配 .env
cp .env.example .env
$EDITOR .env  # 至少填 API_KEY/BASE_URL/MODEL

# 4. 跑一段端到端测试（不需要数据）
python3 scripts/generate.py "宁德时代" "电池行业"
# 输出在 outputs/podcasts/

# 5. 想完整体验？需要先准备数据：
export CHANNEL_URL="https://www.youtube.com/@some_public_channel/videos"
bash scripts/download_audio.sh        # 下载音频（注意版权 → 看 DISCLAIMER）
python3 scripts/transcribe_fast.py    # Whisper 转录
python3 scripts/annotate.py           # 风格标注
python3 scripts/build_kb.py           # 构建知识库
python3 scripts/generate.py "贵州茅台"
```

## 项目结构

```
chenxiaoquan/
├── README.md
├── LICENSE                  # MIT
├── DISCLAIMER.md            # ⚠️ 使用边界，必读
├── .env.example
├── requirements.txt
├── prompts/
│   ├── persona_chenxiaoquan.md   # 虚构 persona 定义
│   └── README.md
├── scripts/                 # 全部 pipeline（46 个 .py / .sh）
│   ├── download_*.sh        # 下载
│   ├── transcribe*.py       # 转录
│   ├── annotate.py          # 风格标注
│   ├── build_kb.py          # 知识库构建
│   ├── generate.py          # 口播稿生成
│   ├── generate_with_news.py
│   ├── multi_version_generator.py
│   ├── quality_evaluator.py
│   ├── style_transfer.py
│   ├── article_generator.py
│   ├── topic_discovery.py
│   ├── knowledge_graph.py
│   ├── api_server.py        # FastAPI Web 后端
│   └── telegram_qa_bot.py
├── knowledge_base/          # 空骨架（详见 README）
├── web/                     # 简单 Web UI
└── docs/
    ├── QUICK_START.md
    ├── ARCHITECTURE.md
    └── ETHICS.md
```

## 边界 / 法律声明（**必读**）

这工具是中性的，但拿来怎么用是你的事。**这些用法不行**：

- ❌ 把下载的音频或转录稿打包发布、传播（哪怕你不收钱 — 免费观看权 ≠ 复制传播权）
- ❌ 拿生成的口播稿冒充某真人发表观点
- ❌ 训练语音克隆模型来冒充真人说话
- ❌ 搭"AI 某某老师"产品收费

**这些用法可以**：

- ✅ 个人学习：下载你关注的播客转文字方便检索（保留在本地）
- ✅ 整理公开内容做摘要 + 索引 + 链接到原片
- ✅ 用工具搭虚构 AI persona（如本仓库的「陈小全」），用大白话讲投资概念
- ✅ 基于公开内容做评论 / 批评 / 对比分析

完整边界看 `DISCLAIMER.md`。

## License

[MIT](LICENSE) — 你随便 fork、改、商用，但**法律责任你自己扛**。

工具作者不为你拿这工具做了什么承担责任。你的司法管辖区有更严的法律 — 遵守它是你的事。

## 声明

- **「陈小全」是虚构 AI 角色**，不影射任何真实人物
- 工具生成的所有内容**不构成投资建议**
- 你看到的 LLM 输出可能包含事实错误、过时信息、逻辑谬误
- 任何按本工具输出做投资决策造成的损失，**与本工具及其作者无关**

---

**最后一句话**：价值投资的核心思想是公共财富 — 巴菲特、芒格、格雷厄姆、段永平把能讲的都讲完了，没人需要花 2 万去学一遍。
