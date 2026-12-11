"""Fetch tech news from the last 24 hours via public RSS/Atom feeds.

For each story it collects title, link, time, a short description and a
preview image. Feed data is used first; anything missing is filled from the
article page's Open Graph / Twitter meta tags.

Writes news/YYYY-MM-DD.json (used by the website), news/YYYY-MM-DD.md and
LATEST.md. Standard library only, so the GitHub Actions job needs no installs.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

FEEDS = {
    "Hacker News": "https://hnrss.org/frontpage",
    "TechCrunch": "https://techcrunch.com/feed/",
    "The Verge": "https://www.theverge.com/rss/index.xml",
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/index",
    "Wired": "https://www.wired.com/feed/rss",
    "Engadget": "https://www.engadget.com/rss.xml",
    # Not a single feed: the top newsletters in Substack's Technology category
    # (substack.com/?category=technology), each read from its own RSS feed.
    "Substack": "https://substack.com/api/v1/category/public/4/all?page=0",
}
SUBSTACK_API = FEEDS["Substack"]
WINDOW = dt.timedelta(hours=24)
MAX_PER_FEED = 15
DESC_LEN = 220
PAGE_BYTES = 400_000  # Open Graph tags live in <head>; no need for whole pages
UA = "Mozilla/5.0 (compatible; tech-news-digest/1.1)"
ROOT = Path(__file__).resolve().parent

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "media": "http://search.yahoo.com/mrss/",
    "content": "http://purl.org/rss/1.0/modules/content/",
}
IMG_SRC = re.compile(r"<img[^>]+src=[\"']([^\"']+)[\"']", re.I)


def parse_date(text: str | None) -> dt.datetime | None:
    if not text:
        return None
    text = text.strip()
    try:
        d = parsedate_to_datetime(text)  # RFC 822 (RSS)
    except (TypeError, ValueError):
        try:
            d = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))  # ISO 8601 (Atom)
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(dt.timezone.utc)


def clean(text: str | None) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return re.sub(r"\s+", " ", text).strip()


def shorten(text: str, limit: int = DESC_LEN) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",.;:-–— ")
    return cut + "…"


def useful_desc(text: str) -> str:
    # hnrss descriptions are just "Article URL: … Comments URL: … Points: …"
    if not text or "Comments URL:" in text or text.startswith("Article URL:") or text.lower() in {"comments", "read more"}:
        return ""
    return shorten(text)


def first_image(el: ET.Element, *html_blobs: str | None) -> str:
    """Pick a preview image from media/enclosure tags, then from inline HTML."""
    for tag in ("media:content", "media:thumbnail", ".//media:content", ".//media:thumbnail"):
        for m in el.findall(tag, NS):
            url = m.get("url", "")
            if url and (m.get("medium") in (None, "image") or "image" in m.get("type", "image")):
                return url
    for enc in el.findall("enclosure"):
        if enc.get("type", "").startswith("image") and enc.get("url"):
            return enc.get("url")
    for blob in html_blobs:
        m = IMG_SRC.search(blob or "")
        if m:
            return html.unescape(m.group(1))
    return ""


def http_get(url: str, limit: int | None = None) -> tuple[bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read(limit) if limit else resp.read(), resp.geturl()


def fetch_feed(url: str) -> list[dict]:
    raw, _ = http_get(url)
    root = ET.fromstring(raw)
    items = []
    for it in root.iter("item"):  # RSS 2.0
        desc_html = it.findtext("description")
        body_html = it.findtext("content:encoded", namespaces=NS)
        items.append({
            "title": clean(it.findtext("title")),
            "link": (it.findtext("link") or "").strip(),
            "comments": (it.findtext("comments") or "").strip(),
            "date": parse_date(it.findtext("pubDate")),
            "description": useful_desc(clean(desc_html) or clean(body_html)),
            "image": first_image(it, desc_html, body_html),
        })
    for e in root.iter(f"{{{NS['atom']}}}entry"):  # Atom
        link_el = e.find("atom:link[@rel='alternate']", NS)
        if link_el is None:  # Elements without children are falsy, so no `or`
            link_el = e.find("atom:link", NS)
        summary = e.findtext("atom:summary", namespaces=NS)
        content = e.findtext("atom:content", namespaces=NS)
        items.append({
            "title": clean(e.findtext("atom:title", namespaces=NS)),
            "link": link_el.get("href", "") if link_el is not None else "",
            "comments": "",
            "date": parse_date(e.findtext("atom:published", namespaces=NS) or e.findtext("atom:updated", namespaces=NS)),
            "description": useful_desc(clean(summary) or clean(content)),
            "image": first_image(e, content, summary),
        })
    return items


# Substack answers 403 to GitHub's runners for substack.com and every
# *.substack.com address, but not for newsletters on their own domain. So each
# newsletter is read from its own domain when it has one.
# Fallback when the category API refuses us: the top Technology newsletters
# as of December 2026, as (feed host, name). Refresh by hand now and then.
SUBSTACK_NEWSLETTERS = [
    ("blog.bytebytego.com", "ByteByteGo Newsletter"),
    ("newsletter.pragmaticengineer.com", "The Pragmatic Engineer"),
    ("piratewires.substack.com", "Pirate Wires"),
    ("www.sabrina.dev", "Sabrina Ramonov"),
    ("tmindset.substack.com", "Growth Mindset"),
    ("careerbrew.substack.com", "Career Brew"),
    ("www.a16z.news", "a16z"),
    ("newsletter.semianalysis.com", "SemiAnalysis"),
    ("www.understandingai.org", "Understanding AI"),
    ("metatrends.substack.com", "Metatrends"),
    ("newsletter.systemdesign.one", "The System Design Newsletter"),
    ("www.news.aakashg.com", "Product Growth"),
    ("www.the-ai-corner.com", "The AI Corner"),
    ("thegreyswan.substack.com", "TheGreySwan"),
    ("www.ai-supremacy.com", "AI Supremacy"),
    ("newsletter.eng-leadership.com", "Engineering Leadership"),
    ("haystackapp.substack.com", "Haystack Digest"),
    ("garymarcus.substack.com", "Marcus on AI"),
    ("techscoop.substack.com", "Tech Scoop"),
    ("natesnewsletter.substack.com", "Nate's Substack"),
    ("centerforhumanetechnology.substack.com", "Center for Humane Technology"),
    ("www.exponentialview.co", "Exponential View"),
    ("a16zjobs.substack.com", "a16z Jobs"),
    ("speedrun.substack.com", "speedrun"),
    ("techaimint.substack.com", "Mint Tech & AI"),
]


def substack_publications(api_url: str) -> list[tuple[str, str]]:
    """(feed host, name) of the category's top newsletters, or the fixed list if the API refuses us."""
    try:
        raw, _ = http_get(api_url)
        pubs = [(p.get("custom_domain") or f"{p['subdomain']}.substack.com", p["name"].strip())
                for p in json.loads(raw)["publications"]]
        if pubs:
            return pubs
    except Exception as exc:
        print(f"Substack category API unavailable ({exc}); using the fixed newsletter list.", file=sys.stderr)
    return SUBSTACK_NEWSLETTERS


