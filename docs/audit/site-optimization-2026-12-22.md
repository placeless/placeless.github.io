# Site Audit And Minimal Optimization Pass

Date: 2026-12-22

## Scope

Full source-level audit and approved minimal optimization pass covering:

- `_config.yml`
- `feed.xml`
- `_includes/head.html`
- `_includes/nav.html`
- `_layouts/default.html`
- `_layouts/page.html`
- `index.html`
- `css/main.css`

Protected areas preserved without modification: all existing posts in `_posts/`,
existing filenames/permalinks/redirects, `files/` media paths, `CNAME`,
layout/include filenames, and the Cloudflare Worker proxied `/js/cf.js` beacon.

## Findings Addressed

1. **Build/publish leakage**: `_config.yml` lacked `exclude:`, causing tracked
   `docs/audit/*.md` (and local `AGENTS.md`, `mise.toml`) to be copied into
   `_site/`.
2. **Duplicate `<title>` tags**: `_includes/head.html` emitted both a manual
   `<title>` and `jekyll-seo-tag`'s `<title>`.
3. **Dark-mode persistence bug and FOUC**: Light-OS users could not persist
   manual dark mode across page navigation (`useDark && !lightsOn` evaluated to
   `false`), and applying `.dark-mode` at the bottom of `<body>` caused an
   initial light flash.
4. **Homepage navigation and heading hierarchy**: `index.html` lacked an `<h1>`
   and top-level navigation to `/projects`, `/about/`, `/feed.xml`, email, and
   the theme toggle.
5. **RSS relative URLs**: `feed.xml` emitted 62 root-relative `/files/...` image
   references inside `<description>`.
6. **Code blocks, Rouge highlighting, `<kbd>`, typography, and contrast**:
   - Rouge generated token spans across 44 posts with zero CSS styling.
   - `pre` and `code` both applied `font-size: 85%`, shrinking `pre > code`
     twice (`12.28px`).
   - Inline `code` lacked `overflow-wrap: break-word` while declaring no-op
     `overflow: auto; text-overflow: clip ellipsis`.
   - `div.highlight` used `var(--color-surface)` instead of `var(--color-code-bg)`
     in dark mode, and `.dark-mode img` painted `--color-image-bg` behind
     transparent SVGs/PNGs.
   - `kbd` used fixed `width: 1.4em`, breaking multi-character keys such as
     `Caps Lock`, `Space`, `Ctrl`, and `Esc`.
   - `--font-serif` placed sans-serif `PingFang SC` ahead of `Songti SC` with no
     Latin serif ahead of CJK fonts, and headings inherited `line-height: 2`.
   - `--color-muted: #828282` failed WCAG AA contrast (3.84:1 light, 4.19:1
     dark) and prose links had no underline.
   - Media queries overlapped at `769px` (`max-width: 769px` vs
     `min-width: 769px`).

## Changes Made

- **`_config.yml`**: Updated site `title` to `藤香扑鼻` and added `exclude:` for `AGENTS.md`, `docs/`, `mise.toml`, `README.md`, and `scripts/` (keeping `CNAME` intact).
- **`feed.xml`**: Rewrote root-relative `src="/` and `href="/` inside
  `<description>` to `{{ site.url }}{{ site.baseurl }}/` before `xml_escape`,
  preserving line-1 XML declaration.
- **`_includes/head.html`**: Added `<meta name="color-scheme" content="light dark" />`,
  early inline script applying `.dark-mode` to `<html>` before first paint using
  the existing `"lights"` localStorage key, and changed `{% seo %}` to
  `{% seo title=false %}`.
- **`_layouts/default.html`**: Added `page.lang` fallback on `<html>`, replaced
  `<div class="page-content" id="article">` with `<main>`, updated the
  `#toggle-lights` handler to toggle `document.documentElement`, added live
  `prefers-color-scheme` change tracking when no manual override is saved, and
  tightened outbound link detection to `http:` / `https:`.
- **`_layouts/post.html`, `_layouts/page.html`**: Added zero-plugin Liquid
  `loading="lazy" decoding="async"` injection for rendered `<img>` tags without
  modifying any post source files.
- **`_includes/nav.html`, `_layouts/page.html`**: Replaced `<p class="post-meta">`
  with `<nav class="post-meta" aria-label="Site navigation">`.
- **`scripts/check-site.py`**: Added zero-dependency Python 3 verification
  script (9 checks covering excludes, artifacts/CSS sync, single `<title>`,
  homepage markers, RSS validity/absolute URLs, future post ASCII slug naming,
  local `/files/` integrity, CSS hygiene, and lazy/async image attributes).
- **`index.html`**: Added minimalist `<header class="post-header">` with
  `<h1 class="post-title">{{ site.title }}</h1>` and navigation links
  (`Projects`, `Running`, `RSS`, `Email`, `Theme`; `/about/` kept intact but hidden from nav).
- **`css/main.css`**: Updated `:root` and `.dark-mode` tokens (`color-scheme`,
  WCAG AA muted/link colors, subtle prose link underline, 5-token Rouge syntax
  palette, Latin-first serif stack), added `html { scrollbar-gutter: stable; }`,
  heading `line-height: 1.4`, `kbd { min-width: 1.4em; line-height: 1.6; }`,
  fixed `pre`/`code`/`pre > code` sizing and wrapping, fixed `div.highlight`
  dark-mode background, removed dark-mode image backdrop box, widened
  `:focus-visible`, and changed mobile media query to `max-width: 768px`.

## Future Post Naming Recommendation

Existing post filenames were intentionally preserved to protect historical URLs
(including `2024-12-31-adiós-2024.md`, where macOS APFS NFD diverges from Git
NFC). Future posts should use strict lowercase ASCII kebab-case filenames:
`YYYY-MM-DD-[a-z0-9-]+.md`.

## Verification

- Build: `mise exec ruby@4.0.5 -- bundle exec jekyll build` succeeded in 1.28s
  with zero warnings.
- Static assertions on `_site/`:
  - `_site/docs`, `_site/AGENTS.md`, `_site/mise.toml`, `_site/README.md` absent;
    `_site/CNAME`, `sitemap.xml`, `robots.txt`, and redirects present.
  - All Jekyll-rendered HTML pages contain exactly 1 `<title>`.
  - `_site/feed.xml` parses as valid XML starting at byte 0, with 0 relative
    `src="/` or `href="/` references and 62 absolute `https://placeless.net/files/`
    image URLs.
- Browser QA (`http://127.0.0.1:4173/`):
  - Desktop `1280x800`: verified homepage `<h1>` and aligned 6-item nav, clean
    non-underlined `.post-list`, dark-mode toggle and cross-page persistence to
    `/blog/asyncio-python.html`, `pre > code` non-shrunk line height, dark-mode
    `div.highlight` surface, light & dark Rouge syntax colors, multi-character
    `<kbd>` single-line fit on `/blog/hhkb-and-input-method-switch-failure-on-macos.html`,
    and transparent `404.svg` in dark mode.
  - Mobile `390x844`: verified zero horizontal overflow across `/`,
    `/blog/my-tomator-timer.html` (long inline/block code), and
    `/blog/español-chino-diccionario.html` (Spanish/Chinese/Emoji headings and
    inline code), with nav collapsing to icons.
