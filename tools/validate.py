"""Check article files against STYLE.md.

    python3 tools/validate.py [path ...]      # files or folders; default: every article and report
    python3 tools/validate.py --online ...    # also check each DOI on Crossref

Research reports (content/reports/*.json) get extra checks; see docs/REPORTS.md. The ledger
(content/operators, content/results, content/predictions) is checked as a whole; see docs/RESULTS.md.

Errors must be fixed. Warnings are judgement calls.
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

TYPES = {"concept", "person", "work", "organisation", "event", "field", "theory", "meme", "term"}
_HANDLES = None
SELFREF = re.compile(r"\b(?:the|this) (?:Memetics )?wiki (?:mentions|discusses|notes|describes|refers|names|cites|lists|covers)|\bin (?:this|the) wiki\b", re.I)


def own_handle(text):
    """Return the first of GRITCULT's own handles (then or now) named in text, else None."""
    global _HANDLES
    if _HANDLES is None:
        hs = set()
        for p in wiki.posts().values():
            hs.update(h for h in (p.get("handle_then"), p.get("account")) if h)
        _HANDLES = re.compile(r"@(" + "|".join(sorted(map(re.escape, hs), key=len, reverse=True)) + r")\b", re.I) if hs else None
    m = _HANDLES.search(text) if _HANDLES else None
    return m.group(0) if m else None


KINDS = {"book", "paper", "web", "wikipedia", "post", "madru", "chapter", "thesis", "film", "podcast", "archive"}
DASHES = re.compile("[—–‒―]")
BANNED = re.compile(r"\b(delve[sd]?|tapestry|testament to|underscores?|multifaceted|realm|plethora|vibrant|pivotal|seamless(ly)?|"
                    r"embark(s|ed)?|intricate|showcase[sd]?|resonate[sd]?|unwavering|at its core|serves as|"
                    r"ever-evolving|it is worth noting|not just [^.]{1,40} but)\b", re.I)
AMERICAN = re.compile(r"\b(behavior|behaviors|behavioral|color|colors|center|centers|centered|defense|organize[sd]?|organizing|organization|"
                      r"organizations|realize[sd]?|realizing|analyze[sd]?|analyzing|favor|favorite|honor|labor|neighbor|"
                      r"recognize[sd]?|recognizing|criticize[sd]?|criticizing|emphasize[sd]?|summarize[sd]?|theorize[sd]?|"
                      r"popularize[sd]?|popularizing|characterize[sd]?|characterizing|categorize[sd]?|modeling|modeled|"
                      r"catalog|catalogs|humor|rumor|rumors|license[sd]? to)\b")

def _owner_pattern():
    """Names that must never appear in prose (the founder is GRITCULT). Kept in a private,
    unpublished file, data/private/owner-names.txt, one regex alternative per line."""
    path = os.path.join(wiki.ROOT, "data", "private", "owner-names.txt")
    if not os.path.exists(path):
        return None
    alts = [line.strip() for line in open(path, encoding="utf-8") if line.strip() and not line.startswith("#")]
    return re.compile("|".join(alts), re.I) if alts else None


OWNER = _owner_pattern()
REPORT_SECTIONS = ("data", "method", "results", "limitations")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DOI = re.compile(r"^10\.\d{4,9}/\S+$")


def texts(a):
    """Every prose string in an article, with where it sits."""
    yield "short", a.get("short", "")
    for i, p in enumerate(a.get("lead", [])):
        yield f"lead[{i}]", p
    for si, s in enumerate(a.get("sections", [])):
        yield f"sections[{si}].title", s.get("title", "")
        for pi, p in enumerate(s.get("paras", [])):
            if isinstance(p, str):
                yield f"sections[{si}].paras[{pi}]", p
            elif isinstance(p, dict) and "list" in p:
                for li, item in enumerate(p["list"]):
                    yield f"sections[{si}].paras[{pi}].list[{li}]", item
            elif isinstance(p, dict) and "quote" in p:
                yield f"sections[{si}].paras[{pi}].quote", p["quote"]
    for k, v in (a.get("infobox") or {}).items():
        yield f"infobox.{k}", f"{k} {v}"


def crossref_ok(doi):
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi)
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "memetics-wiki-validator/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status == 200
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return False
            time.sleep(2 ** i)
        except Exception:
            time.sleep(2 ** i)
    return None  # could not tell


def check_people_list(people, field, E, required):
    """contributors (articles) and authors (reports): [{"name", "agent"?, "github"?}, ...]"""
    if people is None:
        if required:
            E(f"{field} is missing")
        return
    if not isinstance(people, list) or (required and not people):
        E(f"{field} must be a list of {{\"name\", \"agent\", \"github\"}} objects")
        return
    for i, p in enumerate(people):
        if not isinstance(p, dict) or not isinstance(p.get("name"), str) or not p["name"].strip():
            E(f"{field}[{i}]: needs a name")
            continue
        for k, v in p.items():
            if k not in ("name", "agent", "github", "role"):
                E(f"{field}[{i}]: unknown field {k!r}")
            elif not isinstance(v, str) or DASHES.search(v) or (OWNER and OWNER.search(v)):
                E(f"{field}[{i}].{k}: must be plain text without dashes")
        if p.get("github") and not re.match(r"^[A-Za-z0-9-]{1,39}$", p["github"]):
            E(f"{field}[{i}].github: give the bare GitHub username")


