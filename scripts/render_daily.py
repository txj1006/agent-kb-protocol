# -*- coding: utf-8 -*-
"""每日整理报告渲染器：把 30_日志/整理报告/_history.json 渲染成单文件 HTML。

用法：
  python scripts/render_daily.py            # 渲染最新一条到 00_入口/每日整理.html
  python scripts/render_daily.py --date 2026-12-14
产物：
  00_入口/每日整理.html（今日，覆盖写）
  30_日志/整理报告/YYYY-MM-DD.html（归档）
"""
import json
import sys
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HISTORY = ROOT / "30_日志" / "整理报告" / "_history.json"
OUT_LATEST = ROOT / "00_入口" / "每日整理.html"
OUT_ARCHIVE_DIR = ROOT / "30_日志" / "整理报告"


def esc(x):
    return html.escape(str(x or ""), quote=True)


def load_history():
    if not HISTORY.exists():
        return []
    data = json.loads(HISTORY.read_text(encoding="utf-8"))
    days = data.get("days", []) if isinstance(data, dict) else data
    return sorted(days, key=lambda d: d.get("date", ""))


def stat_tile(label, value, alert=False, zero=False):
    cls = "tile" + (" alert" if alert else "") + (" zero" if zero else "")
    return f'<div class="{cls}"><div class="num">{esc(value)}</div><div class="lbl">{esc(label)}</div></div>'


CSS = """
/* 可选：在此引入本地字体。留空则使用系统字体栈。 */
:root{--ink:#1c2430;--mute:#7a8696;--line:#e6e9ee;--bg:#f5f6f8;--card:#ffffff;--brand:#1f5fbf;--warn:#b45309;--warnbg:#fff7e6;--ok:#1a7f4b;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"Noto Sans SC","Microsoft YaHei",system-ui,sans-serif;line-height:1.62;font-size:15px}
.wrap{max-width:880px;margin:0 auto;padding:28px 22px 48px}
header{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap;margin-bottom:14px}
.daterow{display:flex;align-items:baseline;gap:12px}
.date{font-family:"Smiley Sans","Noto Sans SC",sans-serif;font-size:34px;letter-spacing:.5px}
.wk{color:var(--mute);font-size:14px}
.auto-tag{font-size:12px;color:var(--mute);border:1px solid var(--line);border-radius:999px;padding:2px 10px;background:#fff}
.headline{background:var(--brand);color:#fff;border-radius:10px;padding:14px 18px;font-size:16px;font-weight:500;margin-bottom:16px}
.headline .lab{opacity:.75;font-size:12px;margin-right:8px;letter-spacing:1px}
.stats{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-bottom:22px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.tile .num{font-size:24px;font-weight:700;line-height:1.2}
.tile .lbl{font-size:12px;color:var(--mute);margin-top:2px}
.tile.zero .num{color:#b8c0cc}
.tile.alert{border-color:#f3d9a4;background:var(--warnbg)}
.tile.alert .num{color:var(--warn)}
section{margin-bottom:22px}
h2{font-size:14px;letter-spacing:1px;color:var(--mute);font-weight:600;margin:0 0 10px;display:flex;align-items:center;gap:8px}
h2::before{content:"";width:4px;height:14px;background:var(--brand);border-radius:2px;display:inline-block}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin-bottom:10px}
.card .ttl{font-weight:600;font-size:15px;margin-bottom:2px}
.tagline{display:flex;gap:6px;flex-wrap:wrap;margin:4px 0 8px}
.tag{font-size:11px;padding:1px 8px;border-radius:999px;background:#eef3fb;color:var(--brand)}
.tag.gray{background:#f1f3f6;color:var(--mute)}
.gist{color:#44506a;font-size:14px;margin-bottom:6px}
ul.pts{margin:6px 0 0;padding-left:0;list-style:none}
ul.pts li{position:relative;padding-left:16px;margin:3px 0;font-size:14px}
ul.pts li::before{content:"";position:absolute;left:2px;top:.72em;width:5px;height:5px;border-radius:50%;background:#9db6e3}
.empty{background:var(--card);border:1px dashed var(--line);border-radius:10px;padding:16px;color:var(--mute);font-size:14px}
ol.todo{margin:0;padding-left:0;list-style:none;counter-reset:t}
ol.todo li{counter-increment:t;position:relative;padding:8px 12px 8px 36px;background:var(--card);border:1px solid var(--line);border-radius:8px;margin-bottom:6px;font-size:14px}
ol.todo li::before{content:counter(t);position:absolute;left:12px;top:9px;width:16px;height:16px;border-radius:50%;background:var(--brand);color:#fff;font-size:11px;text-align:center;line-height:16px}
.why{color:var(--mute);font-size:13px;margin-top:1px}
.watch{background:var(--warnbg);border:1px solid #f3d9a4;border-radius:10px;padding:10px 14px;font-size:14px;color:#7c4a03}
.watch ul{margin:4px 0 0;padding-left:18px}
table.trend{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden;font-size:13px}
table.trend th,table.trend td{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left}
table.trend th{color:var(--mute);font-weight:500;background:#fafbfc}
table.trend tr:last-child td{border-bottom:none}
table.trend tr.cur td{font-weight:600;background:#f2f7ff}
.bar{display:inline-block;height:6px;border-radius:3px;background:#b9cdf0;vertical-align:middle;margin-right:6px}
footer{margin-top:26px;color:var(--mute);font-size:12px;border-top:1px solid var(--line);padding-top:10px;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}
@media (max-width:640px){.stats{grid-template-columns:repeat(3,1fr)}.date{font-size:26px}}
@media print{body{background:#fff}.wrap{padding:0}.card,.tile,table.trend{break-inside:avoid}}
"""


