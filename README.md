# Agent KB Protocol

> **让任意 AI 读完几个文件就能接手你的知识库。** 一套纯 Markdown 的知识库协议：身份卡 + 分级加载 + 11 字段 schema + 写入/自动化/摄取规则 + 零依赖脚本。换工具不换内容，换 AI 不重新自我介绍。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](scripts/)
[![Zero dependencies](https://img.shields.io/badge/dependencies-none-green.svg)](scripts/)

---

## 它解决什么

| 现象 | 本协议的做法 |
|---|---|
| 换个 AI 工具，就要重新介绍一遍自己是谁、怎么协作 | 身份卡 + 协作偏好固定为 AI 只读文件，开场 900 字讲清 |
| 知识库越用越乱，同一件事散在五六篇里 | 单一事实源 + 双链引用；编号命名 + 11 个必填字段；lint 自动体检 |
| AI 把推断写成事实、把你的偏好改成了它以为的样子 | `confidence` 四态 + `privacy` 三档；身份卡正文只有人能改 |
| 资料是 Word/Excel/PPT/PDF，AI 读不到 | 三档摄取规则 + 零依赖转换脚本；原件权威、转换稿供检索 |
| 定时任务跑着跑着就跑偏了 | 每日 8 步流水线 + 每周数据反查规则；改动分绿/黄/红三区 |
| 用了开源方案，半年后忘了当初为什么选它 | 先搜后建四层流程 +「外部参考」表，拿走什么、拒了什么都留痕 |

**一句话**：这套协议把「人怎么跟 AI 长期协作」写成可校验的规则，而不是每次对话重新说一遍。

---

## 四个设计决定

### 1. 文件系统即 API

目录名带数字前缀 = 遍历顺序；文件名带类型前缀 = 一眼知归属。AI 不用读全文就靠路径知道这是什么。

```
00_入口/   身份、偏好、索引        人写 AI 只读
10_档案/   慢变事实 + 过程台账      AI 可追加，不可改旧行
20_工作/   项目、成果、决策          人与 AI 均可写
30_日志/   日报、周报               只追加
40_素材/   收集箱、附件、原文        缓冲区
90_模板/   六类文件模板             AI 只读
99_规则/   宪法与全部规则           人写 AI 只读
_收件箱/   AI 的待确认区            AI 写，人处理
```

### 2. 分级加载，别一次读爆

| 级别 | 读什么 | 何时读 | 预算 |
|---|---|---|---|
| L0 | `README.md` | 无条件，第一件事 | ~900 字 |
| L1 | 身份卡、协作偏好、工作背景 | 动手做事之前 | ~2,600 字 |
| L2 | `_index.json`（脚本生成） | 需要知道库里有什么时 | ~1,500 字 |
| L3 | 命中的具体文件 | 任务相关才读 | ≤ 8,000 字/篇 |

索引比全文便宜：脚本一次重建，AI 一次查询拿到全库目录，省约 90% token。

### 3. frontmatter 是 schema

11 个必填字段，`ai_priority` 决定加载顺序，`privacy` 决定暴露面，`confidence` 决定 AI 敢不敢拿它当依据。

```yaml
---
type: output          # identity/profile/project/output/decision/daily/weekly/note/rule
id: OUT-2026-001
title: "一份成果"
status: done          # active/paused/done/draft/archived
created: 2026-11-23
updated: 2026-11-23
tags: [方法论]
privacy: internal     # public/internal/private
source: ai            # human/ai/mixed
ai_priority: 3        # 1 必读 / 2 相关时读 / 3 只检索
summary: 一句话说清这文件解决什么问题
confidence: verified  # verified/summarized/inferred/unverified
---
```

完整字段字典、正则、受控词表、正文 H2 序列见 [`docs/rules/02-schema.md`](docs/rules/02-schema.md)。

### 4. 给 AI 划三区，不是一刀切

| 区 | 谁能改 | 范围 |
|---|---|---|
| 绿区 | AI 直接改，改完留痕 | 措辞、结构、排版、建卡、索引、词表新增 |
| 黄区 | AI 写建议，人点头才改 | 规则条文与阈值、脚本判定逻辑、目录结构 |
| 红区 | 永久禁止 | 身份卡正文、宪法、物理删除、隐私外泄、对外动作 |

这条解决的是自动化最难的信任问题：**让 AI 能自己干活，但碰不到根本**。见 [`docs/rules/09-autonomous.md`](docs/rules/09-autonomous.md)。

---

## 快速开始

### 1. 拿走协议

```bash
git clone https://github.com/txj1006/agent-kb-protocol.git my-kb
cd my-kb
```

也可以只拿 `docs/rules/` 当规范读，不跑脚本。协议本身是纯 Markdown。

### 2. 填三张身份卡

从 `templates/` 复制，改成你自己的情况：

- `T-identity.md` → `00_入口/我是谁.md`：8 条以内的事实，正文 AI 只读
- `T-profile.md` → `00_入口/协作偏好.md`：你要什么、不要什么、交付格式
- `T-daily.md` → `00_入口/工作背景.md`（可选）：领域、术语、外部规范

### 3. 建最小目录

```bash
mkdir -p 00_入口 10_档案 20_工作/{项目,成果,决策记录,主题} 30_日志/{日报,周报} 40_素材/{附件,_原文} 90_模板 99_规则/_scripts _收件箱
cp AGENTS.md ./
cp docs/rules/*.md 99_规则/
cp scripts/*.py 99_规则/_scripts/
cp templates/*.md 90_模板/
python 99_规则/_scripts/rebuild_index.py
```

### 4. 交给任意 AI

把这句发给它：

> 读 `AGENTS.md`，按里面的协议加载这个知识库，然后等我指令。

详细步骤见 [`docs/QUICKSTART.md`](docs/QUICKSTART.md)。

---

## 协议包含什么

### 规则（10 份，可单独取用）

| 文件 | 管什么 |
|---|---|
| [`00-constitution.md`](docs/rules/00-constitution.md) | 11 条顶层硬规则，优先于一切 |
| [`01-write.md`](docs/rules/01-write.md) | 内容写到哪；新建/追加/移动/归档四种动作 |
| [`02-schema.md`](docs/rules/02-schema.md) | 命名正则、字段字典、枚举语义、受控词表、校验清单 |
| [`03-automation.md`](docs/rules/03-automation.md) | 每日 8 步流水线：盘点→摄取→归位→提炼→索引→体检→落痕→记要求 |
| [`04-rule-authoring.md`](docs/rules/04-rule-authoring.md) | 元规则：规则怎么写才可执行、怎么生效、怎么废止 |
| [`05-ingest.md`](docs/rules/05-ingest.md) | 非 md 成果转 md：三档分流、收录深度、失真边界、防注入 |
| [`06-search-before-build.md`](docs/rules/06-search-before-build.md) | 先搜后建四层；license 判定；三种用法；改造到什么程度算完 |
| [`07-weekly-optimize.md`](docs/rules/07-weekly-optimize.md) | 用运行数据反查规则短板；三级权限；「下周观察点」 |
| [`08-process-records.md`](docs/rules/08-process-records.md) | 8 类过程记录：要求/否决/错题/改稿/判断/定稿/来源/好例子 |
| [`09-autonomous.md`](docs/rules/09-autonomous.md) | 默认自决 + 事后留痕；五类仍须先问的红线 |

### 脚本（6 个，零第三方依赖，Python 3.9+）

| 脚本 | 干什么 |
|---|---|
| `query.py` | 按标签/类型/优先级/关键词查索引 |
| `rebuild_index.py` | 重建 `_index.json` |
| `lint.py` | 体检：字段/命名/断链/孤立/隐私/字数 |
| `ingest.py` | 非 md 成果三档摄取（docx/xlsx/pptx/txt/csv/html/json 直转） |
| `fetch_repo.py` | 拉 GitHub 仓库，绕开 clone 失败与 Windows 软链权限 |
| `render_daily.py` | 每日整理报告渲染为单文件 HTML |

脚本只做机械劳动：归位、建索引、体检、留痕。**判断与措辞归人。**

### 模板（6 个）

`T-note.md` `T-project.md` `T-output.md` `T-decision.md` `T-daily.md` `T-profile.md`

---

## 跟同类方案的区别

| 方案 | 侧重 | 本协议的不同 |
|---|---|---|
| LLM Wiki 类模板 | 让 AI 维护 wiki 的规则与记忆 | 多了授权三区、隐私三档、confidence 四态、8 类过程记录，且中文原生 |
| Obsidian 第二脑模板 | 笔记组织与双链 | 面向 AI 消费设计：分级加载、机器索引、字段可校验 |
| Agent Skills 集合 | 具体任务能力 | 这是底座协议，管的是「AI 怎么读懂你」，不是单个技能 |

本协议的规则来自一年多的真实运行：每日 22:00 自动整理、每周日数据反查规则、五本过程台账持续归并。每条规则都有对应的违例处理，不是理念清单。

---

## 许可与来源

MIT License，Copyright (c) 2026 txj1006，可自由使用、修改、商用。来源与改造记录见 [`CHANGELOG.md`](CHANGELOG.md)。

规则文中出现的日期、ID 编号均为示例，按需替换。脚本默认路径均已改为相对路径或环境变量，不含任何机器特定信息。
