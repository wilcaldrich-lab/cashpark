#!/usr/bin/env python3
"""Tell IndexNow which cashscoreboard.com URLs just changed.

The key file lives at the site root: <key>.txt, and its body is the key.
Root HTML pages, including the explainer pages, are pinged when a commit changes them.
After a rates refresh commit, the workflow runs:

    python3 scripts/indexnow.py --since HEAD~1

--dry-run prints the payload and does not call the network.
A failed ping does not fail the refresh: the rates commit is already on main.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = "cashscoreboard.com"
ENDPOINT = "https://api.indexnow.org/indexnow"


def key_file():
    matches = []
    for path in ROOT.glob("*.txt"):
        if path.name == "robots.txt":
            continue
        if not re.fullmatch(r"[0-9a-f]{32}\.txt", path.name):
            continue
        body = path.read_text(encoding="utf-8").strip()
        if body == path.stem:
            matches.append(path)
    if len(matches) != 1:
        raise SystemExit(f"expected one IndexNow key file, found {len(matches)}")
    return matches[0]


def url_for(name):
    rel = name.replace("\\", "/")
    if rel == "index.html":
        return f"https://{HOST}/"
    if rel.endswith("/index.html"):
        return f"https://{HOST}/{rel[:-len('index.html')]}"
    return f"https://{HOST}/{rel}"


def changed_pages(since):
    import subprocess
    out = subprocess.run(
        ["git", "diff", "--name-only", since, "HEAD"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    names = []
    for line in out.splitlines():
        rel = line.strip().replace("\\", "/")
        if rel == "sitemap.xml" or rel.endswith(".html"):
            names.append(rel)
    return names


def payload(names):
    key = key_file().stem
    urls = []
    for name in names:
        if name == "sitemap.xml":
            urls.append(f"https://{HOST}/sitemap.xml")
        elif name == "404.html":
            continue
        else:
            urls.append(url_for(name))
    # IndexNow accepts up to 10,000 URLs. Keep the list stable.
    urls = list(dict.fromkeys(urls))
    return {
        "host": HOST,
        "key": key,
        "keyLocation": f"https://{HOST}/{key}.txt",
        "urlList": urls,
    }


def main(argv):
    dry = "--dry-run" in argv
    since = None
    if "--since" in argv:
        since = argv[argv.index("--since") + 1]
    names = changed_pages(since) if since else ["index.html", "sitemap.xml"]
    body = payload(names)
    if not body["urlList"]:
        print("IndexNow: no public URLs in this change")
        return 0
    if dry:
        print(json.dumps(body, indent=2))
        return 0
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        ENDPOINT, data=data, headers={"Content-Type": "application/json; charset=utf-8"}
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            print(f"IndexNow {res.status} for {len(body['urlList'])} URL(s)")
    except Exception as exc:
        print(f"IndexNow ping failed (rates commit is already pushed): {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