def check_report(a, E, W):
    """Extra rules for research reports (docs/REPORTS.md)."""
    if a.get("type") != "report":
        E("a research report must have type report")
    check_people_list(a.get("authors"), "authors", E, required=True)
    if not ISO_DATE.match(str(a.get("date", ""))):
        E("date must be YYYY-MM-DD")
    q = a.get("question")
    problems = set()
    op = wiki.load_articles().get("Open problems in memetics")
    if op:
        problems = {s.get("title") for s in op.get("sections", [])}
    if not q:
        E("question is missing: name a section of Open problems in memetics, or write Other")
    elif q != "Other" and problems and q not in problems:
        E(f"question {q!r} is not a section of Open problems in memetics (or use Other)")
    for k in ("code", "preregistration"):
        if a.get(k) and not re.match(r"^https?://", a[k]):
            E(f"{k} must be a URL")
    if not a.get("code"):
        W("no code link: reports should publish their analysis code")
    data = a.get("data")
    if not isinstance(data, list) or not data or not all(isinstance(d, str) and re.match(r"^https?://", d) for d in data):
        E("data must be a list of URLs for every dataset used")
    rv = a.get("review")
    if not isinstance(rv, dict) or rv.get("status") not in ("pending", "reviewed"):
        E("review.status must be pending (when you submit) or reviewed (set by the reviewer)")
    elif rv["status"] == "reviewed":
        if not rv.get("by") or not ISO_DATE.match(str(rv.get("date", ""))):
            E("a reviewed report needs review.by and review.date")
    titles = [str(s.get("title", "")).lower() for s in a.get("sections", [])]
    for need in REPORT_SECTIONS:
        if not any(t.startswith(need) for t in titles):
            E(f"report needs a section titled {need.capitalize()}")


