#!/usr/bin/env python3
"""Build one dossier per person who has no page yet, for the bio writers.

Reads data/people.json (from tools/people_inventory.py). For each person without a
page it writes data/people-dossiers/<slug>.json with:
  - Wikidata facts (CC0): description, birth and death, citizenship, occupations,
    fields, notable works, employers, education
  - every passage in the wiki's prose that names them, with the article title and
    the source records its citation markers point at (already fact-checked)
  - tier: "full" when three or more articles mention them, else "short"

Usage: python3 tools/people_dossier.py
"""
import json, os, re, sys, time

sys.path.insert(0, os.path.dirname(__file__))
import wiki  # noqa: E402
from people_inventory import wikidata  # noqa: E402

OUT = os.path.join(wiki.ROOT, "data", "people-dossiers")
LABELS = os.path.join(wiki.ROOT, "data", "cache", "wikidata-labels.json")
PROPS = {"P569": "born", "P19": "birthplace", "P570": "died", "P20": "deathplace",
         "P27": "citizenship", "P106": "occupation", "P101": "field", "P800": "notable_work",
         "P108": "employer", "P69": "educated_at", "P135": "movement"}
CITE = re.compile(r"\[(\d+)\]")


def when(v):
    t, prec = v.get("time", ""), v.get("precision", 9)
    m = re.match(r"([+-])(\d+)-(\d\d)-(\d\d)", t)
    if not m:
        return None
    y = int(m.group(2)) * (-1 if m.group(1) == "-" else 1)
    if prec >= 11:
        return f"{y:04d}-{m.group(3)}-{m.group(4)}"
    if prec == 10:
        return f"{y:04d}-{m.group(3)}"
    return str(y) if y > 0 else f"{-y} BC"


def passages(a, names):
    pats = [re.compile(r"(?<!\w)" + re.escape(n) + r"(?!\w)") for n in names]
    paras = list(a.get("lead", []))
    for s in a.get("sections", []):
        for p in s.get("paras", []):
            if isinstance(p, str):
                paras.append(p)
            elif isinstance(p, dict) and "list" in p:
                paras.extend(p["list"])
    for k, v in (a.get("infobox") or {}).items():
        paras.append(f"Infobox {k}: {v}")
    out = []
    for p in paras:
        sents = re.split(r"(?<=[.!?\]])\s+(?=[A-Z\[])", p)
        for i, s in enumerate(sents):
            if any(x.search(s) for x in pats):
                text = s if len(s) > 160 or i + 1 >= len(sents) else s + " " + sents[i + 1]
                srcs = a.get("sources", [])
                cited = sorted({int(n) for n in CITE.findall(text)})
                out.append({"article": a["title"], "text": text,
                            "sources": {str(n): srcs[n - 1] for n in cited if 0 < n <= len(srcs)}})
    return out


def main():
    people = json.load(open(os.path.join(wiki.ROOT, "data", "people.json"), encoding="utf-8"))
    arts = wiki.load_articles()
    todo = {k: v for k, v in people.items() if not v["page"]}
    os.makedirs(OUT, exist_ok=True)
    labels = json.load(open(LABELS)) if os.path.exists(LABELS) else {}

    qids = sorted({v["qid"] for v in todo.values() if v.get("qid")})
    ents = {}
    for i in range(0, len(qids), 50):
        ents.update(wikidata(qids[i:i + 50], props="claims|descriptions|sitelinks/urls"))
        print(f"  entities {min(i + 50, len(qids))}/{len(qids)}", file=sys.stderr)
        time.sleep(1)

    refs = set()
    for e in ents.values():
        for p in PROPS:
            for c in e.get("claims", {}).get(p, []):
                v = c["mainsnak"].get("datavalue", {}).get("value")
                if isinstance(v, dict) and v.get("id"):
                    refs.add(v["id"])
    need = sorted(refs - set(labels))
    for i in range(0, len(need), 50):
        for q, e in wikidata(need[i:i + 50], props="labels").items():
            labels[q] = e.get("labels", {}).get("en", {}).get("value", q)
        json.dump(labels, open(LABELS, "w"), ensure_ascii=False)
        print(f"  labels {min(i + 50, len(need))}/{len(need)}", file=sys.stderr)
        time.sleep(1)

    for key, v in todo.items():
        e = ents.get(v.get("qid") or "", {})
        facts = {}
        for p, name in PROPS.items():
            vals = []
            for c in e.get("claims", {}).get(p, []):
                dv = c["mainsnak"].get("datavalue", {}).get("value")
                if isinstance(dv, dict) and "time" in dv:
                    vals.append(when(dv))
                elif isinstance(dv, dict) and dv.get("id"):
                    vals.append(labels.get(dv["id"], dv["id"]))
            vals = [x for x in vals if x]
            if vals:
                facts[name] = vals[:8]
        names = sorted(set(v["names"]) | ({v["wikipedia"]} if v.get("wikipedia") else set()), key=len, reverse=True)
        found = []
        for t in v["articles"]:
            if t in arts:
                found.extend(passages(arts[t], names))
        d = {
            "name": key,
            "names_in_wiki": v["names"],
            "ambiguous": v.get("ambiguous", False),
            "tier": "full" if v["mentions"] >= 3 else "short",
            "mentioned_in": v["articles"],
            "wikidata": {
                "qid": v.get("qid"),
                "url": f"https://www.wikidata.org/wiki/{v['qid']}" if v.get("qid") else None,
                "description": e.get("descriptions", {}).get("en", {}).get("value"),
                "wikipedia_url": e.get("sitelinks", {}).get("enwiki", {}).get("url"),
                **facts,
            },
            "passages": found,
        }
        json.dump(d, open(os.path.join(OUT, wiki.slug(key) + ".json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    full = sum(1 for v in todo.values() if v["mentions"] >= 3)
    print(f"{len(todo)} dossiers in {os.path.relpath(OUT, wiki.ROOT)}: {full} full, {len(todo) - full} short")


if __name__ == "__main__":
    main()
