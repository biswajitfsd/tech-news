"""Turn the daily digests in news/ into a static site in site/.

Design: a morning newspaper front page. Masthead with edition number and
dateline, one lead story above the fold, then each source as a "desk" in
ruled columns. Paper + ink palette, one press-red accent, borders-only depth.

New days have news/YYYY-MM-DD.json (images, descriptions). Older days only
have the Markdown digest; it is parsed into the same shape, and stories
without an image render as text-only briefs.
"""
from __future__ import annotations

import datetime as dt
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

FONTS = ("https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400..700;1,6..72,400"
         "&family=IBM+Plex+Sans:wght@400;500;600&display=swap")

CSS = """
/* Paper & ink. Borders-only depth: hairline column rules, no shadows. */
:root{
  --paper:#f7f4ee; --paper-raised:#fbf9f5; --paper-sunken:#efebe3;
  --ink:#1a1714; --ink-2:#4a443d; --ink-3:#6f675e; --ink-4:#8f877d;
  --rule-subtle:rgba(26,23,20,.08); --rule:rgba(26,23,20,.14); --rule-strong:rgba(26,23,20,.32); --rule-heavy:#1a1714;
  --press:#b3261e; --press-ink:#fff; --focus:#b3261e;
  --serif:"Newsreader",Georgia,"Times New Roman",serif;
  --sans:"IBM Plex Sans",system-ui,-apple-system,"Segoe UI",sans-serif;
  --s1:4px;--s2:8px;--s3:12px;--s4:16px;--s5:24px;--s6:32px;--s7:48px;--s8:64px;
  --ease:cubic-bezier(.2,.7,.2,1);
  color-scheme:light;
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --paper:#141210; --paper-raised:#1a1815; --paper-sunken:#100e0c;
  --ink:#ece6dc; --ink-2:#c4bcb0; --ink-3:#9a9186; --ink-4:#7a7268;
  --rule-subtle:rgba(236,230,220,.07); --rule:rgba(236,230,220,.13); --rule-strong:rgba(236,230,220,.28); --rule-heavy:#ece6dc;
  --press:#e5675d; --press-ink:#141210; --focus:#e5675d; color-scheme:dark;
}}
:root[data-theme="dark"]{
  --paper:#141210; --paper-raised:#1a1815; --paper-sunken:#100e0c;
  --ink:#ece6dc; --ink-2:#c4bcb0; --ink-3:#9a9186; --ink-4:#7a7268;
  --rule-subtle:rgba(236,230,220,.07); --rule:rgba(236,230,220,.13); --rule-strong:rgba(236,230,220,.28); --rule-heavy:#ece6dc;
  --press:#e5675d; --press-ink:#141210; --focus:#e5675d; color-scheme:dark;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);font:400 15px/1.55 var(--sans);font-feature-settings:"kern"}
main{max-width:1180px;margin:0 auto;padding:var(--s5) var(--s4) var(--s8)}
a{color:inherit;text-decoration:none}
a:focus-visible,button:focus-visible{outline:2px solid var(--focus);outline-offset:3px;border-radius:2px}
.skip{position:absolute;left:-999px}.skip:focus{left:var(--s4);top:var(--s4);background:var(--paper-raised);padding:var(--s2) var(--s3)}

/* Masthead — the signature */
.masthead{text-align:center;padding-bottom:var(--s3);border-bottom:3px double var(--rule-heavy)}
.ears{display:flex;justify-content:space-between;align-items:center;gap:var(--s4);font:500 11px/1 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--ink-3);padding-bottom:var(--s3);border-bottom:1px solid var(--rule)}
.ears nav{display:flex;gap:var(--s4)}
.ears a{padding:var(--s2) 0}
.ears a:hover,.ears a[aria-current="page"]{color:var(--ink)}
.ears a[aria-current="page"]{box-shadow:inset 0 -1px 0 var(--press)}
.title{font:700 clamp(40px,8vw,84px)/1 var(--serif);letter-spacing:-.025em;margin:var(--s4) 0 var(--s2);font-variation-settings:"opsz" 72}
.title a:hover{color:var(--ink)}
.dateline{display:flex;justify-content:center;flex-wrap:wrap;gap:var(--s2) var(--s4);font:500 12px/1.4 var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--ink-2)}
.dateline span+span::before{content:"·";margin-right:var(--s4);color:var(--ink-4)}

/* Desk filter */
.desks{display:flex;flex-wrap:wrap;justify-content:center;gap:var(--s1) var(--s2);padding:var(--s3) 0;border-bottom:1px solid var(--rule);margin-bottom:var(--s6)}
.desk-btn{appearance:none;border:0;background:none;color:var(--ink-3);font:500 13px/1 var(--sans);letter-spacing:.02em;min-height:36px;padding:0 var(--s3);border-radius:999px;cursor:pointer;transition:color .15s var(--ease),background-color .15s var(--ease)}
.desk-btn:hover{color:var(--ink);background:var(--paper-sunken)}
.desk-btn[aria-pressed="true"]{color:var(--press-ink);background:var(--press)}
.desk-btn .n{font-variant-numeric:tabular-nums;opacity:.7;margin-left:var(--s1)}
@media (pointer:coarse){.desk-btn{min-height:44px}}

/* Kicker: SOURCE · time */
.kicker{display:flex;gap:var(--s2);align-items:baseline;font:600 11px/1.2 var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--press)}
.kicker time{color:var(--ink-4);font-weight:500;letter-spacing:.04em;font-variant-numeric:tabular-nums}

/* Lead story, above the fold */
.lead{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:var(--s6);padding-bottom:var(--s6);margin-bottom:var(--s6);border-bottom:1px solid var(--rule-strong)}
.lead .fig{aspect-ratio:3/2}
.lead.solo{grid-template-columns:1fr;max-width:760px;margin-left:auto;margin-right:auto;text-align:center}
.lead.solo .kicker{justify-content:center}.lead.solo .thread{align-self:center}
.lead .copy{display:flex;flex-direction:column;justify-content:center;gap:var(--s3)}
.lead h2{font:600 clamp(28px,3.4vw,42px)/1.1 var(--serif);letter-spacing:-.015em;margin:0;text-wrap:balance}
.lead p{font:400 18px/1.55 var(--serif);color:var(--ink-2);margin:0}

/* Figures: sunken paper while loading, image fades in */
.fig{display:block;aspect-ratio:16/10;background:var(--paper-sunken);overflow:hidden;border-radius:2px}
.fig img{width:100%;height:100%;object-fit:cover;display:block;opacity:0;transition:opacity .25s var(--ease),transform .4s var(--ease)}
.fig img.ok{opacity:1}
a.fig:hover img{transform:scale(1.02)}

/* Desks (sections) */
.desk{margin-bottom:var(--s7)}
.desk-head{display:flex;align-items:baseline;justify-content:space-between;border-top:2px solid var(--rule-heavy);padding-top:var(--s2);margin-bottom:var(--s5)}
.desk-head h2{font:700 22px/1.2 var(--serif);margin:0;letter-spacing:-.01em}
.desk-head span{font:500 12px/1 var(--sans);color:var(--ink-3);font-variant-numeric:tabular-nums;letter-spacing:.04em}
.cols{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));column-gap:var(--s5);row-gap:var(--s6);align-items:start}

/* Story */
.story{display:flex;flex-direction:column;gap:var(--s2);padding-top:var(--s4);border-top:1px solid var(--rule)}
.story .fig{margin-bottom:var(--s1)}
.story h3{font:600 19px/1.25 var(--serif);letter-spacing:-.005em;margin:0;text-wrap:pretty}
.story h3 a,.lead h2 a{background:linear-gradient(var(--press),var(--press)) 0 100%/0 1px no-repeat;transition:background-size .2s var(--ease)}
.story h3 a:hover,.lead h2 a:hover{background-size:100% 1px}
.story p{margin:0;color:var(--ink-3);font-size:14px;line-height:1.55;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.story.brief h3{font-size:17px}
.story.brief{border-top-style:dotted}
.thread{font:500 12px/1 var(--sans);color:var(--ink-3);letter-spacing:.02em;padding:var(--s2) 0;align-self:flex-start}
.thread:hover{color:var(--press)}

.note{color:var(--ink-3);font-size:13px;border-top:1px solid var(--rule);padding-top:var(--s3)}
.empty{text-align:center;color:var(--ink-3);font:italic 400 20px/1.5 var(--serif);padding:var(--s8) 0}
.hidden{display:none!important}

/* Archive: an index of past editions */
.index{list-style:none;margin:0;padding:0}
.index li{border-bottom:1px solid var(--rule)}
.index a{display:grid;grid-template-columns:150px 1fr auto;gap:var(--s5);align-items:baseline;padding:var(--s4) 0}
.index .d{font:600 18px/1.2 var(--serif)}
.index .h{color:var(--ink-2);font:400 16px/1.4 var(--serif);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.index .c{font:500 12px/1 var(--sans);color:var(--ink-3);font-variant-numeric:tabular-nums;letter-spacing:.04em}
.index a:hover .h{color:var(--ink)}
.index a:hover .d{color:var(--press)}

/* Reading list: a ruled, numbered index of engineering blogs */
.intro{max-width:680px;margin:var(--s6) auto var(--s6);text-align:center;font:400 18px/1.55 var(--serif);color:var(--ink-2);text-wrap:pretty}
.intro small{display:block;margin-top:var(--s2);font:500 12px/1.4 var(--sans);letter-spacing:.04em;color:var(--ink-3)}
.reading{list-style:none;margin:0 auto;padding:0;max-width:860px;border-top:2px solid var(--rule-heavy)}
.reading li{display:grid;grid-template-columns:48px 1fr auto;gap:var(--s2) var(--s5);align-items:baseline;padding:var(--s4) 0;border-bottom:1px solid var(--rule)}
.reading .no{font:600 22px/1 var(--serif);color:var(--ink-4);font-variant-numeric:tabular-nums}
.reading .copy{display:flex;flex-direction:column;gap:var(--s1);min-width:0}
.reading h3{font:600 21px/1.25 var(--serif);letter-spacing:-.005em;margin:0}
.reading h3 a{background:linear-gradient(var(--press),var(--press)) 0 100%/0 1px no-repeat;transition:background-size .2s var(--ease)}
.reading h3 a:hover{background-size:100% 1px}
.reading p{margin:0;color:var(--ink-3);font-size:14px}
.reading .stat{font:500 12px/1.2 var(--sans);letter-spacing:.04em;color:var(--ink-2);font-variant-numeric:tabular-nums;white-space:nowrap;border:1px solid var(--rule-strong);padding:var(--s1) var(--s2);border-radius:2px}
.reading .start .no{color:var(--press)}
.reading .flag{font:600 11px/1.2 var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--press)}

footer{margin-top:var(--s7);padding-top:var(--s3);border-top:3px double var(--rule-heavy);font:500 12px/1.5 var(--sans);color:var(--ink-3);text-align:center}

@media (max-width:760px){
  .lead{grid-template-columns:1fr;gap:var(--s4)}
  .ears .edition{display:none}
  .index a{grid-template-columns:1fr auto}.index .h{grid-column:1/-1;white-space:normal}
  .reading li{grid-template-columns:36px 1fr}.reading .stat{grid-column:2;justify-self:start}
}
@media (max-width:480px){
  .cols{grid-template-columns:1fr}
  .dateline span:nth-child(n+3){display:none}
  .desks{flex-wrap:nowrap;justify-content:flex-start;overflow-x:auto;scrollbar-width:none;margin-left:calc(-1*var(--s4));margin-right:calc(-1*var(--s4));padding-left:var(--s4);padding-right:var(--s4)}
  .desks::-webkit-scrollbar{display:none}
  .desk-btn{flex:none}
}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important}}
"""

