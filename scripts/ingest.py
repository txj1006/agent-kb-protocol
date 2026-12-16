#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""成果摄取：把非 md 的工作成果转成 md 并登记入库

用法:
  python scripts/ingest.py              # 扫描默认位置（库根 + 40_素材 顶层）
  python scripts/ingest.py <路径...>     # 扫描指定文件或目录
  python scripts/ingest.py --dry-run    # 只报告不落地

收录深度（默认 brief，原文另存 40_素材/_原文/ 供深查）:
  --mode card    只要卡片：元信息 + 章节树 + 首 240 字。一次性材料用
  --mode brief   摘要骨架：元信息 + 章节树 + 首 1200 字节选。默认
  --mode full    全文照搬（上限 30000 字）。只有正式公文/合同/制度才用

外部源（如 WorkBuddy 工作目录、对话产物）:
  python ingest.py --copy --days 2 --recursive "<外部工作目录>"
    --copy       复制原件而不是移动（工作现场不能掏空，默认是移动）
    --days N     只处理最近 N 天修改过的文件
    --recursive  递归扫描子目录（跳过 node_modules/.git/.workbuddy 等）

能力边界:
  可转: .docx .xlsx .pptx（OOXML，标准库 zip+xml 解析）, .txt .csv .html .json
  待 AI: .pdf .doc .xls .ppt .png/.jpg 等（脚本只登记，由执行任务的 AI 用对应能力提炼）
  忽略: .md 及其他非文档文件

硬约束: 原件不删除，移入 40_素材/附件/；已转换过的（sha256 相同）跳过。
"""
import hashlib
import json
import os
import re
import shutil
import sys
import time
import zipfile
from datetime import date
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "40_素材" / "附件"
OUT_DIR = ROOT / "20_工作" / "成果"
LOG = ROOT / "40_素材" / "_ingest_log.json"
FULLTEXT = ROOT / "40_素材" / "_原文"

MAX_CHARS = 30000          # 单篇正文上限，超出截断并标注
XLSX_MAX_ROWS = 200        # 每 sheet 最多保留行数
SKIP_DIRS = {".git", ".obsidian", ".trash", "附件", "_废纸篓", "90_模板", "99_规则", "00_入口", "10_档案", "20_工作", "30_日志"}
EXTERNAL_SKIP = {".git", ".obsidian", "node_modules", ".workbuddy", "__pycache__",
                 ".venv", "venv", "dist", "build", ".next", "target", ".cache", ".trash"}

CONVERTIBLE = {".docx", ".xlsx", ".pptx", ".txt", ".csv", ".html", ".htm", ".json"}
NEEDS_AI = {".pdf", ".doc", ".xls", ".ppt", ".rtf", ".png", ".jpg", ".jpeg", ".webp", ".bmp"}

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean(s: str) -> str:
    return re.sub(r"[ \t]+", " ", s.replace("\u00a0", " ")).strip()


def md_table(rows: list) -> str:
    rows = [[clean(c or "") for c in r] for r in rows if any((c or "").strip() for c in r)]
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |",
           "|" + "|".join(["---"] * width) + "|"]
    for r in rows[1:]:
        out.append("| " + " | ".join(r) + " |")
    return "\n".join(out)


def docx_to_md(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml")
    root = ET.fromstring(xml)
    body = root.find(f"{W}body")
    blocks = []
    if body is None:
        return ""
    for el in body:
        tag = el.tag.replace(W, "")
        if tag == "p":
            txt = clean("".join(t.text or "" for t in el.iter(f"{W}t")))
            if txt:
                style = el.find(f"{W}pPr/{W}pStyle")
                sv = style.get(f"{W}val", "") if style is not None else ""
                if sv.lower().startswith("heading") or sv in ("1", "2", "3"):
                    lvl = "".join(ch for ch in sv if ch.isdigit()) or "2"
                    blocks.append("#" * min(int(lvl) + 2, 6) + " " + txt)
                else:
                    blocks.append(txt)
        elif tag == "tbl":
            rows = []
            for tr in el.findall(f"{W}tr"):
                cells = []
                for tc in tr.findall(f"{W}tc"):
                    cells.append("".join(t.text or "" for t in tc.iter(f"{W}t")))
                rows.append(cells)
            t = md_table(rows)
            if t:
                blocks.append(t)
    return "\n\n".join(blocks)


def pptx_to_md(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        slides = sorted([n for n in z.namelist()
                         if re.match(r"ppt/slides/slide\d+\.xml$", n)],
                        key=lambda n: int(re.search(r"(\d+)", n).group(1)))
        blocks = []
        for i, name in enumerate(slides, 1):
            root = ET.fromstring(z.read(name))
            texts = [clean(t.text or "") for t in root.iter(f"{A}t")]
            texts = [t for t in texts if t]
            if texts:
                blocks.append(f"### 第 {i} 页\n\n" + "\n\n".join(texts))
    return "\n\n".join(blocks)


def xlsx_to_md(path: Path) -> str:
    try:
        import openpyxl
    except ImportError:
        return _xlsx_fallback(path)
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    blocks = []
    for ws in wb.worksheets:
        rows = []
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i >= XLSX_MAX_ROWS:
                rows.append([f"（已截断，仅显示前 {XLSX_MAX_ROWS} 行，完整数据见原件）"])
                break
            rows.append(["" if c is None else str(c) for c in row])
        t = md_table(rows)
        if t:
            blocks.append(f"### Sheet：{ws.title}\n\n{t}")
    wb.close()
    return "\n\n".join(blocks)


def _xlsx_fallback(path: Path) -> str:
    """无 openpyxl 时的降级：只取 sharedStrings 全文，保证不丢内容。"""
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.endswith("sharedStrings.xml")]
        if not names:
            return "（无 openpyxl，且无法读取共享字符串）"
        root = ET.fromstring(z.read(names[0]))
        vals = [clean(t.text or "") for t in root.iter()
                if t.tag.endswith("}t") and (t.text or "").strip()]
    return "### 共享文本（降级模式）\n\n" + "\n".join(f"- {v}" for v in vals)


def txt_to_md(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8", "utf-8-sig", "gb18030", "utf-16"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="replace")
    if path.suffix.lower() == ".csv":
        rows = [line.split(",") for line in text.splitlines()]
        return md_table(rows)
    if path.suffix.lower() in (".html", ".htm"):
        text = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", text, flags=re.S | re.I)
        text = re.sub(r"<br\s*/?>|</p>|</div>|</h[1-6]>", "\n", text, flags=re.I)
        text = re.sub(r"<[^>]+>", "", text)
        text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return "\n".join(clean(l) for l in text.splitlines())


CONVERTERS = {".docx": docx_to_md, ".pptx": pptx_to_md, ".xlsx": xlsx_to_md,
              ".txt": txt_to_md, ".csv": txt_to_md, ".html": txt_to_md,
              ".htm": txt_to_md, ".json": txt_to_md}


def next_out_id() -> str:
    year = date.today().year
    mx = 0
    for p in OUT_DIR.glob(f"OUT-{year}-*.md"):
        m = re.match(rf"OUT-{year}-(\d{{3}})", p.name)
        if m:
            mx = max(mx, int(m.group(1)))
    return f"OUT-{year}-{mx + 1:03d}"


def load_log() -> dict:
    if LOG.exists():
        try:
            return json.loads(LOG.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"version": 1, "items": {}}


def save_log(log: dict) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")


def outline_of(body: str) -> str:
    heads = [l.strip() for l in body.splitlines() if re.match(r"^#{2,4} ", l)]
    if not heads:
        return "（原文无小标题）"
    return chr(10).join("- " + h.lstrip("# ").strip() for h in heads[:24])


def build_md(title: str, out_id: str, body: str, src_name: str, archived_rel: str,
             method: str, orig_chars: int, truncated: bool, mode: str,
             fulltext_rel: str = "") -> str:
    today = date.today().isoformat()
    summary = clean(f"由 {src_name} 自动收录" + ("（已截断）" if truncated else ""))[:40]
    head = f"""---