def fetch_substack(api_url: str) -> list[dict]:
    """Merge the RSS feeds of the top newsletters in a Substack category."""
    pubs = substack_publications(api_url)
    errors: list[str] = []

    def one(pub: tuple[str, str]) -> list[dict]:
        host, name = pub
        try:
            items = fetch_feed(f"https://{host}/feed")
        except Exception as exc:
            errors.append(f"{host}: {exc}")
            return []  # one newsletter's feed failing shouldn't drop the rest
        for i in items:
            i["description"] = f"{name} — {i['description']}" if i["description"] else name
        return items

    with ThreadPoolExecutor(max_workers=12) as pool:
        items = [i for got in pool.map(one, pubs) for i in got]
    if errors:
        print(f"Substack: {len(errors)} of {len(pubs)} newsletter feeds failed.", file=sys.stderr)
    if not items and errors:
        # Every feed failed: report it in the digest instead of an empty section.
        raise RuntimeError(f"all {len(pubs)} newsletter feeds failed, e.g. {errors[0]}")
    return items


class MetaParser(HTMLParser):
    """Collect <meta> tags from the page head."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        a = {k.lower(): (v or "") for k, v in attrs}
        key = (a.get("property") or a.get("name") or "").lower()
        if key and a.get("content") and key not in self.meta:
            self.meta[key] = a["content"].strip()


def enrich(story: dict) -> None:
    """Fill a missing image/description from the article's meta tags."""
    if story["image"] and story["description"]:
        return
    try:
        raw, final_url = http_get(story["link"], PAGE_BYTES)
        text = raw.decode("utf-8", errors="replace")
        head = text.split("</head>", 1)[0]
        p = MetaParser()
        p.feed(head)
    except Exception:
        return  # paywalls, 403s, PDFs… the card just shows without extras
    m = p.meta
    if not story["image"]:
        img = m.get("og:image") or m.get("og:image:url") or m.get("twitter:image") or m.get("twitter:image:src")
        if img:
            story["image"] = urljoin(final_url, html.unescape(img))
    if not story["description"]:
        story["description"] = useful_desc(clean(
            m.get("og:description") or m.get("twitter:description") or m.get("description")
        ))


