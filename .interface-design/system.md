# The Tech Daily: Design System

The source of truth for how the site looks. All of it is implemented in `build_site.py` (the `CSS`, `JS` and render functions). Keep changes consistent with this file, or update this file when a decision changes.

## Intent

- **Who:** someone skimming the morning's tech headlines over coffee, on a phone or laptop.
- **Job:** decide in under a minute which few stories are worth reading.
- **Feel:** a morning newspaper. Calm, typographic and easy to scan. Not a dashboard or a feed of app cards.

## Direction

| | |
|---|---|
| **Domain** | Front page, masthead, edition number, dateline, kicker, lead story, column rules, news desks, briefs |
| **Color world** | Newsprint off-white, ink black, graphite gray, faded masthead red |
| **Signature** | Masthead with edition number + dateline, and one lead story above the fold |
| **Rejected defaults** | Uniform card grid → lead + ruled desk columns · per-source rainbow colors → one press-red accent · system sans everywhere → serif headlines · colored placeholder tiles → text-only briefs |

## Tokens

Names come from the newspaper world. Never add raw hex values in rules; add a token instead.

### Color

| Token | Light | Dark | Use |
|---|---|---|---|
| `--paper` | `#f7f4ee` | `#141210` | Page background |
| `--paper-raised` | `#fbf9f5` | `#1a1815` | Raised surfaces (skip link) |
| `--paper-sunken` | `#efebe3` | `#100e0c` | Image placeholder while loading, button hover |
| `--ink` | `#1a1714` | `#ece6dc` | Headlines, primary text |
| `--ink-2` | `#4a443d` | `#c4bcb0` | Lead summary, dateline |
| `--ink-3` | `#6f675e` | `#9a9186` | Story summaries, meta, counts |
| `--ink-4` | `#8f877d` | `#7a7268` | Timestamps, separators |
| `--rule-subtle` | ink @ 8% | ink @ 7% | Faintest separation |
| `--rule` | ink @ 14% | ink @ 13% | Story top rules, list dividers |
| `--rule-strong` | ink @ 32% | ink @ 28% | Under the lead story |
| `--rule-heavy` | `= --ink` | `= --ink` | Desk heads (2px), masthead and footer (3px double) |
| `--press` | `#b3261e` | `#e5675d` | **The only accent.** Kickers, active filter, link underline, focus |

Rules:
- **One accent color.** `--press` marks meaning (source label, active state, focus), never decoration.
- Dark mode is never pure black: the darkest value is `#100e0c`.
- Dark mode follows `prefers-color-scheme`. `data-theme="light|dark"` on `<html>` overrides it.

### Typography

| Role | Font | Size / weight | Notes |
|---|---|---|---|
| Masthead | Newsreader | `clamp(40px, 8vw, 84px)` / 700 | Tracking `-0.025em`, opsz 72 |
| Lead headline | Newsreader | `clamp(28px, 3.4vw, 42px)` / 600 | `text-wrap: balance` |
| Lead summary | Newsreader | 18px / 400 | |
| Desk head | Newsreader | 22px / 700 | |
| Story headline | Newsreader | 19px / 600 (briefs 17px) | `text-wrap: pretty` |
| Body / summary | IBM Plex Sans | 14–15px / 400 | Clamped to 3 lines |
| Kicker | IBM Plex Sans | 11px / 600, uppercase, `0.1em` tracking | Source in `--press`, time in `--ink-4` |
| Ears / dateline | IBM Plex Sans | 11–12px / 500, uppercase | |
| Numbers | IBM Plex Sans | | Always `font-variant-numeric: tabular-nums` |

Serif carries the content and sans carries the metadata. Don't mix the two within one role.

### Spacing

4px base: `--s1 4` · `--s2 8` · `--s3 12` · `--s4 16` · `--s5 24` · `--s6 32` · `--s7 48` · `--s8 64`

- Inside a story: `--s2` between kicker, headline and summary.
- Between columns: `--s5`. Between story rows: `--s6`.
- Between desks: `--s7`. Page gutter: `--s4` (16px on phones).

### Depth

**Borders only.** No box shadows, no cards with backgrounds. Structure comes from rules:
- Every story has a 1px `--rule` top rule. Briefs (stories without an image) use a dotted rule.
- Desk heads have a 2px `--rule-heavy` top rule.
- The masthead and footer use a 3px double rule.

### Radius

Almost none: images 2px, filter buttons fully rounded (pill). Nothing else is rounded.

### Motion

- Easing `--ease: cubic-bezier(.2,.7,.2,1)`.
- 150ms for color and background, 200ms for the headline underline, 250ms for image fade-in, 400ms for the image hover zoom (scale 1.02).
- Animate only `transform`, `opacity`, `color`, `background`.
- `prefers-reduced-motion: reduce` turns all transitions off.

## Components

| Component | Notes |
|---|---|
| **Masthead** | Ears row (edition · nav · "Daily · Free"), title, dateline (date · stories · desks). On phones the ears and extra dateline items hide. |
| **Desk filter** | `<button aria-pressed>`, pill-shaped. Active = `--press` background. 36px tall, 44px on touch devices. Becomes one horizontally scrolling row under 480px. Selecting a single desk hides the lead. |
| **Lead story** | 2-column (image 1.35fr / copy 1fr), image 3:2, loads eagerly. Chosen from publisher desks before Hacker News, and needs both an image and a summary. If its image fails, it gets `.solo`: one centered column. |
| **Story** | Optional figure (16:10) → kicker → headline → summary (3 lines) → optional "Read the discussion →" (Hacker News only). |
| **Brief** | A story without an image, or whose image failed to load (JS adds `.brief` and removes the figure). Dotted top rule, 17px headline. |
| **Substack page** (`substack.html`) | The Substack section is split out of every edition (`split_substack`) and never shows on the front page. Its page shows the latest edition's newsletter posts as one desk, newest first; each story's kicker is the newsletter name instead of the source. |
| **Reading list** (`blogs.html`) | Centered serif intro, then a numbered ruled list: number (serif, `--ink-4`) · name (serif link) + teaser (sans) · stat in a hairline-bordered tag. The "start here" entry gets a `--press` number and kicker. Data lives in `BLOGS` in `build_site.py`. On phones the stat drops under the teaser. |
| **Archive index** | Rows of date (serif) · lead headline · "No. N · X stories". The date turns `--press` on hover. |

### States

- **Hover:** a headline gets a 1px `--press` underline that grows left to right; images zoom slightly; buttons get a `--paper-sunken` background.
- **Focus:** `:focus-visible` shows a 2px `--press` outline, offset 3px. A "Skip to stories" link appears on focus.
- **Loading:** images sit on `--paper-sunken` and fade in once loaded.
- **Error:** a failed image turns its story into a brief. Unreachable feeds are listed in a note at the bottom.
- **Empty:** "No stories were filed in the last 24 hours." in italic serif.

## Checks before shipping a change

- **Swap test:** would swapping in a system font or a plain card grid go unnoticed? Then the change defaulted.
- **Squint test:** blur your eyes. The masthead, then the lead, then the desk heads should stand out in that order, with nothing harsher.
- **One accent:** count the colors. Only `--press` should be saturated.
- **Phone:** at 375px wide there is no horizontal page scroll and the filter row swipes.
- **Both themes:** check light and dark.
- **Cache:** CSS and JS links carry `?v=<content hash>`. Keep that, or browsers will serve stale styles after a deploy.
