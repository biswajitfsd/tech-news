# Tech News Digest

A GitHub Actions workflow that collects tech news from the last 24 hours once a day and commits it as Markdown.

- **Schedule:** daily at 00:30 UTC (06:00 IST). A backup run at 12:30 UTC (18:00 IST) fills in the day only if the main run was skipped, since GitHub sometimes delays or drops scheduled runs. See `.github/workflows/daily-news.yml`.
- **Sources:** Hacker News front page, TechCrunch, The Verge, Ars Technica, Wired, Engadget and the top newsletters in Substack's Technology category, read from their public RSS feeds. No API keys needed.
- **Website:** https://biswajitfsd.github.io/tech-news/ is rebuilt by `build_site.py` and deployed to GitHub Pages on every run.
- **Cards:** each story shows a preview image, title, short description, source and time. Images and descriptions come from the feed first; anything missing is filled in from the article's Open Graph meta tags.
- **Output:** `LATEST.md` always holds the newest digest. Each day is saved as `news/YYYY-MM-DD.md` and `news/YYYY-MM-DD.json`; the JSON holds the full metadata the site uses. Each run also shows the digest in its Actions run summary.

Run it locally:

```
python fetch_news.py
```

Run it on GitHub now:

```
gh workflow run daily-news.yml
```