JS = """
(function(){
  function fmt(d,o){try{return d.toLocaleString([],o)}catch(_){return ''}}
  document.querySelectorAll('time[datetime]').forEach(function(t){
    var d=new Date(t.getAttribute('datetime')); if(isNaN(d)) return;
    t.textContent=fmt(d,{hour:'numeric',minute:'2-digit'});
    t.title=fmt(d,{dateStyle:'full',timeStyle:'short'});
  });
  document.querySelectorAll('.fig img').forEach(function(img){
    function ok(){img.classList.add('ok')}
    function bad(){var f=img.closest('.fig'); if(!f) return; var s=f.closest('.story'); if(s) s.classList.add('brief');
      var l=f.closest('.lead'); if(l) l.classList.add('solo'); f.remove()}
    if(img.complete){img.naturalWidth?ok():bad()} else {img.addEventListener('load',ok);img.addEventListener('error',bad)}
  });
  var btns=document.querySelectorAll('.desk-btn');
  btns.forEach(function(b){b.addEventListener('click',function(){
    var f=b.dataset.desk;
    btns.forEach(function(x){x.setAttribute('aria-pressed',String(x===b))});
    document.querySelectorAll('[data-desk-section]').forEach(function(s){
      s.classList.toggle('hidden', f!=='all' && s.dataset.deskSection!==f);
    });
    var lead=document.querySelector('.lead'); if(lead) lead.classList.toggle('hidden', f!=='all');
  })});
})();
"""


