# knowledge_base/

风格 / 框架 / 案例 / 金句 / 公司索引的本地知识库。

## 默认是空的

仓库自带的 KB 是**空骨架** — 这是有意为之，原因：

- 任何具体的金句 / 风格表达 / 案例分析，都来自某个**真人原话**
- 即使工具是 MIT 开源，**派生数据**仍可能侵犯原作者版权
- 详见 `../DISCLAIMER.md`

跑出来的「陈小全味道」由 `prompts/persona_chenxiaoquan.md` 里的**风格描述 + 投资框架**承担，这些都是公共领域内容，零版权风险。

## 怎么填充

如果你有自己合法获得的转录稿（比如你自己说的播客转录、你自己做的笔记），可以填进 KB：

```bash
# 1. 准备 transcripts/raw/*.txt （Whisper 转录的原始文本）
# 2. 跑标注：python3 scripts/annotate.py
#    输出到 transcripts/annotated/*.md
# 3. 跑 KB 构建：python3 scripts/build_kb.py
#    会更新本目录下的所有 .json
```

## 文件结构

```
knowledge_base/
├── style_bank/
│   └── style_bank.json       # 开场白 / 口头禅 / 强调句式 / 情绪模板
├── framework_bank/
│   └── framework_bank.json   # 分析维度（护城河/估值/管理层等）
├── case_bank/
│   ├── 白酒.json             # 行业分类的案例库
│   ├── 科技.json
│   └── ...
├── quote_bank/
│   └── quote_bank.json       # 金句 / 经典短句
├── company_index/
│   └── company_index.json    # 公司 → 历史观点条目索引
└── vectors/                  # （可选）向量嵌入缓存
```

## 不要 push 真人原话

如果你 build 完 KB 后，里面有明确指向某真人的原话引用 — **不要 commit**。`.gitignore` 已经把整个 `knowledge_base/*.json` 留在仓库里（这些是空骨架），但请审查 `git diff` 确认你新增的内容是抽象描述，不是引用原文。

如果你在内部团队用、不公开 push，那就随便填。
