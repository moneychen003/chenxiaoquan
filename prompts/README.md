# prompts/

本目录放**人格设定**和**关键 prompt 模板**。

## 文件

- `persona_chenxiaoquan.md` — 虚构 AI 投资分享者「陈小全」的设定，是默认的输出风格
- 风格标注的 system prompt 在 `scripts/annotate.py` 顶部
- 口播稿生成的 system prompt 在 `scripts/generate.py` 的 `build_prompt()` 函数

## 自定义 persona

最常见的需求是「换个人格」：

1. 复制 `persona_chenxiaoquan.md` → `persona_yourname.md`
2. 改背景设定、语言风格、分析框架
3. 在 `scripts/generate.py` 的 `build_prompt()` 里把 "陈小全" 字符串改成你想要的人格名

## 改 prompt 本身

如果你想改写整段 system prompt（比如换语种、换分析维度）：

- 风格标注：编辑 `scripts/annotate.py` 的 `SYSTEM_PROMPT` 常量
- 口播稿生成：编辑 `scripts/generate.py` 的 `build_prompt()` 函数

## 重要边界

不要拿这个 persona 系统去**模仿在世真人**。详见 `../DISCLAIMER.md`。
