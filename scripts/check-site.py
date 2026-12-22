#!/usr/bin/env python3
"""Verify built _site/ output and repository conventions for placeless.github.io."""

from __future__ import annotations

import re
import sys
import time
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"

EXCLUDED_SITE_PATHS = (
    "docs",
    "AGENTS.md",
    "mise.toml",
    "README.md",
    "scripts",
)

REQUIRED_SITE_FILES = (
    "CNAME",
    "index.html",
    "feed.xml",
    "sitemap.xml",
    "robots.txt",
    "redirects.json",
    "css/main.css",
)

INDEX_REQUIRED_SNIPPETS = (
    '<h1 class="post-title">',
    '<nav class="post-meta"',
    '<main class="page-content"',
    'id="toggle-lights"',
    'src="/js/cf.js"',
    'name="color-scheme"',
)

XML_DECLARATION = b'<?xml version="1.0" encoding="UTF-8"?>'

POST_FILENAME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9-]+\.md$")

# Historical filenames preserved to protect existing permalinks.
# Normalized to NFC so macOS APFS (NFD) and Linux (NFC) compare identically.
LEGACY_POST_FILENAMES = frozenset(
    unicodedata.normalize("NFC", name)
    for name in (
        "2009-05-18-mr-tian's-business-trip.md",
        "2009-10-08-happy-neighbor's-birthday.md",
        "2014-01-05-using-google-analytics-as-static-site's-database.md",
        "2017-06-18-2017-MacBook-Pro-15-inch-Review.md",
        "2017-09-11-matplotlib.basemap-hands-on.md",
        "2018-11-30-shadowsocks-libev-&-acl-on-macos.md",
        "2024-12-31-adiós-2024.md",
        "2025-04-30-La.md",
        "2026-06-09-español-chino-diccionario.md",
    )
)

TITLE_RE = re.compile(r"<title(?:\s[^>]*)?>.*?</title>", re.IGNORECASE | re.DOTALL)
IMG_TAG_RE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
CSS_VAR_DEF_RE = re.compile(r"(--[a-z0-9-]+)\s*:")
MD_LOCAL_IMG_RE = re.compile(r"!\[[^\]]*\]\((/files/[^)\n]+)\)")
MD_OPTIONAL_TITLE_RE = re.compile(r"""\s+(?:"[^"]*"|'[^']*')$""")
HTML_LOCAL_SRC_RE = re.compile(r"""src\s*=\s*["'](/files/[^"']+)["']""", re.IGNORECASE)


def check_excluded_files() -> tuple[list[str], str]:
    errors: list[str] = []
    for rel in EXCLUDED_SITE_PATHS:
        target = SITE / rel
        if target.exists() or target.is_symlink():
            errors.append(f"Excluded path leaked into _site/: _site/{rel}")
    return errors, f"{len(EXCLUDED_SITE_PATHS)} paths absent"


def check_required_artifacts() -> tuple[list[str], str]:
    errors: list[str] = []
    for rel in REQUIRED_SITE_FILES:
        target = SITE / rel
        if not target.is_file():
            errors.append(f"Missing required artifact: _site/{rel}")

    src_css = ROOT / "css/main.css"
    built_css = SITE / "css/main.css"
    if not src_css.is_file():
        errors.append("Missing source stylesheet: css/main.css")
    elif built_css.is_file() and src_css.read_bytes() != built_css.read_bytes():
        errors.append(
            "_site/css/main.css differs from css/main.css "
            "(rebuild with `bundle exec jekyll build`)"
        )
    return errors, f"{len(REQUIRED_SITE_FILES)} artifacts present and CSS synced"


def check_single_title() -> tuple[list[str], str]:
    errors: list[str] = []
    checked = 0
    for html_path in sorted(SITE.rglob("*.html")):
        rel = html_path.relative_to(SITE)
        if rel.parts and rel.parts[0] == "files":
            continue
        checked += 1
        text = html_path.read_text(encoding="utf-8", errors="replace")
        count = len(TITLE_RE.findall(text))
        if count != 1:
            errors.append(f"_site/{rel.as_posix()}: expected 1 <title> tag, found {count}")
    if checked == 0:
        errors.append("No HTML pages found under _site/ (excluding _site/files/)")
    return errors, f"{checked} HTML pages checked"


def check_homepage_markup() -> tuple[list[str], str]:
    index_path = SITE / "index.html"
    if not index_path.is_file():
        return ["Missing _site/index.html"], "missing"

    html = index_path.read_text(encoding="utf-8", errors="replace")
    errors = [
        f"_site/index.html missing expected markup: {snippet}"
        for snippet in INDEX_REQUIRED_SNIPPETS
        if snippet not in html
    ]
    return errors, f"{len(INDEX_REQUIRED_SNIPPETS)} markers verified"


def check_feed_xml() -> tuple[list[str], str]:
    feed_path = SITE / "feed.xml"
    if not feed_path.is_file():
        return ["Missing _site/feed.xml"], "missing"

    raw = feed_path.read_bytes()
    errors: list[str] = []

    if not raw.startswith(XML_DECLARATION):
        preview = raw[:48].decode("utf-8", errors="replace")
        errors.append(
            "_site/feed.xml must start at byte 0 with "
            f"{XML_DECLARATION.decode('ascii')!r} (got {preview!r})"
        )

    try:
        ET.fromstring(raw)
    except ET.ParseError as exc:
        errors.append(f"_site/feed.xml failed XML parsing: {exc}")

    text = raw.decode("utf-8", errors="replace")
    for pattern in ("src=&quot;/", "href=&quot;/"):
        count = text.count(pattern)
        if count:
            errors.append(
                f"_site/feed.xml contains {count} root-relative `{pattern}` reference(s)"
            )

    return errors, "valid XML with absolute URLs"


