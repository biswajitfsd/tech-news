"""Turn the daily digests in news/ into a static card-view site in site/.

New days have news/YYYY-MM-DD.json (with images and descriptions). Older
days only have the Markdown digest, which is parsed into the same shape so
every day renders with the same card layout.
"""
from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NEWS = ROOT / "news"
SITE = ROOT / "site"
LINK = re.compile(r"^- \[(.+?)\]\((\S+?)\)(?: — (\d\d:\d\d) UTC)?$")
e = html.escape

SOURCE_COLORS = {
    "Hacker News": "#ff6600",
    "TechCrunch": "#0a9e01",
    "The Verge": "#e2127a",
    "Ars Technica": "#ff4e00",
    "Wired": "#737373",
    "Engadget": "#7b1fa2",
}

CSS = """
:root{--bg:#f5f5f4;--card:#ffffff;--fg:#1c1917;--muted:#78716c;--line:#e7e5e4;--accent:#2563eb;--chip:#e7e5e4;--chip-on:#1c1917;--chip-on-fg:#fafaf9;--shadow:0 1px 2px rgba(0,0,0,.06),0 4px 16px rgba(0,0,0,.04)}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#0c0a09;--card:#1c1917;--fg:#e7e5e4;--muted:#a8a29e;--line:#292524;--accent:#60a5fa;--chip:#292524;--chip-on:#e7e5e4;--chip-on-fg:#1c1917;--shadow:none}}
:root[data-theme="dark"]{--bg:#0c0a09;--card:#1c1917;--fg:#e7e5e4;--muted:#a8a29e;--line:#292524;--accent:#60a5fa;--chip:#292524;--chip-on:#e7e5e4;--chip-on-fg:#1c1917;--shadow:none}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1200px;margin:0 auto;padding:24px 16px 64px}
a{color:var(--accent);text-decoration:none}
header{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:8px 24px;margin-bottom:8px}
header nav{display:flex;gap:16px;font-size:14px}
h1{font-size:28px;margin:0;letter-spacing:-.01em}
.meta{color:var(--muted);font-size:14px;margin:4px 0 16px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 8px}
.chip{border:0;background:var(--chip);color:var(--fg);padding:6px 12px;border-radius:999px;font:inherit;font-size:13px;cursor:pointer}
.chip[aria-pressed="true"]{background:var(--chip-on);color:var(--chip-on-fg)}
h2{font-size:18px;margin:32px 0 12px;display:flex;align-items:center;gap:8px}
h2 .dot{width:10px;height:10px;border-radius:50%;background:var(--src)}
h2 .count{color:var(--muted);font-weight:400;font-size:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;display:flex;flex-direction:column;box-shadow:var(--shadow);transition:transform .15s ease,box-shadow .15s ease}
.card:hover{transform:translateY(-2px)}
.thumb{display:block;aspect-ratio:16/9;background:color-mix(in srgb,var(--src) 14%,var(--card));position:relative;overflow:hidden;border-bottom:1px solid var(--line)}
.thumb img{width:100%;height:100%;object-fit:cover;display:block;background:var(--card)}
.thumb .ph{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:var(--src);font-weight:700;font-size:28px;opacity:.55;letter-spacing:.04em}
.thumb img+.ph{display:none}
.body{padding:12px 14px 14px;display:flex;flex-direction:column;gap:6px;flex:1}
.src{display:flex;justify-content:space-between;gap:8px;font-size:12px;color:var(--muted)}
.src b{color:var(--src);font-weight:600}
.card h3{font-size:16px;line-height:1.35;margin:0}
.card h3 a{color:var(--fg)}
.card h3 a:hover{color:var(--accent)}
.card p{margin:0;color:var(--muted);font-size:14px;display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden}
.card .more{margin-top:auto;padding-top:4px;font-size:13px}
.note{color:var(--muted);font-size:14px;margin-top:32px}
.archive{list-style:none;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:12px}
.archive a{display:block;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;color:var(--fg)}
.archive a span{display:block;color:var(--muted);font-size:13px}
.hidden{display:none}
@media (max-width:480px){h1{font-size:22px}.grid{grid-template-columns:1fr}}
"""

JS = """
document.querySelectorAll('time[datetime]').forEach(function(t){
  var d=new Date(t.getAttribute('datetime'));
  if(!isNaN(d)) t.textContent=d.toLocaleString([], {month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'});
});
var chips=document.querySelectorAll('.chip');
chips.forEach(function(c){c.addEventListener('click',function(){
  var f=c.dataset.filter;
  chips.forEach(function(x){x.setAttribute('aria-pressed',String(x===c));});
  document.querySelectorAll('section[data-source]').forEach(function(s){
    s.classList.toggle('hidden', f!=='all' && s.dataset.source!==f);
  });
});});
"""


