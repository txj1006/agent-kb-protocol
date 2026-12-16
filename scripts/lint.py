#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""知识库体检（一致性 / 规范 / 断链 / 泄漏）
用法: python scripts/lint.py [--write]
  --write  同时把报告写入 _收件箱/体检报告.md
零第三方依赖。
"""
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "_收件箱" / "体检报告.md"

EXCLUDE_DIRS = {".git", ".obsidian", ".trash", "附件", "_废纸篓", "90_模板", ".workbuddy"}
SKIP_FILES = {"体检报告.md"}
REQUIRED = ["type", "id", "title", "status", "created", "updated",
            "tags", "privacy", "source", "ai_priority", "summary"]

def load_tag_vocab():
    """唯一事实源：99_规则/02-命名与字段规范.md 的受控词表段落。消除文档与脚本双份维护。"""
    vocab = set()
    spec = ROOT / "99_规则" / "02-命名与字段规范.md"
    if not spec.exists():
        return vocab
    text = spec.read_text(encoding="utf-8")
    start = text.find("## 六、受控词表")
    end = text.find("## 七、", start) if start != -1 else -1
    block = text[start:end] if start != -1 and end != -1 else ""
    for line in block.splitlines():
        if line.startswith("|") and "---" not in line:
            cells = [c.strip() for c in line.strip("|").split("|")]
            for cell in cells[1:]:  # 第一列是类别名，跳过
                for w in re.split(r"[、,，/]", cell):
                    if w:
                        vocab.add(w.strip())
    return vocab

TAG_VOCAB = load_tag_vocab()

PLACEHOLDER_LINKS = {"双链", "文件名", "标题", "链接", "路径", "xxx", "目标文件"}
CONFIDENCE = {"verified", "summarized", "inferred", "unverified", "high", "medium", "low"}
ROOT_ALLOWED = {"AGENTS.md", "CLAUDE.md", "README.md"}
SENSITIVE = ("身份证", "银行卡", "密码", "手机号", "住址", "病历", "API Key")

H2_MAP = {
    "project": ["## 现状", "## 关键信息", "## 待办", "## 变更记录"],
    "output": ["## 背景", "## 交付物", "## 要点", "## 变更记录"],
    "decision": ["## 决策", "## 背景", "## 备选方案", "## 理由", "## 后果", "## 变更记录"],
    "profile": ["## 现状", "## 关键信息", "## 变更记录"],
    "daily": ["## 今日做了什么", "## 学到 / 想到", "## 明日", "## 自动整理"],
    "rule": ["## 变更记录"],
}

NAME_RULES = {
    "20_工作/项目": (r"^PRJ-\d{3} .+\.md$", "PRJ-NNN 标题.md"),
    "20_工作/成果": (r"^OUT-\d{4}-\d{3} .+\.md$", "OUT-YYYY-NNN 标题.md"),
    "20_工作/决策记录": (r"^DEC-\d{4}-\d{3} .+\.md$", "DEC-YYYY-NNN 标题.md"),
    "20_工作/主题": (r"^口径-[\u4e00-\u9fa5A-Za-z0-9]+\.md$", "口径-中文名.md"),
    "30_日志/日报": (r"^\d{4}-\d{2}-\d{2}\.md$", "YYYY-MM-DD.md"),
    "30_日志/周报": (r"^\d{4}-W\d{2}\.md$", "YYYY-Www.md"),
    "90_模板": (r"^T-[\u4e00-\u9fa5A-Za-z]+\.md$", "T-中文名.md"),
    "99_规则": (r"^(\d{2}-[\u4e00-\u9fa5]+\.md|_scripts|_废纸篓)$", "NN-中文名.md"),
}
BAD_NAMES = ("未命名", "新建文件", "无标题", "untitled", "未命名的")


def parse_fm(text):
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    meta, cur, lst = {}, None, None
    for raw in text[3:end].splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z_][\w]*):\s*(.*)$", raw.rstrip())
        if m:
            k, v = m.group(1), m.group(2).strip()
            if v == "":
                cur, lst = k, []
                meta[k] = lst
            elif v.startswith("[") and v.endswith("]"):
                meta[k] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
                cur = None
            else:
                meta[k] = v.strip("'\"")
                cur = None
        elif raw.lstrip().startswith("- ") and lst is not None:
            lst.append(raw.lstrip()[2:].strip().strip("'\""))
    return meta


def main():
    write = "--write" in sys.argv
    errors, warns = [], []
    out_links = {}
    files = [p for p in ROOT.rglob("*.md")
             if not any(part in EXCLUDE_DIRS for part in p.relative_to(ROOT).parts)
             and p.name not in SKIP_FILES]
    names = {p.stem for p in files}
    today = date.today().isoformat()

    for p in files:
        rel = p.relative_to(ROOT)
        rs = rel.as_posix()
        text = p.read_text(encoding="utf-8", errors="replace")

        # 1. 命名
        if rel.parent == Path("."):
            if rel.name not in ROOT_ALLOWED:
                errors.append(f"[命名] 根目录散落文件，应移入 40_素材: {rs}")
        else:
            for prefix, (pat, hint) in NAME_RULES.items():
                if rs.startswith(prefix + "/") or rs == prefix:
                    if not re.match(pat, rel.name):
                        errors.append(f"[命名] 不符合 {hint}: {rs}")
                    break
        if any(b in p.stem for b in BAD_NAMES):
            errors.append(f"[命名] 临时文件名: {rs}")

        # 2/3/4/5 frontmatter
        fm = parse_fm(text)
        if not fm:
            if rel.name not in ROOT_ALLOWED:
                errors.append(f"[字段] 缺 frontmatter: {rs}")
            continue
        missing = [f for f in REQUIRED if not fm.get(f)]
        if missing:
            errors.append(f"[字段] 缺 {','.join(missing)}: {rs}")
        c, u = str(fm.get("created", "")), str(fm.get("updated", ""))
        for label, d in (("created", c), ("updated", u)):
            if d and not re.match(r"^\d{4}-\d{2}-\d{2}$", d):
                errors.append(f"[日期] {label} 格式错: {rs} ({d})")
        if c and u and c <= u and u > today:
            errors.append(f"[日期] updated 是未来日期: {rs}")
        if c and u and u < c:
            errors.append(f"[日期] updated 早于 created: {rs}")
        s = str(fm.get("summary", ""))
        if s and len(re.sub(r"\s", "", s)) > 40:
            warns.append(f"[摘要] 超 40 字({len(re.sub(r'\s', '', s))}): {rs}")
        tags = fm.get("tags") or []
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",")]
        if len(tags) > 4:
            warns.append(f"[标签] 超过 4 个: {rs}")
        bad = [t for t in tags if t not in TAG_VOCAB]
        if bad:
            warns.append(f"[标签] 不在受控词表: {rs} -> {bad}")
        cf = str(fm.get("confidence", "")).strip()
        if cf and cf not in CONFIDENCE:
            warns.append(f"[置信] 非法值 {cf}（应为 verified/summarized/inferred/unverified）: {rs}")
        if cf == "inferred" and "待确认" not in text:
            warns.append(f"[置信] inferred 但正文无待确认标注: {rs}")

        if str(fm.get("privacy")) == "private":
            hit = [w for w in SENSITIVE if w in s]
            if hit:
                errors.append(f"[隐私] private 文件摘要含敏感词 {hit}: {rs}")

        # 6 H2 序列
        typ = str(fm.get("type", ""))
        if typ in H2_MAP:
            pos = 0
            for h in H2_MAP[typ]:
                idx = text.find("\n" + h)
                if idx == -1:
                    errors.append(f"[结构] 缺小节 {h}: {rs}")
                elif idx < pos:
                    warns.append(f"[结构] 小节顺序异常 {h}: {rs}")
                else:
                    pos = idx

        # 6b 成果卡质量：要点条数 3-6；摄取成果必须有 origin + archived_path
        if typ == "output":
            m_pt = re.search(r"## 要点\s*\n(.*?)(?=\n## |\Z)", text, re.S)
            body_pt = m_pt.group(1) if m_pt else ""
            items = [l for l in body_pt.splitlines()
                     if re.match(r"^\s*(?:\d+[\.、]|[-*+])\s+\S", l)]
            if not items:
                items = [l for l in body_pt.splitlines()
                         if l.strip() and not l.lstrip().startswith(("<!--", ">"))]
            n = len(items)
            if n < 3 or n > 6:
                warns.append(f"[要点] {n} 条（建议 3-6 条）: {rs}")
            if fm.get("converted_by") or fm.get("archived_path"):
                miss_src = [k for k in ("origin", "archived_path") if not fm.get(k)]
                if miss_src:
                    warns.append(f"[字段] 摄取成果缺 {'/'.join(miss_src)}: {rs}")

        # 7 断链 + 记录出链
        outs = set()
        for m in re.finditer(r"\[\[([^\]\|#]+)", text):
            tgt = m.group(1).split("/")[-1].strip()
            if tgt in PLACEHOLDER_LINKS:
                continue
            if tgt:
                outs.add(tgt)
            if tgt and tgt not in names and not (ROOT / f"{tgt}.md").exists():
                warns.append(f"[断链] [[{tgt}]]: {rs}")
        out_links[rs] = outs

        # 8 长度
        if len(re.sub(r"\s", "", text)) > 8000:
            warns.append(f"[长度] 超 8000 字，应拆分: {rs}")

    # 9 孤立文件：10_档案 / 20_工作 下没人引用或自己不引用任何东西
    inbound = {}
    for src, tgts in out_links.items():
        for t in tgts:
            inbound.setdefault(t, set()).add(src)
    for p in files:
        rs = p.relative_to(ROOT).as_posix()
        if not (rs.startswith("10_档案/") or rs.startswith("20_工作/")):
            continue
        name = p.stem
        ins = inbound.get(name, set()) - {rs}
        outs = out_links.get(rs, set())
        if not ins:
            warns.append(f"[孤立] 没有任何文件链接到它，AI 很难找到: {rs}")
        if not outs:
            warns.append(f"[孤立] 它不引用任何文件，脱离知识网络: {rs}")

    # 输出
    lines = [f"# 体检报告 {today}", "",
             f"- 扫描文件：{len(files)}",
             f"- 错误：{len(errors)}　告警：{len(warns)}", ""]
    if errors:
        lines += ["## 错误（必须修）", ""] + [f"- {e}" for e in errors] + [""]
    if warns:
        lines += ["## 告警（建议修）", ""] + [f"- {w}" for w in warns] + [""]
    if not errors and not warns:
        lines += ["全库通过体检，无错误无告警。", ""]
    report = "\n".join(lines)
    print(report)
    if write and REPORT.parent.exists():
        REPORT.write_text(report, encoding="utf-8")
        print(f"-> 已写入 {REPORT}")
    return 0 if not errors else 2


if __name__ == "__main__":
    sys.exit(main())