type: output
id: {out_id}
title: {title}
status: done
created: {today}
updated: {today}
tags: [待归类]
privacy: internal
source: ai
ai_priority: 3
summary: {summary}
confidence: summarized
origin: {src_name}
converted_by: ingest.py/{method}/{mode}
archived_path: {archived_rel}
---

# {title}

## 背景

由 `ingest.py` 于 {today} 从 `{src_name}` 收录（方式：{method}，深度：{mode}）。机器抽取可能有排版错乱、表格串列，**关键数字与结论以原件为准**。

## 交付物

| 项 | 位置 |
|---|---|
| 原件（权威） | `{archived_rel}` |
| 完整正文 | {("`" + fulltext_rel + "`") if fulltext_rel else "（本文即全文）"} |
| 原文长度 | {orig_chars} 字{("，已截断至 " + str(MAX_CHARS) + " 字") if truncated else ""} |

## 要点

<!-- 待提炼：读完整正文后补 3-5 条结论，每条能在原文找到出处；提炼不出就留空标"需人工提炼"，不许编 -->

## 结构

{outline_of(body)}
"""

    if mode == "full":
        tail = f"""
## 原文

{body}
"""
    else:
        limit = 240 if mode == "card" else 1200
        excerpt = body[:limit]
        more = "" if len(body) <= limit else (
            chr(10) + chr(10) +
            f"> 节选至 {limit} 字。完整正文见 `{fulltext_rel}`，需要细节时读它，不要凭节选下结论。")
        tail = f"""
## 原文节选

{excerpt}{more}
"""

    return head + tail + f"""
---

## 变更记录

