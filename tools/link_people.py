#!/usr/bin/env python3
"""Link the first plain-text mention of each person to their people page.

For every article, finds the first mention, in lead and section prose (not
quotes, headings, infoboxes or sources), of a person who has a page in
content/articles/people/ and whom the article does not already link to,
and turns it into [[Title]] or [[Title|text as written]].

Skips: a page's own subject; names shared by two pages; single-word names
(too risky, except a short safe list); mentions inside an existing [[link]],
inside **bold** or inside a longer capitalised name.

    python3 tools/link_people.py            # dry run: counts and samples
    python3 tools/link_people.py --write    # rewrite the article files
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
import wiki

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARTS = os.path.join(ROOT, "content", "articles")
LINK = re.compile(r"\[\[([^\[\]|]+)(?:\|([^\[\]]+))?\]\]")
SINGLE_OK = {"Aristotle", "Porphyry", "Boethius", "Kode9"}
NOT_PEOPLE = {"Hampster Dance", "Hamster Dance", "Nimble America"}  # aliases on people pages that name a thing
PEOPLE_JSON = os.path.join(ROOT, "data", "people.json")


def load():
    out = []
    for c in sorted(os.listdir(ARTS)):
        d = os.path.join(ARTS, c)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                p = os.path.join(d, f)
                out.append((c, p, json.load(open(p, encoding="utf-8"))))
    return out


def names_for(arts):
    key = {}  # lowercased title/alias -> article title (all articles), as build.py resolves
    for _, _, a in arts:
        key.setdefault(a["title"].lower(), a["title"])
    for _, _, a in arts:
        for al in a.get("aliases", []):
            key.setdefault(al.lower(), a["title"])
    owners = {}  # surface name -> set of people titles
    for c, _, a in arts:
        if c != "people":
            continue
        t = a["title"]
        forms = {t, re.sub(r"\s*\([^)]*\)$", "", t)} | set(a.get("aliases", []))
        for n in forms:
            n = n.strip()
            if len(n.split()) < 2 and n not in SINGLE_OK:
                continue
            if len(n) < 5 or n in NOT_PEOPLE:
                continue
            owners.setdefault(n, set()).add(t)
    # a surface form that is also the title of a non-person article is not a person mention
    nonperson = {a["title"] for c, _, a in arts if c != "people"}
    names = {n: next(iter(ts)) for n, ts in owners.items() if len(ts) == 1 and n not in nonperson}
    return key, names


def linked_targets(text, key):
    out = set()
    for m in LINK.finditer(text):
        out.add(key.get(m.group(1).strip().lower(), m.group(1).strip()))
    return out


def protected_spans(s):
    spans = [m.span() for m in LINK.finditer(s)]
    spans += [m.span() for m in re.finditer(r"\*\*[^*]+\*\*", s)]
    return spans


def find_mention(s, name):
    pat = re.compile(r"(?<![\w\-])" + re.escape(name) + r"(?![\w\-])")
    spans = protected_spans(s)
    for m in pat.finditer(s):
        a, b = m.span()
        if any(x <= a < y or x < b <= y for x, y in spans):
            continue
        before = s[:a]
        after = s[b:]
        if re.search(r"[A-Z][\w\.'’\-]*\s$", before):  # part of a longer name, e.g. "Mary Ann Smith"
            continue
        if re.match(r"\s[A-Z][a-z]", after) and not re.match(r"\s(?:In|The|A|An|And|But|He|She|It|They|His|Her|This|That)\b", after):
            continue
        if re.match(r"\s?\(", after) and re.match(r"\s?\((?:[a-z]|\d)", after) is None:
            pass
        return a, b
    return None


def fields(a):
    """Yield (getter, setter) for each prose string we may edit."""
    lead = a.get("lead", [])
    for i in range(len(lead)):
        yield (lambda i=i: lead[i]), (lambda v, i=i: lead.__setitem__(i, v))
    for s in a.get("sections", []):
        paras = s.get("paras", [])
        for i, p in enumerate(paras):
            if isinstance(p, str):
                yield (lambda i=i, paras=paras: paras[i]), (lambda v, i=i, paras=paras: paras.__setitem__(i, v))
            elif isinstance(p, dict) and "list" in p:
                lst = p["list"]
                for j in range(len(lst)):
                    yield (lambda j=j, lst=lst: lst[j]), (lambda v, j=j, lst=lst: lst.__setitem__(j, v))


def all_text(a):
    parts = list(a.get("lead", []))
    for s in a.get("sections", []):
        for p in s.get("paras", []):
            if isinstance(p, str):
                parts.append(p)
            elif isinstance(p, dict):
                parts.extend(p.get("list", []))
                parts.append(p.get("quote", ""))
                parts.append(p.get("by", ""))
    parts.extend(str(v) for v in (a.get("infobox") or {}).values())
    return "\n".join(parts)


def main():
    write = "--write" in sys.argv
    arts = load()
    key, names = names_for(arts)
    # a page with a qualifier, e.g. "Paul Marsden (psychologist)", shares its name with someone else:
    # link a bare form of it only in articles where the inventory found that name
    seen = {}
    for k, v in json.load(open(PEOPLE_JSON, encoding="utf-8")).items():
        for t in v.get("articles", []):
            seen.setdefault(k, set()).add(t)
    def allowed(name, t, here):
        if "(" not in t or name == t:
            return True
        return here in seen.get(name, set())
    # longest names first so "Thomas Robert Malthus" wins over "Robert Malthus"
    order = sorted(names, key=len, reverse=True)
    total, touched, samples = 0, 0, []
    for c, path, a in arts:
        done = linked_targets(all_text(a), key)
        done.add(a["title"])
        added = 0
        for name in order:
            t = names[name]
            if t in done or not allowed(name, t, a["title"]):
                continue
            for get, put in fields(a):
                s = get()
                hit = find_mention(s, name)
                if hit:
                    x, y = hit
                    text = s[x:y]
                    rep = f"[[{t}]]" if text == t else f"[[{t}|{text}]]"
                    put(s[:x] + rep + s[y:])
                    done.add(t)
                    added += 1
                    if text != t or "-v" in sys.argv:
                        samples.append(f"{a['title']}: {text} -> {t}")
                    break
        if added:
            total += added
            touched += 1
            if write:
                raw = open(path, encoding="utf-8").read()
                m = re.match(r"\{\n( +)\"", raw)
                ind = len(m.group(1)) if m else 2
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(a, f, ensure_ascii=False, indent=ind)
                    f.write("\n")
    print(f"{len(names)} person names; {total} links added in {touched} articles" + ("" if write else " (dry run)"))
    for s in samples:
        print("  " + s)


if __name__ == "__main__":
    main()
