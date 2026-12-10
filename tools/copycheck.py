"""Look for prose copied from Wikipedia or from the MADRU pages.

    python3 tools/copycheck.py            # writes review/copycheck.md

For each article: fetch the full plain text of the Wikipedia article with the
same title (and the one its sources cite, if different), split both into
8-word runs, and list the runs they share. Any shared run is worth a look;
three or more in one passage usually means a copied sentence. Quotations
in double quotes are ignored, since they are meant to match their source.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
import wiki  # noqa: E402

UA = {"User-Agent": "memetics-wiki-copycheck/1.0 (static encyclopaedia build)"}
CACHE = os.path.join(wiki.ROOT, "data", "cache", "wikipedia-full.json")
OUT = os.path.join(wiki.ROOT, "review", "copycheck.md")


def words(t):
    t = re.sub(r"\"[^\"]{0,400}\"|“[^”]{0,400}”", " ", t)  # drop quotations
    t = wiki.LINK.sub(lambda m: m.group(2) or m.group(1), t)
    t = wiki.CITE.sub(" ", t)
    return re.findall(r"[a-z0-9']+", t.lower())


def runs(w, n=8):
    return {" ".join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def prose(a):
    out = list(a.get("lead", []))
    for s in a.get("sections", []):
        for p in s.get("paras", []):
            if isinstance(p, str):
                out.append(p)
            elif isinstance(p, dict) and "list" in p:
                out += p["list"]
    return " ".join(out)


def wp_titles(t, a):
    ts = [t]
    for s in a.get("sources", []):
        if s.get("kind") == "wikipedia" and s.get("url"):
            ts.append(urllib.parse.unquote(s["url"].rsplit("/wiki/", 1)[-1]).replace("_", " "))
    return list(dict.fromkeys(ts))


def fetch(title, cache):
    if title in cache:
        return cache[title]
    q = urllib.parse.urlencode({"action": "query", "format": "json", "prop": "extracts", "explaintext": 1,
                                "redirects": 1, "titles": title})
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://en.wikipedia.org/w/api.php?" + q, headers=UA), timeout=30) as r:
                d = json.loads(r.read())
            pages = list(d.get("query", {}).get("pages", {}).values())
            cache[title] = (pages[0].get("extract") or "") if pages else ""
            time.sleep(0.5)
            return cache[title]
        except Exception:
            time.sleep(5 * (i + 1))
    return ""


def main():
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    madru = {p["title"]: runs(words(re.sub(r"<[^>]+>", " ", p["html"]))) for p in wiki.madru_pages()}
    rows = []
    arts = wiki.load_articles()
    for i, (t, a) in enumerate(sorted(arts.items())):
        mine = runs(words(prose(a)))
        hits = {}
        for wt in wp_titles(t, a):
            shared = mine & runs(words(fetch(wt, cache)))
            if shared:
                hits["Wikipedia: " + wt] = shared
        if a.get("madru"):
            mp = wiki.madru_pages()
            for p in mp:
                if p["title"].lower() == a["madru"].lower() or p["name"].lower() == a["madru"].lower():
                    shared = mine & madru[p["title"]]
                    if shared:
                        hits["MADRU: " + p["title"]] = shared
        if hits:
            rows.append((sum(len(v) for v in hits.values()), t, a["_cluster"], hits))
        if i % 20 == 0:
            json.dump(cache, open(CACHE, "w"), ensure_ascii=False)
    json.dump(cache, open(CACHE, "w"), ensure_ascii=False)
    rows.sort(reverse=True)
    lines = ["# Copy check", "", f"{len(arts)} articles compared with Wikipedia (same title, plus any Wikipedia page they cite) "
             "and with their MADRU page. Each line is an 8-word run that appears in both. Quotations are ignored.", ""]
    for n, t, c, hits in rows:
        lines.append(f"## {t} ({c}): {n} shared runs")
        for src, shared in hits.items():
            lines.append(f"- {src}: " + " | ".join(sorted(shared)[:12]) + (" | ..." if len(shared) > 12 else ""))
        lines.append("")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w").write("\n".join(lines) + "\n")
    print(f"{len(rows)} of {len(arts)} articles share 8-word runs -> {OUT}")
    for n, t, c, _h in rows[:25]:
        print(f"  {n:4} {t} ({c})")


if __name__ == "__main__":
    main()