- {today} 由 {src_name} 自动收录（source: ai，深度 {mode}）
"""


def collect_targets(argv: list) -> list:
    paths = [Path(a).expanduser() for a in argv if not a.startswith("--")]
    if not paths:
        paths = [ROOT, ROOT / "40_素材"]
    recursive = "--recursive" in argv
    files = []
    for p in paths:
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            it = p.rglob("*") if recursive else p.iterdir()
            for f in it:
                if not f.is_file() or f.name.startswith((".", "~$")):
                    continue
                if any(part in EXTERNAL_SKIP for part in f.relative_to(p).parts):
                    continue
                files.append(f)
    return sorted(set(files))


def main() -> int:
    dry = "--dry-run" in sys.argv
    copy_mode = "--copy" in sys.argv
    mode = "brief"
    for i, a in enumerate(sys.argv):
        if a == "--mode" and i + 1 < len(sys.argv):
            if sys.argv[i + 1] in ("card", "brief", "full"):
                mode = sys.argv[i + 1]
            else:
                print(f"[ingest] 未知 mode: {sys.argv[i + 1]}，回退 brief")
    if mode not in ("card", "brief", "full"):
        mode = "brief"
    days = 0
    for i, a in enumerate(sys.argv):
        if a == "--days" and i + 1 < len(sys.argv):
            try:
                days = int(sys.argv[i + 1])
            except ValueError:
                pass
    cutoff = time.time() - days * 86400 if days else 0
    log = load_log()
    seen = log["items"]
    converted, skipped, needs_ai, ignored, failed = [], [], [], [], []

    for f in collect_targets(sys.argv):
        ext = f.suffix.lower()
        if ext == ".md":
            ignored.append(f.name)
            continue
        if ext in NEEDS_AI:
            needs_ai.append(f)
            continue
        if ext not in CONVERTIBLE:
            ignored.append(f.name)
            continue
        try:
            if cutoff and f.stat().st_mtime < cutoff:
                continue
            h = sha256(f)
            if h in seen:
                skipped.append(f.name)
                continue
            if f.stat().st_size == 0:
                skipped.append(f"{f.name}（空文件）")
                continue
            body = CONVERTERS[ext](f)
            if not body or not body.strip():
                failed.append(f"{f.name}（未提取到文本，可能是扫描件或空文档）")
                continue
            orig_chars = len(re.sub(r"\s", "", body))
            truncated = orig_chars > MAX_CHARS
            if truncated:
                body = body[:MAX_CHARS] + f"\n\n> [!warning] 已截断\n> 完整内容（{orig_chars} 字）见原件，请勿以本稿为准。"
            today = date.today().isoformat()
            safe = re.sub(r'[\\/:*?"<>|]', "_", f.stem)[:40]
            archived = ARCHIVE / f"{today}-{safe}{ext}"
            out_id = next_out_id()
            title = clean(re.sub(r"^\d{4}[-_.]?\d{0,2}[-_.]?\d{0,2}[-_ ]?", "", f.stem)) or safe
            md_path = OUT_DIR / f"{out_id} {title}.md"
            full_rel = "" if mode == "full" else f"40_素材/_原文/{out_id}.txt"
            md = build_md(title, out_id, body, f.name,
                          (Path("40_素材/附件") / archived.name).as_posix(),
                          ext.lstrip("."), orig_chars, truncated, mode, full_rel)
            if dry:
                converted.append(f"{f.name} -> {md_path.name}（dry-run）")
                continue
            ARCHIVE.mkdir(parents=True, exist_ok=True)
            if copy_mode:
                shutil.copy2(str(f), str(archived))
            else:
                shutil.move(str(f), str(archived))
            md_path.write_text(md, encoding="utf-8")
            if mode != "full":
                FULLTEXT.mkdir(parents=True, exist_ok=True)
                (FULLTEXT / f"{out_id}.txt").write_text(
                    f"来源：{f.name}\n收录：{today}\n深度：{mode}\n{'-' * 40}\n\n{body}",
                    encoding="utf-8")
            seen[h] = {"src": f.name, "src_path": str(f),
                       "archived": (Path("40_素材/附件") / archived.name).as_posix(),
                       "md": f"20_工作/成果/{md_path.name}", "method": ext.lstrip("."),
                       "chars": orig_chars, "at": today, "original_kept": copy_mode,
                       "mode": mode, "fulltext": full_rel}
            converted.append(f"{f.name} -> {md_path.name}")
        except Exception as e:  # noqa: BLE001
            failed.append(f"{f.name}（{type(e).__name__}: {e}）")

    if not dry:
        save_log(log)

    print(f"[ingest] 收录 {len(converted)}（深度 {mode}）/ 重复跳过 {len(skipped)} / 需 AI 处理 {len(needs_ai)} / 失败 {len(failed)}")
    for x in converted:
        print("  ok   ", x)
    for x in skipped:
        print("  skip ", x)
    shown = needs_ai[:8]
    for x in shown:
        print("  ai   ", x.name, "-> 需用 PDF/OCR 能力提炼后写入 20_工作/成果")
    if len(needs_ai) > len(shown):
        print(f"  ai    ……另有 {len(needs_ai) - len(shown)} 个同类文件未逐条列出")
    for x in failed:
        print("  fail ", x)
    if dry:
        print("（dry-run，未落盘）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