def main() -> int:
    now = dt.datetime.now(dt.timezone.utc)
    cutoff = now - WINDOW
    sections, failures = [], []
    for name, url in FEEDS.items():
        try:
            items = fetch_substack(url) if url == SUBSTACK_API else fetch_feed(url)
        except Exception as exc:  # one bad feed shouldn't sink the digest
            failures.append(f"{name}: {exc}")
            continue
        recent = [i for i in items if i["date"] and i["date"] >= cutoff and i["title"] and i["link"]]
        recent.sort(key=lambda i: i["date"], reverse=True)
        if recent:
            sections.append({"source": name, "stories": recent[:MAX_PER_FEED]})

    stories = [s for sec in sections for s in sec["stories"]]
    with ThreadPoolExecutor(max_workers=12) as pool:
        list(pool.map(enrich, stories))
    for s in stories:
        if s["image"].startswith("//"):
            s["image"] = "https:" + s["image"]
        s["date"] = s["date"].strftime("%Y-%m-%dT%H:%M:%SZ")

    total = len(stories)
    data = {
        "date": f"{now:%Y-%m-%d}",
        "generated": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "window_start": cutoff.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sections": sections,
        "failed_feeds": failures,
    }

    lines = [
        f"# Tech News — {now:%Y-%m-%d}",
        "",
        f"Stories published between {cutoff:%Y-%m-%d %H:%M} and {now:%Y-%m-%d %H:%M} UTC.",
        "",
    ]
    for sec in sections:
        lines += [f"## {sec['source']}", ""]
        for s in sec["stories"]:
            title = s["title"].replace("[", "(").replace("]", ")")
            lines.append(f"- [{title}]({s['link']}) — {s['date'][11:16]} UTC")
            if s["description"]:
                lines.append(f"  {s['description']}")
        lines.append("")
    if failures:
        lines += ["## Feeds that failed", ""] + [f"- {f}" for f in failures] + [""]
    lines.append(f"_{total} stories from {len(FEEDS) - len(failures)} of {len(FEEDS)} feeds._")
    body = "\n".join(lines) + "\n"

    out_dir = ROOT / "news"
    out_dir.mkdir(exist_ok=True)
    (out_dir / f"{now:%Y-%m-%d}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    (out_dir / f"{now:%Y-%m-%d}.md").write_text(body, encoding="utf-8")
    (ROOT / "LATEST.md").write_text(body, encoding="utf-8")

    with_img = sum(1 for s in stories if s["image"])
    with_desc = sum(1 for s in stories if s["description"])
    print(f"Wrote {total} stories ({with_img} with image, {with_desc} with description); {len(failures)} feed(s) failed.")
    for f in failures:
        print("  failed:", f, file=sys.stderr)
    return 0 if total else 1


if __name__ == "__main__":
    sys.exit(main())