def page(title: str, body: str, prefix: str = "") -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>{e(title)}</title>
<link rel="stylesheet" href="{prefix}style.css"></head>
<body><main>
{body}
</main><script src="{prefix}app.js"></script></body></html>
"""


def load_day(json_path: Path | None, md_path: Path | None) -> dict:
    if json_path and json_path.exists():
        return json.loads(json_path.read_text(encoding="utf-8"))
    # Older Markdown-only day → same shape, without images/descriptions.
    day = md_path.stem
    data = {"date": day, "sections": [], "failed_feeds": [], "window_start": "", "generated": ""}
    sec = None
    for line in md_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            name = line[3:].replace(" (front page)", "")
            sec = None if name == "Feeds that failed" else {"source": name, "stories": []}
            if sec:
                data["sections"].append(sec)
        elif (m := LINK.match(line)) and sec is not None:
            title, link, hhmm = m.groups()
            sec["stories"].append({
                "title": title, "link": link, "comments": "", "description": "", "image": "",
                "date": f"{day}T{hhmm}:00Z" if hhmm else "",
            })
    return data


def card(s: dict, source: str) -> str:
    initials = "".join(w[0] for w in source.split()[:2]).upper()
    img = (f'<img src="{e(s["image"])}" alt="" loading="lazy" referrerpolicy="no-referrer" '
           f'onerror="this.remove()">') if s.get("image") else ""
    when = f'<time datetime="{e(s["date"])}">{e(s["date"][11:16])} UTC</time>' if s.get("date") else ""
    desc = f'<p>{e(s["description"])}</p>' if s.get("description") else ""
    comments = (f'<a class="more" href="{e(s["comments"])}" target="_blank" rel="noopener">Discussion →</a>'
                if s.get("comments") else "")
    return f"""<article class="card">
<a class="thumb" href="{e(s["link"])}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true">{img}<span class="ph">{e(initials)}</span></a>
<div class="body"><div class="src"><b>{e(source)}</b>{when}</div>
<h3><a href="{e(s["link"])}" target="_blank" rel="noopener">{e(s["title"])}</a></h3>
{desc}{comments}</div></article>"""


def render_day(data: dict, prefix: str) -> str:
    sections = data["sections"]
    total = sum(len(s["stories"]) for s in sections)
    chips = ['<button class="chip" data-filter="all" aria-pressed="true">All</button>'] + [
        f'<button class="chip" data-filter="{e(s["source"])}" aria-pressed="false">{e(s["source"])}</button>'
        for s in sections
    ]
    out = [
        f'<header><h1>Tech News · {e(data["date"])}</h1>'
        f'<nav><a href="{prefix}index.html">Latest</a><a href="{prefix}archive.html">Archive</a></nav></header>',
        f'<p class="meta">{total} stories from the last 24 hours</p>',
        f'<div class="chips">{"".join(chips)}</div>',
    ]
    for s in sections:
        color = SOURCE_COLORS.get(s["source"], "#57534e")
        cards = "\n".join(card(st, s["source"]) for st in s["stories"])
        out.append(
            f'<section data-source="{e(s["source"])}" style="--src:{color}">'
            f'<h2><span class="dot"></span>{e(s["source"])} <span class="count">{len(s["stories"])}</span></h2>'
            f'<div class="grid">{cards}</div></section>'
        )
    if data.get("failed_feeds"):
        out.append(f'<p class="note">Feeds that failed: {e("; ".join(data["failed_feeds"]))}</p>')
    return "\n".join(out)


def main() -> None:
    if SITE.exists():
        shutil.rmtree(SITE)
    (SITE / "days").mkdir(parents=True)
    (SITE / "style.css").write_text(CSS, encoding="utf-8")
    (SITE / "app.js").write_text(JS, encoding="utf-8")
    (SITE / ".nojekyll").write_text("", encoding="utf-8")

    stems = sorted({p.stem for p in NEWS.glob("*.md")} | {p.stem for p in NEWS.glob("*.json")}, reverse=True)
    days = [load_day(NEWS / f"{d}.json", NEWS / f"{d}.md") for d in stems]

    for data in days:
        (SITE / "days" / f"{data['date']}.html").write_text(
            page(f"Tech News {data['date']}", render_day(data, "../"), "../"), encoding="utf-8")

    latest = render_day(days[0], "") if days else "<h1>Tech News</h1><p class='meta'>No digests yet.</p>"
    (SITE / "index.html").write_text(page("Tech News", latest), encoding="utf-8")

    items = "\n".join(
        f'<li><a href="days/{d["date"]}.html">{d["date"]}'
        f'<span>{sum(len(s["stories"]) for s in d["sections"])} stories</span></a></li>'
        for d in days
    )
    archive = (f'<header><h1>Archive</h1><nav><a href="index.html">Latest</a><a href="archive.html">Archive</a></nav></header>'
               f'<p class="meta">{len(days)} daily digests</p><ul class="archive">{items}</ul>')
    (SITE / "archive.html").write_text(page("Tech News — Archive", archive), encoding="utf-8")
    print(f"Built site with {len(days)} day(s).")


if __name__ == "__main__":
    main()
