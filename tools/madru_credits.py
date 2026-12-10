"""Work out who wrote the text the MADRU wiki copied in, so each preserved
page can credit it. Nothing is removed: this only adds credit lines.

    python3 tools/madru_credits.py

Checks, per page:
  - "(GMG)" definitions: Glenn Grant's Memetic Lexicon.
  - Wikipedia: 8-word overlap between the page and the lead of the
    Wikipedia article with the same title (REST summary API).
  - Linked sources: every footnote URL on a short list of hosts the wiki
    is known to have quoted from (Principia Cybernetica, blogs, Medium,
    Joel on Software) is fetched (live, else the Wayback Machine) and
    compared the same way.
A source counts as "text from" when at least 40 of its 8-word runs, or a
fifth of a short lead, turn up in the page. Fetches are cached in data/cache/.

Writes content/madru/credits.json: {page name: [credit, ...]}.
"""
import concurrent.futures as cf
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
import wiki  # noqa: E402

CACHE = os.path.join(wiki.ROOT, "data", "cache")
OUT = os.path.join(wiki.CONTENT, "madru", "credits.json")
UA = {"User-Agent": "memetics-wiki-credits/1.0 (static encyclopaedia build)"}
QUOTED_HOSTS = re.compile(r"pespmc1\.vub\.ac\.be|pcp\.vub\.ac\.be|blogspot\.com|wordpress\.com|medium\.com|"
                          r"joelonsoftware\.com|timtyler\.org|jonlu\.ca|substack\.com|lesswrong\.com|"
                          r"plato\.stanford\.edu|iep\.utm\.edu|cfpm\.org", re.I)
GMG = {"kind": "text", "author": "Glenn Grant", "title": "Memetic Lexicon", "year": 1990,
       "url": "http://pespmc1.vub.ac.be/MEMLEX.html",
       "note": "Definitions marked (GMG) are Glenn Grant's, from his Memetic Lexicon."}


def text_of(h):
    h = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", h, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def shingles(t, n=8):
    w = re.findall(r"[a-z0-9']+", t.lower())
    return {" ".join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def fetch(url, tries=2):
    key = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest() + ".txt")
    if os.path.exists(key):
        return open(key, encoding="utf-8").read()
    body = ""
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
                raw = r.read(3_000_000)
                body = raw.decode(r.headers.get_content_charset() or "utf-8", "replace")
                break
        except Exception:
            time.sleep(1 + i)
    open(key, "w", encoding="utf-8").write(body)
    return body


_LEADS = {}


def load_leads(titles):
    """Wikipedia leads for many titles, 20 per request (the action API), cached."""
    path = os.path.join(CACHE, "wikipedia-leads.json")
    if os.path.exists(path):
        _LEADS.update(json.load(open(path, encoding="utf-8")))
    todo = [t for t in titles if t not in _LEADS]
    for i in range(0, len(todo), 20):
        batch = todo[i:i + 20]
        q = urllib.parse.urlencode({"action": "query", "format": "json", "prop": "extracts|info", "inprop": "url",
                                    "exintro": 1, "explaintext": 1, "exlimit": 20, "redirects": 1,
                                    "titles": "|".join(batch)})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(urllib.request.Request("https://en.wikipedia.org/w/api.php?" + q, headers=UA),
                                            timeout=30) as r:
                    d = json.loads(r.read())
                break
            except Exception:
                time.sleep(5 * (attempt + 1))
        else:
            continue
        back = {}
        for k in ("normalized", "redirects"):
            for m in d.get("query", {}).get(k, []):
                back[m["to"]] = back.get(m["from"], m["from"])
        for pg in d.get("query", {}).get("pages", {}).values():
            src = back.get(pg["title"], pg["title"])
            src = back.get(src, src)
            if "missing" in pg or not pg.get("extract"):
                _LEADS[src] = None
            else:
                _LEADS[src] = [pg["title"], pg["extract"], pg["fullurl"]]
        for t in batch:
            _LEADS.setdefault(t, None)
        time.sleep(1)
    json.dump(_LEADS, open(path, "w", encoding="utf-8"), ensure_ascii=False)


def wikipedia_lead(title):
    return _LEADS.get(title)


SITES = {"pespmc1.vub.ac.be": "Principia Cybernetica Web", "pcp.vub.ac.be": "Principia Cybernetica Web",
         "medium.com": "Medium", "cfpm.org": "Journal of Memetics (Centre for Policy Modelling)",
         "joelonsoftware.com": "Joel on Software", "www.joelonsoftware.com": "Joel on Software",
         "plato.stanford.edu": "Stanford Encyclopedia of Philosophy"}


def linked_text(url):
    """(page text, page <title>) for a URL, live or from the Wayback Machine."""
    body = fetch(url)
    if len(body) < 500:  # dead: try the Wayback Machine's copy
        body = fetch("https://web.archive.org/web/2019/" + url)
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
    title = re.sub(r"\s+", " ", html.unescape(m.group(1))).strip() if m else ""
    return text_of(body), title


def overlap(page_sh, src_text):
    s = shingles(src_text)
    hit = len(s & page_sh)
    return hit, len(s)


def main():
    pages = wiki.madru_pages()
    load_leads([p["title"] for p in pages])
    credits = {}

    def check(p):
        out = []
        t = text_of(p["html"])
        sh = shingles(t)
        if "(GMG)" in t:
            out.append(GMG)
        wl = wikipedia_lead(p["title"])
        if wl:
            title, extract, url = wl
            hit, n = overlap(sh, extract)
            if hit >= 5:  # five shared 8-word runs: copied, if from an older revision
                out.append({"kind": "wikipedia", "title": title, "url": url,
                            "history": url.replace("/wiki/", "/w/index.php?action=history&title="),
                            "note": f"Includes text from the Wikipedia article “{title}”, "
                                    "by its contributors, under CC BY-SA."})
        seen = set()
        for u in re.findall(r'href="(https?://[^"]+)"', p["html"]):
            u = html.unescape(u)
            if u in seen or not QUOTED_HOSTS.search(u) or "wikipedia.org" in u:
                continue
            seen.add(u)
            body, title = linked_text(u)
            hit, n = overlap(sh, body)
            if hit >= 40 or (n and hit >= 15 and hit / n >= 0.2):
                host = urllib.parse.urlparse(u).netloc
                site = SITES.get(host) or SITES.get(host.replace("www.", "")) or host
                out.append({"kind": "text", "url": u, "site": site, "title": title, "runs": hit,
                            "note": f"Includes text from {site}."})
        return p["title"], out

    with cf.ThreadPoolExecutor(4) as ex:
        for name, out in ex.map(check, pages):
            if out:
                credits[name] = out
    json.dump(credits, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    kinds = {}
    for v in credits.values():
        for c in v:
            k = c.get("site") or c["kind"] if c["kind"] != "wikipedia" else "wikipedia"
            kinds[k] = kinds.get(k, 0) + 1
    print(f"{len(credits)} of {len(pages)} pages carry outside text -> {OUT}")
    for k, n in sorted(kinds.items(), key=lambda x: -x[1]):
        print(f"  {k}: {n}")


if __name__ == "__main__":
    main()