import hashlib  # noqa: E402

# Content hash so browsers and the Pages CDN never serve a stale stylesheet/script.
VER = hashlib.sha1((CSS + JS).encode()).hexdigest()[:8]


def page(title: str, body: str, prefix: str = "", desc: str = "") -> str:
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta name="description" content="{e(desc or 'A daily front page of the last 24 hours in tech.')}">
<meta name="theme-color" content="#f7f4ee" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#141210" media="(prefers-color-scheme: dark)">
<title>{e(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{prefix}style.css?v={VER}"></head>
<body><a class="skip" href="#content">Skip to stories</a><main>
{body}
<footer>Compiled automatically every morning from Hacker News, TechCrunch, The Verge, Ars Technica, Wired and Engadget, plus the top technology newsletters on Substack.</footer>
</main><script src="{prefix}app.js?v={VER}"></script></body></html>
"""


def masthead(prefix: str, edition: int, day: str, current: str, extra: str = "") -> str:
    d = dt.date.fromisoformat(day)
    cur = ' aria-current="page"'
    nav = "".join(
        f'<a href="{prefix}{href}" target="_blank" rel="noopener"{cur if key == current else ""}>{label}</a>'
        for key, href, label in (("latest", "index.html", "Today"), ("archive", "archive.html", "Archive"),
                                 ("substack", "substack.html", "Substack"), ("blogs", "blogs.html", "Eng Blogs"))
    )
    return f"""<header class="masthead">
<div class="ears"><span class="edition">Vol. I · No. {edition}</span><nav aria-label="Site">{nav}</nav><span class="edition">Daily · Free</span></div>
<div class="title"><a href="{prefix}index.html" target="_blank" rel="noopener">The Tech Daily</a></div>
<div class="dateline"><span>{d:%A, %B} {d.day}, {d.year}</span>{extra}</div>
</header>"""


def load_day(json_path: Path, md_path: Path) -> dict:
    if json_path.exists():
        return json.loads(json_path.read_text(encoding="utf-8"))
    day = md_path.stem
    data = {"date": day, "sections": [], "failed_feeds": []}
    sec = None
    for line in md_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            name = line[3:].replace(" (front page)", "")
            sec = None if name == "Feeds that failed" else {"source": name, "stories": []}
            if sec:
                data["sections"].append(sec)
        elif (m := LINK.match(line)) and sec is not None:
            title, link, hhmm = m.groups()
            sec["stories"].append({"title": title, "link": link, "comments": "", "description": "", "image": "",
                                   "date": f"{day}T{hhmm}:00Z" if hhmm else ""})
    return data


def kicker(source: str, date: str) -> str:
    when = f'<time datetime="{e(date)}">{e(date[11:16])} UTC</time>' if date else ""
    return f'<div class="kicker"><span>{e(source)}</span>{when}</div>'


def fig(s: dict) -> str:
    if not s.get("image"):
        return ""
    return (f'<a class="fig" href="{e(s["link"])}" target="_blank" rel="noopener" tabindex="-1" aria-hidden="true">'
            f'<img src="{e(s["image"])}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer"></a>')


def story(s: dict, source: str) -> str:
    thread = (f'<a class="thread" href="{e(s["comments"])}" target="_blank" rel="noopener">Read the discussion →</a>'
              if s.get("comments") else "")
    desc = f'<p>{e(s["description"])}</p>' if s.get("description") else ""
    cls = "story" if s.get("image") else "story brief"
    return (f'<article class="{cls}">{fig(s)}{kicker(source, s.get("date", ""))}'
            f'<h3><a href="{e(s["link"])}" target="_blank" rel="noopener">{e(s["title"])}</a></h3>{desc}{thread}</article>')


def pick_lead(data: dict) -> tuple[str, dict] | None:
    # Publisher desks first: their images are editorial photos; HN often links to logos/PDFs.
    ordered = sorted(data["sections"], key=lambda sec: sec["source"] == "Hacker News")
    for sec in ordered:
        for s in sec["stories"]:
            if s.get("image") and s.get("description"):
                return sec["source"], s
    return None


def render_day(data: dict, prefix: str, edition: int, current: str) -> str:
    sections = data["sections"]
    total = sum(len(s["stories"]) for s in sections)
    extra = f"<span>{total} stories</span><span>{len(sections)} desks</span>"
    out = [masthead(prefix, edition, data["date"], current, extra)]
    if not sections:
        out.append('<p class="empty" id="content">No stories were filed in the last 24 hours.</p>')
        return "\n".join(out)

    btns = [f'<button class="desk-btn" data-desk="all" aria-pressed="true">All desks<span class="n">{total}</span></button>']
    btns += [f'<button class="desk-btn" data-desk="{e(s["source"])}" aria-pressed="false">{e(s["source"])}'
             f'<span class="n">{len(s["stories"])}</span></button>' for s in sections]
    out.append(f'<nav class="desks" aria-label="Filter by source">{"".join(btns)}</nav><div id="content"></div>')

    lead = pick_lead(data)
    if lead:
        src, s = lead
        out.append(f"""<section class="lead" aria-label="Lead story">{fig(s).replace('loading="lazy"', 'loading="eager" fetchpriority="high"')}
<div class="copy">{kicker(src, s.get("date", ""))}<h2><a href="{e(s["link"])}" target="_blank" rel="noopener">{e(s["title"])}</a></h2>
<p>{e(s["description"])}</p>{f'<a class="thread" href="{e(s["comments"])}" target="_blank" rel="noopener">Read the discussion →</a>' if s.get("comments") else ""}</div></section>""")

    for sec in sections:
        stories = [s for s in sec["stories"] if not lead or s is not lead[1]]
        if not stories:
            continue
        n = len(sec["stories"])
        out.append(f'<section class="desk" data-desk-section="{e(sec["source"])}">'
                   f'<div class="desk-head"><h2>{e(sec["source"])}</h2><span>{n} {"story" if n == 1 else "stories"}</span></div>'
                   f'<div class="cols">{"".join(story(s, sec["source"]) for s in stories)}</div></section>')
    if data.get("failed_feeds"):
        out.append(f'<p class="note">Feeds that could not be reached: {e("; ".join(data["failed_feeds"]))}</p>')
    return "\n".join(out)


# Substack has its own page: newsletters are essays, not the day's headlines.
SUBSTACK = "Substack"


def split_substack(data: dict) -> None:
    """Move the Substack section out of the front page into data["substack"]."""
    data["substack"] = [s for sec in data["sections"] if sec["source"] == SUBSTACK for s in sec["stories"]]
    data["sections"] = [sec for sec in data["sections"] if sec["source"] != SUBSTACK]


def newsletter_story(s: dict) -> str:
    # The fetcher prefixes each description with "Newsletter name — ".
    name, _, desc = s.get("description", "").partition(" — ")
    return story({**s, "description": desc}, name or SUBSTACK)


def render_substack(days: list[dict]) -> str:
    data = next((d for d in reversed(days) if d["substack"]), None)
    if not data:
        day = days[-1]["date"] if days else dt.date.today().isoformat()
        return (masthead("", len(days), day, "substack")
                + '<p class="empty" id="content">No newsletters were filed in the last 24 hours.</p>')
    stories = sorted(data["substack"], key=lambda s: s.get("date", ""), reverse=True)
    names = {s.get("description", "").partition(" — ")[0] for s in stories}
    n = len(stories)
    return (masthead("", data["edition"], data["date"], "substack",
                     f"<span>{n} {'post' if n == 1 else 'posts'}</span><span>{len(names)} {'newsletter' if len(names) == 1 else 'newsletters'}</span>")
            + '<p class="intro" id="content">The last 24 hours from the top newsletters in '
              "Substack's Technology category.</p>"
            + f'<section class="desk"><div class="desk-head"><h2>Newsletters</h2><span>{n} '
              f'{"post" if n == 1 else "posts"}</span></div>'
              f'<div class="cols">{"".join(newsletter_story(s) for s in stories)}</div></section>')


# Reading list: 10 engineering blogs worth following for system design.
# Curation via Petar Ivanov (petarivanov.tech); each line is the post to open first.
BLOGS = [
    ("Stripe Engineering", "https://stripe.com/blog/engineering", "Their own proxy replaced Envoy", "−50% vs Envoy"),
    ("Netflix TechBlog", "https://netflixtechblog.com/", "Indexed repos that still reference it", "blast radius"),
    ("Uber Engineering", "https://www.uber.com/blog/engineering/", "~1% in memory, the rest on local disk", "p99 < 1 ms"),
    ("Airbnb Tech Blog", "https://medium.com/airbnb-engineering", "80% more writes replayed: avg commit", "6 → 34 ms"),
    ("LinkedIn Engineering", "https://www.linkedin.com/blog/engineering", "Self-managed Kubernetes on bare metal", "500K+ servers"),
    ("The GitHub Blog", "https://github.blog/engineering/", "Star history without the stargazers", "2,511 → 24"),
    ("The Cloudflare Blog", "https://blog.cloudflare.com/", "DNS probes from every data center", "asserts ≤ 90 s"),
    ("Datadog Engineering", "https://www.datadoghq.com/blog/engineering/", "Durable state moved into storage", "live-edge restart"),
    ("Shopify Engineering", "https://shopify.engineering/", "Inventory reservations: Redis → MySQL", "writer CPU < 50%"),
    ("AWS Architecture Blog", "https://aws.amazon.com/blogs/architecture/", "United Airlines: database changes → Iceberg", "5× avg query"),
]
START_WITH = 4


def render_blogs(day: str, edition: int) -> str:
    rows = []
    for no, (name, url, teaser, stat) in enumerate(BLOGS, 1):
        start = no == START_WITH
        flag = '<span class="flag">Start here</span>' if start else ""
        cls = ' class="start"' if start else ""
        rows.append(f'<li{cls}><span class="no">{no:02d}</span>'
                    f'<div class="copy">{flag}<h3><a href="{e(url)}" target="_blank" rel="noopener">{e(name)}</a></h3>'
                    f'<p>{e(teaser)}</p></div><span class="stat">{e(stat)}</span></li>')
    return (masthead("", edition, day, "blogs", f"<span>{len(BLOGS)} blogs</span><span>System design</span>")
            + '<p class="intro" id="content">Ten engineering blogs for system design, straight from production. '
              f'All ten posted in 2026; each line is the post to open first. Start with No. {START_WITH:02d}.'
              '<small>List via Petar Ivanov · petarivanov.tech</small></p>'
            + f'<ol class="reading">{"".join(rows)}</ol>')


def main() -> None:
    if SITE.exists():
        shutil.rmtree(SITE)
    (SITE / "days").mkdir(parents=True)
    (SITE / "style.css").write_text(CSS, encoding="utf-8")
    (SITE / "app.js").write_text(JS, encoding="utf-8")
    (SITE / ".nojekyll").write_text("", encoding="utf-8")

    stems = sorted({p.stem for p in NEWS.glob("*.md")} | {p.stem for p in NEWS.glob("*.json")})
    days = [load_day(NEWS / f"{d}.json", NEWS / f"{d}.md") for d in stems]  # oldest first → edition numbers
    for no, data in enumerate(days, 1):
        data["edition"] = no
        split_substack(data)
        (SITE / "days" / f"{data['date']}.html").write_text(
            page(f"The Tech Daily · {data['date']}", render_day(data, "../", no, "")), encoding="utf-8")

    if days:
        latest = days[-1]
        body = render_day(latest, "", latest["edition"], "latest")
    else:
        body = masthead("", 0, dt.date.today().isoformat(), "latest") + '<p class="empty">The first edition is on its way.</p>'
    (SITE / "index.html").write_text(page("The Tech Daily", body), encoding="utf-8")

    rows = []
    for d in reversed(days):
        total = sum(len(s["stories"]) for s in d["sections"])
        lead = pick_lead(d)
        headline = lead[1]["title"] if lead else next((s["stories"][0]["title"] for s in d["sections"] if s["stories"]), "")
        date = dt.date.fromisoformat(d["date"])
        rows.append(f'<li><a href="days/{d["date"]}.html" target="_blank" rel="noopener"><span class="d">{date:%a, %b} {date.day}</span>'
                    f'<span class="h">{e(headline)}</span><span class="c">No. {d["edition"]} · {total} stories</span></a></li>')
    today = days[-1]["date"] if days else dt.date.today().isoformat()
    archive = (masthead("", len(days), today, "archive", f"<span>{len(days)} editions</span>")
               + f'<div id="content" style="margin-top:32px"></div><ul class="index">{"".join(rows)}</ul>')
    (SITE / "archive.html").write_text(page("The Tech Daily · Archive", archive), encoding="utf-8")
    (SITE / "substack.html").write_text(
        page("The Tech Daily · Substack", render_substack(days),
             desc="The last 24 hours from the top technology newsletters on Substack."), encoding="utf-8")
    (SITE / "blogs.html").write_text(
        page("The Tech Daily · Engineering Blogs", render_blogs(today, len(days)),
             desc="Ten engineering blogs for system design, and the post to open first in each."), encoding="utf-8")
    print(f"Built site with {len(days)} edition(s).")


if __name__ == "__main__":
    main()
