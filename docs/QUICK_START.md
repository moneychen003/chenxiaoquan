# 快速开始

5 分钟跑通一个最小 demo。

## 0. 系统依赖

只跑 LLM 生成不需要这俩；想下载 + 转录才需要。

```bash
# macOS
brew install ffmpeg
pipx install yt-dlp

# Linux
apt install ffmpeg
pipx install yt-dlp
```

## 1. Python 环境

```bash
git clone https://github.com/moneychen003/chenxiaoquan.git
cd chenxiaoquan
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 2. 配置 LLM API

```bash
cp .env.example .env
```

编辑 `.env`，最少要填这三个：

```env
API_KEY=sk-xxx
BASE_URL=https://api.openai.com/v1
MODEL=gpt-4o
```

任何 OpenAI 兼容的 endpoint 都行（DeepSeek / Kimi / Qwen / OpenAI / 自部署）。

## 3. 不下载、不转录，直接生成口播稿

```bash
python3 scripts/generate.py "宁德时代" "电池行业"
```

输出在 `outputs/podcasts/`。

> ⚠️ 由于知识库默认是空的（`knowledge_base/` 全空），这次输出只会用陈小全 persona 描述 + 通用价值投资框架。**够用，但没有特定 KOL 的味道**。如果想要更浓的"某某风格"，需要走完后面的步骤。

## 4. 端到端：从下载到生成

下载某 YouTube 频道全部视频 → 转录 → 标注 → 建库 → 生成。

```bash
# 4.1 下载（你想整理的目标频道）
export CHANNEL_URL="https://www.youtube.com/@some_public_channel/videos"
bash scripts/download_audio.sh

# 4.2 转录（需要 faster-whisper：pip install faster-whisper）
python3 scripts/transcribe_fast.py

# 4.3 风格标注（用 LLM 把每个转录稿拆成 7 类标签）
python3 scripts/annotate.py

# 4.4 构建知识库（把所有 annotated/ 汇总成 KB）
python3 scripts/build_kb.py

# 4.5 生成口播稿（这次 KB 有料了，输出会带特定风格味儿）
python3 scripts/generate.py "贵州茅台" "白酒"
```

⚠️ **第 4.1 步前先看 `../DISCLAIMER.md`**。下载公开音视频纯本地学习用没问题；如果你想 push 到 git 或者再传播，**版权问题就来了**。

## 5. 进阶玩法

```bash
# 多版本 A/B 测试（一次出 3 个风格版本）
python3 scripts/multi_version_generator.py "比亚迪" "新能源"

# 风格迁移（同主题切多种风格）
python3 scripts/style_transfer.py "茅台" "护城河" chenxiaoquan

# 带实时新闻的口播稿（需要先配 NEWS_API_URL 或 FINNHUB_API_KEY）
python3 scripts/generate_with_news.py "小米集团" "消费电子" --hours 168

# 选题发现
python3 scripts/topic_discovery.py

# 公众号 / 知乎文章生成
python3 scripts/article_generator.py outputs/podcasts/茅台_xxxx.md wechat

# Web 后端
python3 scripts/api_server.py
# 然后浏览器打开 http://localhost:8321/docs
```

## 故障排查

**Q: `OPENAI_API_KEY` 报错**
A: 看 `.env`，`API_KEY` 是必需的。也支持 `KIMI_API_KEY` / `DEEPSEEK_API_KEY` / `OPENAI_API_KEY` 别名。

**Q: yt-dlp 下载失败**
A: 设置 `HTTPS_PROXY` 环境变量、或者从浏览器导出 cookies 到 `cookies.txt` + `COOKIES_FILE=$PWD/cookies.txt`。

**Q: 生成的口播稿太生硬，不像真人**
A: 默认 KB 是空的（见 `knowledge_base/README.md`）。要么走完整 pipeline 自己 build，要么手动往 `knowledge_base/style_bank/style_bank.json` 加几条情绪模板和分析框架。

**Q: 我怎么改成"我自己的人格"而不是陈小全？**
A: 复制 `prompts/persona_chenxiaoquan.md` → `prompts/persona_yourname.md`，改背景设定和语言风格，然后改 `scripts/generate.py` 里 `build_prompt()` 函数中的 "陈小全" 字符串。
