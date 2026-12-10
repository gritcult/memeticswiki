"""Shared helpers: paths, titles, slugs, loading content."""
import glob
import html
import json
import os
import re
import sys
import unicodedata

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CONTENT = os.path.join(ROOT, "content")


def slug(title):
    """URL path segment for a title: accents folded, spaces to underscores,
    anything else unsafe dropped. 'Gödel, Escher, Bach' -> 'Godel,_Escher,_Bach'."""
    s = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    s = s.replace(" ", "_")
    s = re.sub(r"[^A-Za-z0-9_(),.'!+-]", "", s)
    return s or "_"


def manifest():
    return json.load(open(os.path.join(CONTENT, "manifest.json"), encoding="utf-8"))


def article_files():
    return sorted(glob.glob(os.path.join(CONTENT, "articles", "*", "*.json")))


def load_articles():
    """title -> article dict (with '_cluster' and '_file' added)."""
    out = {}
    for f in article_files():
        try:
            a = json.load(open(f, encoding="utf-8"))
        except ValueError:  # empty or half-written (a writer is mid-save): skip it this time
            print(f"skipping unreadable {os.path.relpath(f, ROOT)}", file=sys.stderr)
            continue
        a["_cluster"] = os.path.basename(os.path.dirname(f))
        a["_file"] = f
        out[a["title"]] = a
    return out


def report_files():
    return sorted(glob.glob(os.path.join(CONTENT, "reports", "*.json")))


def load_reports():
    """slug -> research report dict (with '_file' added). Reports are original research, kept apart from articles."""
    out = {}
    for f in report_files():
        try:
            r = json.load(open(f, encoding="utf-8"))
        except ValueError:
            print(f"skipping unreadable {os.path.relpath(f, ROOT)}", file=sys.stderr)
            continue
        r["_file"] = f
        out[os.path.basename(f)[:-5]] = r
    return out


def madru_pages():
    return json.load(open(os.path.join(CONTENT, "madru", "pages.json"), encoding="utf-8"))["pages"]


_POSTS = None


def posts():
    """id -> post record. Uses the full private index data/posts/all-posts.jsonl when it is present
    (tools/build_posts.py, not published), otherwise data/posts/cited-posts.jsonl, the public file of
    only the posts the wiki cites (written by tools/build.py)."""
    global _POSTS
    if _POSTS is None:
        _POSTS = {}
        path = os.path.join(ROOT, "data", "posts", "all-posts.jsonl")
        if not os.path.exists(path):
            path = os.path.join(ROOT, "data", "posts", "cited-posts.jsonl")
        if os.path.exists(path):
            for line in open(path, encoding="utf-8"):
                r = json.loads(line)
                _POSTS[r["id"]] = r
    return _POSTS


def norm(s):
    """For quote checks: case, curly quotes, ellipses, links and whitespace normalised."""
    s = html.unescape(s)
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("…", "...")
    s = re.sub(r"https?://\S+", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def quote_in(q, text):
    """Is q an exact excerpt of text (fragments may be joined with '...')?"""
    t = norm(text)
    parts = [p.strip() for p in norm(q).split("...") if p.strip()]
    return bool(parts) and all(p in t for p in parts)


LINK = re.compile(r"\[\[([^\[\]|]+)(?:\|([^\[\]]+))?\]\]")
CITE = re.compile(r"\[(\d+)\]")