def render(day, days):
    date = day.get("date", "")
    wk = day.get("weekday", "")
    run_id = day.get("run_id", f"auto-{date.replace('-', '')}")
    s = day.get("stats", {})
    tiles = "".join([
        stat_tile("收录成果", s.get("收录", 0), zero=(s.get("收录", 0) == 0)),
        stat_tile("归位", s.get("归位", 0), zero=(s.get("归位", 0) == 0)),
        stat_tile("提炼要点", s.get("提炼", 0), zero=(s.get("提炼", 0) == 0)),
        stat_tile("待确认新增", s.get("待确认新增", 0)),
        stat_tile("体检告警", s.get("告警", 0), alert=(s.get("告警", 0) > 0)),
        stat_tile("体检错误", s.get("错误", 0), alert=(s.get("错误", 0) > 0)),
    ])

    picked_html = []
    for p in day.get("picked", []) or []:
        tags = []
        if p.get("type"):
            tags.append(f'<span class="tag">{esc(p["type"])}</span>')
        if p.get("id"):
            tags.append(f'<span class="tag gray">{esc(p["id"])}</span>')
        pts = "".join(f"<li>{esc(x)}</li>" for x in (p.get("points") or []))
        picked_html.append(
            '<div class="card">'
            f'<div class="ttl">{esc(p.get("title"))}</div>'
            + (f'<div class="tagline">{"".join(tags)}</div>' if tags else "")
            + (f'<div class="gist">{esc(p.get("gist"))}</div>' if p.get("gist") else "")
            + (f'<ul class="pts">{pts}</ul>' if pts else "")
            + "</div>"
        )
    if not picked_html:
        picked_html.append('<div class="empty">今日没有新收录的成果——零成果维护轮，库里东西没变，跳过。</div>')
    picked_block = "".join(picked_html)

    facts = day.get("facts") or []
    facts_block = ""
    if facts:
        facts_block = "<section><h2>其他整理结果（补漏 / 修正）</h2><div class=\"card\"><ul class=\"pts\">" + \
            "".join(f"<li>{esc(x)}</li>" for x in facts) + "</ul></div></section>"

    todos = day.get("todos") or []
    todo_block = ""
    if todos:
        items = []
        for t in todos:
            if isinstance(t, dict):
                items.append(f'<li>{esc(t.get("text"))}' + (f'<div class="why">{esc(t.get("why"))}</div>' if t.get("why") else "") + "</li>")
            else:
                items.append(f"<li>{esc(t)}</li>")
        todo_block = "<section><h2>要你拍板 / 明日</h2><ol class=\"todo\">" + "".join(items) + "</ol></section>"

    watching = day.get("watching") or []
    watch_block = ""
    if watching:
        watch_block = "<section><h2>一直挂着的（连续未闭合）</h2><div class=\"watch\"><ul>" + \
            "".join(f"<li>{esc(x)}</li>" for x in watching) + "</ul></div></section>"

    # 近 7 日趋势
    recent = days[-7:]
    max_v = max([d.get("stats", {}).get("收录", 0) for d in recent] + [1])
    rows = []
    for d in recent:
        ds = d.get("stats", {})
        w = int(ds.get("收录", 0) / max_v * 90)
        cur = ' class="cur"' if d.get("date") == date else ""
        rows.append(
            f"<tr{cur}><td>{esc(d.get('date'))} {esc(d.get('weekday',''))}</td>"
            f"<td><span class=\"bar\" style=\"width:{w}px\"></span>{ds.get('收录',0)} 份</td>"
            f"<td>{ds.get('提炼',0)} 条</td><td>{ds.get('待确认新增',0)}</td><td>{ds.get('告警',0)}</td></tr>"
        )
    trend_block = (
        "<section><h2>近 7 日态势</h2><table class=\"trend\"><thead><tr>"
        "<th>日期</th><th>收录</th><th>提炼要点</th><th>待确认新增</th><th>告警</th></tr></thead><tbody>"
        + "".join(rows) + "</tbody></table></section>"
    )

    foot_left = f"数据源：30_日志/日报/{esc(date)}.md ｜ run: {esc(run_id)}"
    links = day.get("links") or []
    foot_right = " ｜ ".join(esc(l) for l in links) if links else ""

    body = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>每日整理 · {esc(date)}</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="daterow"><div class="date">{esc(date)}</div><div class="wk">{esc(wk)} 每日整理</div></div>
    <div class="auto-tag">自动任务 22:00</div>
  </header>
  <div class="headline"><span class="lab">一句话</span>{esc(day.get("headline", ""))}</div>
  <div class="stats">{tiles}</div>
  <section><h2>今日归纳了什么</h2>{picked_block}</section>
  {facts_block}
  {todo_block}
  {watch_block}
  {trend_block}
  <footer><div>{foot_left}</div><div>{foot_right}</div></footer>
</div>
</body>
</html>"""
    return body


def main():
    days = load_history()
    if not days:
        print("ERROR: 无历史数据", HISTORY)
        return 1
    target = None
    if "--date" in sys.argv:
        d = sys.argv[sys.argv.index("--date") + 1]
        target = next((x for x in days if x.get("date") == d), None)
    if target is None:
        target = days[-1]
    html_text = render(target, days)
    OUT_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    arch = OUT_ARCHIVE_DIR / f"{target['date']}.html"
    arch.write_text(html_text, encoding="utf-8")
    # 只有渲染最新一天时才覆盖「今日」入口，--date 回看历史不覆盖
    if target is days[-1]:
        OUT_LATEST.write_text(html_text, encoding="utf-8")
        print(f"OK {target['date']} -> {OUT_LATEST}")
    else:
        print(f"OK {target['date']} -> {arch}（历史日，未覆盖今日入口）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
