#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重建 _index.json —— 知识库机器索引
用法: python scripts/rebuild_index.py
零第三方依赖，仅标准库。
"""
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "00_入口" / "_index.json"

# 不纳入索引的目录（规则与模板由 README 直接指向，避免索引噪音）
EXCLUDE_DIRS = {"90_模板", "99_规则", "_收件箱", ".git", ".obsidian", ".trash", "附件", ".workbuddy"}
LOG_DIR = ROOT / "30_日志" / "日报"
LOG_KEEP_DAYS = 14  # 日报只索引最近 14 天，防止索引膨胀

ROOT_ALLOWED = {"AGENTS.md", "CLAUDE.md", "README.md"}
FIELDS = ["type", "id", "title", "status", "created", "updated",
          "tags", "privacy", "source", "ai_priority", "summary", "confidence"]


def parse_frontmatter(text: str) -> dict:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end == -1:
        return {}
    block = text[3:end]
    meta, cur_key, cur_list = {}, None, None
    for raw in block.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^([A-Za-z_][\w]*):\s*(.*)$", line)
        if m:
            key, val = m.group(1), m.group(2).strip()
            if val == "":
                cur_key, cur_list = key, []
                meta[key] = cur_list
            elif val.startswith("[") and val.endswith("]"):
                items = [x.strip().strip("'\"") for x in val[1:-1].split(",")]
                meta[key] = [x for x in items if x]
                cur_key = None
            else:
                meta[key] = val.strip("'\"")
                cur_key = None
        elif line.lstrip().startswith("- ") and cur_list is not None:
            cur_list.append(line.lstrip()[2:].strip().strip("'\""))
    return meta


def body_of(text: str) -> str:
    if not text.startswith("---"):
        return text
    end = text.find("\n---", 3)
    return text[end + 4:] if end != -1 else text


def in_recent_log(path: Path) -> bool:
    try:
        d = date.fromisoformat(path.stem)
    except ValueError:
        return True
    return d >= date.today() - timedelta(days=LOG_KEEP_DAYS)


def main() -> int:
    entries, problems = [], []
    for p in sorted(ROOT.rglob("*.md")):
        rel = p.relative_to(ROOT)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if len(rel.parts) == 1 and p.name in ROOT_ALLOWED:
            continue
        if LOG_DIR in p.parents and not in_recent_log(p):
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            problems.append(f"读取失败 {rel}: {e}")
            continue
        meta = parse_frontmatter(text)
        if not meta:
            problems.append(f"缺 frontmatter: {rel}")
        item = {"path": rel.as_posix()}
        for f in FIELDS:
            v = meta.get(f, "")
            if isinstance(v, list):
                v = v
            item[f] = v
        priv = str(item.get("privacy", "")).lower()
        # 宪法 R-07：private 不写摘要
        item["summary"] = "" if priv == "private" else str(item.get("summary", ""))[:80]
        item["words"] = len(re.sub(r"\s", "", body_of(text)))
        try:
            item["ai_priority"] = int(item.get("ai_priority") or 3)
        except (TypeError, ValueError):
            item["ai_priority"] = 3
            problems.append(f"ai_priority 非整数: {rel}")
        entries.append(item)

    entries.sort(key=lambda x: (x["ai_priority"], x["type"], x["path"]))
    if OUT.parent.exists():
        OUT.write_text(json.dumps(entries, ensure_ascii=False, indent=1), encoding="utf-8")

    total = sum(e["words"] for e in entries)
    print(f"[index] 条目 {len(entries)} / 总字数 {total} -> {OUT}")
    if problems:
        print(f"[index] 告警 {len(problems)} 项:")
        for x in problems:
            print("   -", x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