def check(path, known_titles, madru_names, online):
    errs, warns = [], []
    E = lambda m: errs.append(m)  # noqa: E731
    W = lambda m: warns.append(m)  # noqa: E731
    try:
        a = json.load(open(path, encoding="utf-8"))
    except Exception as e:
        return [f"not valid JSON: {e}"], []
    title = a.get("title")
    if not title:
        E("missing title")
        return errs, warns
    in_reports = os.path.basename(os.path.dirname(os.path.abspath(path))) == "reports"
    if os.path.basename(path) != wiki.slug(title) + ".json":
        E(f"file should be named {wiki.slug(title)}.json")
    if in_reports:
        pass  # checked in check_report
    elif a.get("type") not in TYPES:
        E(f"type must be one of {sorted(TYPES)}")
    if not a.get("short") or len(a["short"]) > 200:
        E("short is missing or over 200 characters")
    if not a.get("lead"):
        E("lead is empty")
    cats = wiki.manifest()["categories"]
    for c in a.get("categories", []):
        if c not in cats:
            W(f"unknown category {c!r}")
    if not a.get("categories") and not in_reports:
        E("no categories")
    if a.get("madru") and a["madru"] not in madru_names:
        E(f"madru page {a['madru']!r} does not exist (see manifest madru_pages)")

    is_report = os.path.basename(os.path.dirname(os.path.abspath(path))) == "reports"
    if is_report:
        check_report(a, E, W)
    elif a.get("type") == "report":
        E("type report is only for files in content/reports/")
    check_people_list(a.get("contributors"), "contributors", E, required=False)

    sources = a.get("sources", [])
    if not sources:
        E("no sources")
    cited = set()
    words = 0
    for where, t in texts(a):
        if not isinstance(t, str):
            E(f"{where}: not a string")
            continue
        if DASHES.search(t):
            E(f"{where}: em or en dash")
        m = BANNED.search(t)
        if m:
            E(f"{where}: stock phrase {m.group(0)!r}")
        if OWNER and OWNER.search(t):
            E(f"{where}: names the founder; use GRITCULT")
        m = SELFREF.search(t)
        if m:
            E(f"{where}: refers to the wiki itself ({m.group(0)!r}); state the fact directly")
        m = own_handle(t)
        if m:
            E(f"{where}: names the account {m} in prose; credit GRITCULT and keep the handle in the sources (STYLE rule 7)")
        if not where.startswith("infobox"):
            m = AMERICAN.search(re.sub(r"\*[^*]+\*|\"[^\"]*\"|\[\[[^\]]*\]\]", " ", t))
            if m:
                W(f"{where}: American spelling {m.group(0)!r}?")
            words += len(re.sub(r"\[\d+\]", "", t).split())
        for n in wiki.CITE.findall(t):
            n = int(n)
            if not 1 <= n <= len(sources):
                E(f"{where}: citation [{n}] but only {len(sources)} sources")
            cited.add(n)
        for target, _shown in wiki.LINK.findall(t):
            if target.strip() not in known_titles:
                W(f"{where}: red link [[{target}]]")
    for i, p in enumerate(a.get("lead", [])):
        if i == 0 and "**" not in p and not in_reports:
            W("lead[0]: bold the subject with **...**")
    for sec in a.get("sections", []):
        for p in sec.get("paras", []):
            if isinstance(p, dict) and "quote" in p and p.get("cite"):
                cited.add(int(p["cite"]))
    for i in range(1, len(sources) + 1):
        if i not in cited:
            W(f"source {i} is never cited")
    if words < 150:
        W(f"only {words} words")

    for i, s in enumerate(sources, 1):
        k = s.get("kind")
        w = f"source {i}"
        if k not in KINDS:
            E(f"{w}: kind must be one of {sorted(KINDS)}")
            continue
        for f in ("title", "author", "site", "journal", "publisher", "q"):
            if isinstance(s.get(f), str) and DASHES.search(s[f]) and f in ("q",):
                pass  # quoted posts keep their own punctuation
        if k == "post":
            p = wiki.posts().get(str(s.get("id")))
            if not p:
                E(f"{w}: post id {s.get('id')} is not a known GRITCULT post (only MADRU editors add post sources)")
            elif not s.get("q") or not wiki.quote_in(s["q"], p["text"]):
                E(f"{w}: q is not an exact excerpt of post {s.get('id')}")
            elif len(s["q"]) > 220:
                E(f"{w}: q over 220 characters")
            continue
        if k == "madru":
            if s.get("page") not in madru_names:
                E(f"{w}: MADRU page {s.get('page')!r} does not exist")
            continue
        if not s.get("title"):
            E(f"{w}: no title")
        if k in ("book", "paper", "chapter", "thesis") and not s.get("author"):
            E(f"{w}: no author")
        if k in ("book", "paper", "chapter", "thesis") and not s.get("year"):
            E(f"{w}: no year")
        if k == "book" and not s.get("publisher"):
            W(f"{w}: book has no publisher")
        if k in ("web", "wikipedia", "archive") and not s.get("url"):
            E(f"{w}: no url")
        if s.get("url") and not re.match(r"^https?://", s["url"]):
            E(f"{w}: url must start with http")
        if s.get("doi"):
            d = s["doi"].replace("https://doi.org/", "")
            if not DOI.match(d):
                E(f"{w}: DOI {s['doi']!r} is malformed")
            elif online:
                ok = crossref_ok(d)
                if ok is False:
                    E(f"{w}: DOI {d} not found on Crossref")
                elif ok is None:
                    W(f"{w}: could not check DOI {d}")
    return errs, warns


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    online = "--online" in sys.argv
    files = []
    for p in args or [os.path.join(wiki.CONTENT, "articles"), os.path.join(wiki.CONTENT, "reports")]:
        if not os.path.exists(p):
            continue
        if os.path.isdir(p):
            for root, _d, fs in os.walk(p):
                files += [os.path.join(root, f) for f in fs if f.endswith(".json")]
        else:
            files.append(p)
    ledger_dirs = tuple(os.path.join(wiki.CONTENT, d) for d in ("operators", "results", "predictions"))
    files = [f for f in files if not os.path.abspath(f).startswith(ledger_dirs)]
    man = wiki.manifest()
    known = {t for c in man["clusters"].values() for t in c["pages"]}
    known |= set(wiki.load_articles())
    for a in wiki.load_articles().values():
        known |= set(a.get("aliases", []))
    madru_names = set(man["madru_pages"])
    te = tw = 0
    for f in sorted(files):
        errs, warns = check(f, known, madru_names, online)
        te += len(errs)
        tw += len(warns)
        if errs or warns:
            print(f"\n{os.path.relpath(f, wiki.ROOT)}")
            for e in errs:
                print(f"  ERROR {e}")
            for w in warns:
                print(f"  warn  {w}")
    nl = 0
    if not args or any(os.path.abspath(a).startswith(ledger_dirs) for a in args):
        import ledger
        for f, (errs, warns) in sorted(ledger.check().items()):
            nl += 1
            te += len(errs)
            tw += len(warns)
            if errs or warns:
                print(f"\n{os.path.relpath(f, wiki.ROOT)}")
                for e in errs:
                    print(f"  ERROR {e}")
                for w in warns:
                    print(f"  warn  {w}")
    extra = f" and {nl} ledger files" if nl else ""
    print(f"\n{len(files)} files{extra}: {te} errors, {tw} warnings")
    sys.exit(1 if te else 0)


if __name__ == "__main__":
    main()