def check_post_filenames() -> tuple[list[str], str]:
    posts_dir = ROOT / "_posts"
    if not posts_dir.is_dir():
        return ["Missing _posts/ directory"], "missing"

    posts = sorted(posts_dir.glob("*.md"))
    errors: list[str] = []
    for post in posts:
        name = unicodedata.normalize("NFC", post.name)
        if POST_FILENAME_RE.match(name) or name in LEGACY_POST_FILENAMES:
            continue
        errors.append(
            f"_posts/{name}: must match YYYY-MM-DD-lowercase-kebab-case.md "
            "(ASCII lowercase letters, digits, hyphens only)"
        )
    return errors, f"{len(posts)} posts checked ({len(LEGACY_POST_FILENAMES)} legacy allowlisted)"


def check_local_file_refs() -> tuple[list[str], str]:
    sources = sorted((ROOT / "_posts").glob("*.md"))
    for name in ("about.md", "projects.md", "404.md"):
        path = ROOT / name
        if path.is_file():
            sources.append(path)

    errors: list[str] = []
    ref_count = 0
    for src in sources:
        rel_src = src.relative_to(ROOT).as_posix()
        text = src.read_text(encoding="utf-8", errors="replace")
        for line_no, line in enumerate(text.splitlines(), 1):
            refs: list[str] = []
            for match in MD_LOCAL_IMG_RE.finditer(line):
                raw_ref = MD_OPTIONAL_TITLE_RE.sub("", match.group(1).strip())
                refs.append(raw_ref)
            for match in HTML_LOCAL_SRC_RE.finditer(line):
                refs.append(match.group(1).strip())

            for ref in refs:
                ref_count += 1
                clean_ref = ref.split("#", 1)[0].split("?", 1)[0]
                local_path = ROOT / clean_ref.lstrip("/")
                if not local_path.is_file():
                    errors.append(f"{rel_src}:{line_no}: missing local file `{ref}`")

    return errors, f"{ref_count} local /files/ refs across {len(sources)} files"


def check_css_hygiene() -> tuple[list[str], str]:
    css_path = ROOT / "css/main.css"
    if not css_path.is_file():
        return ["Missing css/main.css"], "missing"

    css = css_path.read_text(encoding="utf-8", errors="replace")
    errors: list[str] = []
    if "!important" in css:
        errors.append("css/main.css contains `!important`")
    if "TODO" in css:
        errors.append("css/main.css contains `TODO`")

    defined = sorted(set(CSS_VAR_DEF_RE.findall(css)))
    for var_name in defined:
        if f"var({var_name})" not in css:
            errors.append(f"css/main.css defines unused custom property `{var_name}`")

    return errors, f"{len(defined)} CSS variables used, 0 TODO / !important"


def check_lazy_images() -> tuple[list[str], str]:
    targets = sorted((SITE / "blog").glob("*.html"))
    for rel in ("projects.html", "about/index.html", "404.html"):
        p = SITE / rel
        if p.is_file():
            targets.append(p)

    errors: list[str] = []
    total_imgs = 0
    for html_path in targets:
        rel = html_path.relative_to(SITE).as_posix()
        text = html_path.read_text(encoding="utf-8", errors="replace")
        for tag in IMG_TAG_RE.findall(text):
            total_imgs += 1
            if 'loading="lazy"' not in tag or 'decoding="async"' not in tag:
                errors.append(f"_site/{rel}: image missing lazy/async attrs: {tag[:80]}")

    return errors, f"{total_imgs} images checked with lazy/async attrs"


def main() -> int:
    start = time.perf_counter()

    if not SITE.is_dir():
        print(
            "FAIL  _site/ directory not found. Run `bundle exec jekyll build` first.",
            file=sys.stderr,
        )
        return 1

    checks = (
        ("Excluded internal files", check_excluded_files),
        ("Required artifacts", check_required_artifacts),
        ("Single <title> per page", check_single_title),
        ("Homepage core markup", check_homepage_markup),
        ("RSS feed.xml integrity", check_feed_xml),
        ("Post filename convention", check_post_filenames),
        ("Local /files/ references", check_local_file_refs),
        ("CSS hygiene", check_css_hygiene),
        ("Lazy image attributes", check_lazy_images),
    )

    failed_checks = 0
    for label, fn in checks:
        errors, detail = fn()
        if errors:
            failed_checks += 1
            print(f"FAIL  {label} ({len(errors)} issue{'s' if len(errors) != 1 else ''})")
            for err in errors:
                print(f"      - {err}")
        else:
            print(f"PASS  {label} ({detail})")

    elapsed = time.perf_counter() - start
    if failed_checks:
        print(f"\n{failed_checks}/{len(checks)} checks failed in {elapsed:.3f}s.", file=sys.stderr)
        return 1

    print(f"\nAll {len(checks)} checks passed in {elapsed:.3f}s.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
