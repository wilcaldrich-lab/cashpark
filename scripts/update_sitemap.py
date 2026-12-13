#!/usr/bin/env python3
"""Regenerate sitemap.xml with accurate <lastmod> dates.

lastmod for a page is the date of the last commit that changed what a visitor
reads: the text inside <main> (or <body>), ignoring <head> edits such as meta
tags, and ignoring scripts and attributes. If the working copy differs from
HEAD (for example the pre-render step just refreshed the rate tables), the
lastmod is today's date in America/New_York.

Pages with a robots noindex tag, and 404.html, are left out.
Root pages such as purchasing-power.html are included. Directory
indexes such as global/uk/index.html are listed as directory URLs.
Needs full git history (actions/checkout with fetch-depth: 0).

Usage: python3 scripts/update_sitemap.py [--check]
"""
import datetime
import hashlib
import os
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BASE = "https://cashscoreboard.com/"
SKIP_DIRS = {
    ".git", "node_modules", "scripts", "tests", "css", "js", "api", "data",
    "img", "og", "__pycache__",
}


def visible_hash(html):
    m = re.search(r"<main\b.*?</main>", html, re.S | re.I) or re.search(r"<body\b.*?</body>", html, re.S | re.I)
    body = m.group(0) if m else html
    body = re.sub(r"<(script|style)\b.*?</\1>", "", body, flags=re.S | re.I)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"<[^>]+>", " ", body)
    return hashlib.sha1(" ".join(body.split()).encode("utf-8")).hexdigest()


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def committed_lastmod(path):
    """Date of the newest commit whose visible text differs from its parent's."""
    revs = git("log", "--follow", "--format=%H %cs", "--", path).split("\n")
    revs = [r.split() for r in revs if r.strip()]
    prev_hash = None
    # Walk oldest -> newest, remember the last date the hash changed.
    last = None
    for sha, date in reversed(revs):
        try:
            h = visible_hash(git("show", f"{sha}:{path}"))
        except subprocess.CalledProcessError:
            continue
        if h != prev_hash:
            last, prev_hash = date, h
    return last, prev_hash


def iter_html():
    found = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for name in filenames:
            if name.endswith(".html"):
                found.append(os.path.relpath(os.path.join(dirpath, name), ROOT))
    return sorted(found)


def loc_for(rel):
    rel = rel.replace(os.sep, "/")
    if rel == "index.html":
        return BASE
    if rel.endswith("/index.html"):
        return BASE + rel[: -len("index.html")]
    return BASE + rel


def main():
    check = "--check" in sys.argv
    today = datetime.datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    entries = []
    for rel in iter_html():
        html = open(os.path.join(ROOT, rel), encoding="utf-8").read()
        if os.path.basename(rel) == "404.html" or re.search(r'<meta[^>]+name="robots"[^>]+noindex', html, re.I):
            continue
        date, head_hash = committed_lastmod(rel)
        if date is None or visible_hash(html) != head_hash:
            date = today
        entries.append((loc_for(rel), date))
    # Homepage first, then alphabetical (matches the existing file's order of keys).
    entries.sort(key=lambda e: (e[0] != BASE, e[0]))
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, date in entries:
        out += ["  <url>", f"    <loc>{loc}</loc>", f"    <lastmod>{date}</lastmod>", "  </url>"]
    out += ["</urlset>", ""]
    text = "\n".join(out)
    path = os.path.join(ROOT, "sitemap.xml")
    old = open(path, encoding="utf-8").read()
    if check:
        print("sitemap up to date" if old == text else "sitemap out of date")
        sys.exit(0 if old == text else 1)
    if old != text:
        open(path, "w", encoding="utf-8").write(text)
        print(f"sitemap.xml rewritten ({len(entries)} URLs)")
    else:
        print("sitemap.xml unchanged")


if __name__ == "__main__":
    main()
