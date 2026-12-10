#!/usr/bin/env python3
"""List every real person the wiki's prose mentions, and whether they have a page.

Candidates come from [[links]] and from runs of capitalised words in the lead,
sections and infobox (not the source list). Each candidate is looked up on English
Wikipedia, with redirects followed, and kept if Wikidata says it is a human (P31 = Q5).
Results are cached in data/cache/people-lookup.json and written to data/people.json:

  {"Richard Dawkins": {"qid": "Q44461", "wikipedia": "Richard Dawkins",
                       "page": "Richard Dawkins" or null, "articles": [...], "mentions": n}}

Usage: python3 tools/people_inventory.py
"""
import json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from wiki import ROOT, load_articles  # noqa: E402

CACHE = os.path.join(ROOT, "data", "cache", "people-lookup.json")
OUT = os.path.join(ROOT, "data", "people.json")
UA = "memetics-wiki-people/1.0 (static encyclopaedia build)"
API = "https://en.wikipedia.org/w/api.php"

PARTICLE = r"(?:de|del|della|van|von|der|den|le|la|di|da|du|dos|bin|al|ibn)"
WORD = r"(?:(?:Mc|Mac|De|Le|La|Di|Du|O')?[A-Z][a-zà-öø-ÿ'’]+(?:-[A-Z][a-zà-öø-ÿ'’]+)?|[A-Z]\.)"
NAME = re.compile(rf"\b{WORD}(?:\s+(?:{PARTICLE}\s+)?{WORD}){{1,3}}")
LINK = re.compile(r"\[\[([^\]|#]+)(?:\|[^\]]*)?\]\]")
# people the prose links who have no English Wikipedia article of their own
EXTRA = {"Derek Gatherer", "Hans-Cees Speel", "Mike Knoop", "Pablo Moscato", "Hugo Mercier",
         "Emmanuel Sander", "Porphyry", "David Hull", "Andy Clark", "William Durham",
         "Clark McPhail", "Deidre LaCarte", "Mary McGlohon", "Luke McCrohon", "Adam McNamara",
         "William McDougall", "Saunders MacLane"}
STOP = {"The", "A", "An", "In", "On", "At", "By", "For", "From", "His", "Her", "Their",
        "This", "That", "These", "Those", "It", "As", "When", "After", "Before", "During"}


def prose(a):
    parts = list(a.get("lead", []))
    for s in a.get("sections", []):
        for p in s.get("paras", []):
            if isinstance(p, str):
                parts.append(p)
            elif "list" in p:
                parts.extend(p["list"])
            elif "quote" in p:
                parts.append(p.get("by", ""))
    parts.extend(str(v) for v in (a.get("infobox") or {}).values())
    return "\n".join(parts)


def candidates(text):
    out = set(m.strip() for m in LINK.findall(text))
    plain = LINK.sub(lambda m: m.group(0)[2:-2].split("|")[-1], text)
    plain = re.sub(r"\*\*|\*|\[\d+\]", "", plain)
    for m in NAME.finditer(plain):
        words = m.group(0).split()
        while words and words[0] in STOP:
            words = words[1:]
        if len(words) >= 2:
            out.add(" ".join(words))
    return out


