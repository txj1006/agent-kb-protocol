# 5 分钟上手

## 路径 A：只读规范，不跑脚本

适合已经有自己的笔记系统，只想借鉴规则。

1. 读 [`rules/00-constitution.md`](rules/00-constitution.md) — 11 条，两分钟
2. 读 [`rules/02-schema.md`](rules/02-schema.md) 的第二、三节 — frontmatter 字段和枚举
3. 从 `templates/` 挑两三个模板改成你自己的
4. 完事

规则文件彼此独立，可以只拿其中一份用。

## 路径 B：搭一套完整的知识库

### 第 1 步：建目录

```bash
mkdir -p 00_入口 10_档案 20_工作/{项目,成果,决策记录,主题} 30_日志/{日报,周报} 40_素材/{附件,_原文} 90_模板 99_规则/_scripts _收件箱
```

### 第 2 步：放入协议

```bash
cp AGENTS.md ./
cp docs/rules/*.md 99_规则/
cp scripts/*.py 99_规则/_scripts/
cp templates/*.md 90_模板/
cp examples/identity-card.md 00_入口/我是谁.md
cp examples/collaboration.md 00_入口/协作偏好.md
```

### 第 3 步：改身份卡（唯一的必填项）

打开 `00_入口/我是谁.md`，把示例内容换成你自己的。**8 条以内**，每条一个事实。这份文件以后只有你能改，AI 只能在文末追加候选。

`00_入口/协作偏好.md` 写三件事：你要什么、你不要什么、交付物长什么样。写得越具体，AI 越少问你。

### 第 4 步：建索引

```bash
python 99_规则/_scripts/rebuild_index.py
python 99_规则/_scripts/query.py        # 应该列出刚放进去的文件
python 99_规则/_scripts/lint.py         # 体检，应该 0 错
```

需要 Python 3.9+，无需 pip install。

### 第 5 步：交给 AI

新开一个 AI 会话，第一句发：

> 读 `AGENTS.md`，按里面的协议加载这个知识库，然后等我指令。

之后正常干活。AI 会在动手前自己读宪法、写入规则和命名规范。

## 日常怎么用

| 场景 | 怎么做 |
|---|---|
| 有个想法要记 | 写进 `40_素材/收集箱.md`，24 小时内归位 |
| 产出一份报告 | 复制 `T-output.md` 到 `20_工作/成果/OUT-YYYY-NNN 标题.md` |
| 做了个决定 | 复制 `T-decision.md` 到 `20_工作/决策记录/DEC-YYYY-NNN 标题.md` |
| 收到 Word/Excel/PPT | 跑 `ingest.py`，原件进 `40_素材/附件/`，转换稿进成果区 |
| AI 提了改规则的建议 | 看 `_收件箱/待确认.md`，同意后手动改 `99_规则/` |
| 某件事半年后还有用 | 写进对应 PRJ/OUT 卡，或 `10_档案/` 的过程台账 |

## 可选：接自动化

两个任务，用你惯用的定时工具（cron / WorkBuddy 定时任务 / GitHub Actions 都行）：

| 任务 | 频率 | 做什么 |
|---|---|---|
| `KB-Daily-Maintain` | 每日 22:00 | 按 `rules/03-automation.md` 八步流水线整理 |
| `KB-Weekly-Optimize` | 每周日 21:00 | 按 `rules/07-weekly-optimize.md` 用一周数据反查规则 |

**先手动跑通一周再上定时**。自动化的价值在于稳定，不在于早。

## 常见问题

**一定要用 Obsidian 吗？**
不用。协议只依赖目录和 Markdown 文件，Obsidian 只是好用的编辑器。任何能读写 md 的工具都行。

**一定要用 Python 脚本吗？**
不用。脚本只做索引、体检、格式转换三件机械事。你可以用手写索引、用别的转换工具，规则照用。

**中文目录名会不会有兼容问题？**
现代系统都支持 UTF-8 路径。协议保留中文目录名是因为它本身就是给人看的导航——`20_工作/成果/` 比 `20_work/outputs/` 更少歧义。

**规则太多记不住怎么办？**
不需要记住。AI 会在需要时自己读对应规则；人只需要知道三条红线（身份卡正文、宪法、不得删除）。
