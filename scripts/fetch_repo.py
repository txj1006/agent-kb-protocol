#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键拉取 GitHub 仓库（解决本机 git clone 失败 + Windows 软链权限问题）

用法:
  python scripts/fetch_repo.py owner/repo
  python scripts/fetch_repo.py owner/repo --branch master
  python fetch_repo.py https://github.com/owner/repo --out /tmp/ref

行为:
  1. 先试 refs/heads/main，404 再试 master，都不行再试指定分支
  2. 用 Python tarfile 解压，跳过符号链接（Windows 无权限）
  3. 解压到 <out>/<repo>，打印结构与 md 数量，供快速判断值不值得看
  4. 不删旧目录：目标已存在则改用 <repo>-2 之类，不覆盖
"""
import argparse
import io
import shutil
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_OUT = Path("./_ref")


def parse_repo(s: str) -> tuple:
    s = s.strip().rstrip("/")
    if s.startswith("http"):
        parts = [p for p in s.split("/") if p]
        if len(parts) < 2:
            raise ValueError(f"看不懂的地址: {s}")
        idx = parts.index("github.com") if "github.com" in parts else -2
        return parts[idx + 1], parts[idx + 2]
    if "/" not in s:
        raise ValueError("请用 owner/repo 的形式")
    o, r = s.split("/", 1)
    return o, r


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "kb-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def extract(data: bytes, dest: Path) -> int:
    n = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
        members = [m for m in t.getmembers() if m.isfile() or m.isdir()]
        try:
            t.extractall(dest, members=members, filter="data")
        except TypeError:
            t.extractall(dest, members=members)
        n = len(members)
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--branch")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    a = ap.parse_args()

    try:
        owner, name = parse_repo(a.repo)
    except ValueError as e:
        print("错误:", e); return 2

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    dest = out / name
    i = 2
    while dest.exists():
        dest = out / f"{name}-{i}"
        i += 1

    branches = [a.branch] if a.branch else ["main", "master"]
    data, used = None, None
    for b in branches:
        url = f"https://codeload.github.com/{owner}/{name}/tar.gz/refs/heads/{b}"
        try:
            data = fetch(url)
            used = b
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            print(f"HTTP {e.code}: {url}"); return 1
        except Exception as e:  # noqa: BLE001
            print(f"下载失败（{type(e).__name__}: {e}）"); return 1

    if data is None:
        print(f"找不到分支：{', '.join(branches)}（可加 --branch 指定）"); return 1

    n = extract(data, dest)
    root = next((p for p in dest.iterdir() if p.is_dir()), dest)
    mds = list(root.rglob("*.md"))
    print(f"[fetch] {owner}/{name}@{used} -> {dest}")
    print(f"        文件 {n} 个，Markdown {len(mds)} 篇，体积 {len(data)/1024:.0f} KB")
    tops = sorted([p.name for p in root.iterdir()])[:12]
    print("        顶层:", "  ".join(tops))
    if mds[:5]:
        print("        重点 markdown:")
        for m in sorted(mds, key=lambda x: len(x.parts))[:5]:
            print("         -", m.relative_to(root).as_posix())
    print(f"\n看完可删：rm -rf \"{dest}\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())