def api(params):
    params.update({"format": "json", "formatversion": "2"})
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            return json.load(urllib.request.urlopen(req, timeout=60))
        except Exception as e:  # noqa: BLE001
            print(f"  retry {attempt + 1}: {e}", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    raise SystemExit("Wikipedia API kept failing")


def lookup(names, cache):
    todo = [n for n in names if n not in cache]
    print(f"{len(names)} candidates, {len(todo)} to look up", file=sys.stderr)
    for i in range(0, len(todo), 50):
        batch = todo[i:i + 50]
        r = api({"action": "query", "titles": "|".join(batch), "redirects": 1,
                 "prop": "pageprops", "ppprop": "wikibase_item"})
        q = r.get("query", {})
        norm = {x["from"]: x["to"] for x in q.get("normalized", [])}
        redir = {x["from"]: x["to"] for x in q.get("redirects", [])}
        pages = {p["title"]: p for p in q.get("pages", [])}
        qids = {}
        for n in batch:
            t = norm.get(n, n)
            t = redir.get(t, t)
            p = pages.get(t)
            qid = (p or {}).get("pageprops", {}).get("wikibase_item") if p and not p.get("missing") else None
            cache[n] = {"wikipedia": t if qid else None, "qid": qid, "human": False}
        json.dump(cache, open(CACHE, "w"), ensure_ascii=False)
        print(f"  {min(i + 50, len(todo))}/{len(todo)}", file=sys.stderr)
        time.sleep(1)
    classify(cache)


def wikidata(ids, props="claims"):
    url = "https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode(
        {"action": "wbgetentities", "ids": "|".join(ids), "props": props, "format": "json"})
    for attempt in range(6):
        try:
            r = json.load(urllib.request.urlopen(
                urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60))
            if "entities" in r:
                return r["entities"]
            print(f"  wikidata error: {str(r)[:120]}", file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            print(f"  wikidata retry {attempt + 1}: {e}", file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    raise SystemExit("Wikidata kept failing")


def classify(cache):
    """Set 'human' from Wikidata P31 for every cached name with a QID not yet checked."""
    todo = sorted({v["qid"] for v in cache.values()
                   if v["qid"] and (not v.get("checked") or "disambig" not in v)})
    for i in range(0, len(todo), 50):
        ents = wikidata(todo[i:i + 50])
        for qid, ent in ents.items():
            p31 = [c["mainsnak"].get("datavalue", {}).get("value", {}).get("id")
                   for c in ent.get("claims", {}).get("P31", [])]
            for v in cache.values():
                if v["qid"] == qid:
                    v["human"] = "Q5" in p31
                    v["name_disambig"] = "Q22808320" in p31
                    v["disambig"] = "Q4167410" in p31 or "Q22808320" in p31
                    v["checked"] = True
        json.dump(cache, open(CACHE, "w"), ensure_ascii=False)
        print(f"  classified {min(i + 50, len(todo))}/{len(todo)}", file=sys.stderr)
        time.sleep(1)


def main():
    arts = list(load_articles().values())
    titles = {a["title"] for a in arts}
    aliases = {}
    for a in arts:
        for al in [a["title"]] + a.get("aliases", []):
            aliases[al] = a["title"]
    found = {}
    for a in arts:
        if a.get("_cluster") == "people":  # bios name people too; count only the subject articles
            continue
        for c in candidates(prose(a)):
            found.setdefault(c, set()).add(a["title"])
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    lookup(sorted(found), cache)
    people = {}
    for n, arts_in in found.items():
        c = cache.get(n, {})
        ambiguous = bool(c.get("name_disambig")) or (n in EXTRA and c.get("disambig"))
        if not (c.get("human") or ambiguous or n in EXTRA):
            continue
        key = n if (ambiguous or not c.get("wikipedia")) else c["wikipedia"]
        e = people.setdefault(key, {"qid": None if ambiguous else c.get("qid"),
                                    "wikipedia": None if ambiguous else c.get("wikipedia"),
                                    "ambiguous": bool(ambiguous), "page": None,
                                    "articles": set(), "names": set()})
        e["articles"] |= arts_in
        e["names"].add(n)
    for key, e in people.items():
        for n in [key] + sorted(e["names"]):
            if n in aliases:
                e["page"] = aliases[n]
                break
        e["articles"].discard(e["page"])
        e["mentions"] = len(e["articles"])
        e["articles"] = sorted(e["articles"])
        e["names"] = sorted(e["names"])
    # person articles whose subject Wikipedia doesn't know still count
    for a in arts:
        if a.get("type") == "person" and not any(e["page"] == a["title"] for e in people.values()):
            people[a["title"]] = {"qid": None, "wikipedia": None, "page": a["title"],
                                  "articles": [], "names": [a["title"]], "mentions": 0}
    people = dict(sorted(people.items(), key=lambda kv: (-kv[1]["mentions"], kv[0])))
    json.dump(people, open(OUT, "w"), ensure_ascii=False, indent=1)
    have = sum(1 for e in people.values() if e["page"])
    print(f"{len(people)} people mentioned; {have} have a page, {len(people) - have} do not")
    print(f"titles known: {len(titles)}")


if __name__ == "__main__":
    main()
