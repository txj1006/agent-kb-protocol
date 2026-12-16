#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按索引查询知识库（替代 jq，零依赖）
用法:
  python scripts/query.py                  # 列全部（优先级/类型/路径/摘要）
  python scripts/query.py --p 1            # 只看 ai_priority<=1
  python scripts/query.py --tag 方法论
  python scripts/query.py --type project
  python scripts/query.py --recent 10      # 最近更新 10 条
  python scripts/query.py --grep 汇报      # 路径/标题/摘要关键词
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "00_入口" / "_index.json"


def main() -> int:
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--p", type=int, default=9, help="ai_priority 上限")
    ap.add_argument("--tag")
    ap.add_argument("--type")
    ap.add_argument("--recent", type=int)
    ap.add_argument("--grep")
    a = ap.parse_args()

    if not INDEX.exists():
        print("索引不存在，先运行 rebuild_index.py", file=sys.stderr)
        return 1
    data = json.loads(INDEX.read_text(encoding="utf-8"))

    rows = [x for x in data if int(x.get("ai_priority", 3)) <= a.p]
    if a.tag:
        rows = [x for x in rows if a.tag in (x.get("tags") or [])]
    if a.type:
        rows = [x for x in rows if x.get("type") == a.type]
    if a.grep:
        k = a.grep.lower()
        rows = [x for x in rows
                if k in x.get("path", "").lower()
                or k in (x.get("title") or "").lower()
                or k in (x.get("summary") or "").lower()]
    if a.recent:
        rows.sort(key=lambda x: x.get("updated") or "", reverse=True)
        rows = rows[: a.recent]

    for x in rows:
        print(f"P{x.get('ai_priority')} [{x.get('type')}] {x.get('updated')} "
              f"{x.get('path')}  —  {x.get('summary') or '(无摘要)'}")
    print(f"--- {len(rows)} / {len(data)} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
