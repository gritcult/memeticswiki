"""Build the Memetics Wiki into site/ (a static site for Vercel).

    python3 tools/build.py

Reads content/ (articles, the preserved MADRU pages and their credits, the
timeline, the manifest) and data/ (bibliography, posts). Writes:

  /                         Main Page
  /wiki/<Title>/            articles
  /madru/<Title>/           preserved MADRU originals, and /madru/ (index)
  /timeline/                the timeline of memetics and abstraction
  /bibliography/            searchable bibliography, /bibliography/<area>/
  /portals/, /portal/<x>/   one portal per cluster
  /categories/, /category/<x>/
  /special/all-pages/, /special/wanted-pages/, /special/random/
  /about/, /data/ (+ JSON, CSV and BibTeX downloads)
  search-index.js, sitemap.xml, robots.txt, 404.html, vercel.json
"""
import csv
import datetime
import html
import io
import json
import os
import random
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(__file__))
import wiki  # noqa: E402

SITE = "https://memeticswiki.com"
ROOT = wiki.ROOT
OUT = os.path.join(ROOT, "site")
STATIC = os.path.join(ROOT, "static")
TODAY = datetime.date.today()
EXT = ' target="_blank" rel="noopener"'
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
GRITCULT_WIKI = "https://gritcult.vercel.app/archive/"


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def dmy(iso):
    """'2019-02-18' -> '18 February 2019'; '1976-10' -> 'October 1976'; '1976' -> '1976'."""
    iso = str(iso or "")
    m = re.match(r"^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", iso)
    if not m:
        return iso
    y, mo, d = m.groups()
    if d:
        return f"{int(d)} {MONTHS[int(mo) - 1]} {y}"
    if mo:
        return f"{MONTHS[int(mo) - 1]} {y}"
    return y


def comma(n):
    return f"{n:,}"


def anchor(t):
    return re.sub(r"[^\w]+", "_", t).strip("_") or "section"


def write(path, text):
    full = os.path.join(OUT, path.lstrip("/"))
    if full.endswith("/"):
        full += "index.html"
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)


# ---------------------------------------------------------------- content
M = wiki.manifest()
ARTS = wiki.load_articles()
REPORTS = {k: r for k, r in wiki.load_reports().items() if (r.get("review") or {}).get("status") == "reviewed"}
REPO = "https://github.com/gritcult/memeticswiki"
import ledger  # noqa: E402
LEDGER = ledger.load()
STATUS = ledger.statuses(LEDGER)
MADRU = wiki.madru_pages()
CREDITS_PATH = os.path.join(wiki.CONTENT, "madru", "credits.json")
CREDITS = json.load(open(CREDITS_PATH, encoding="utf-8")) if os.path.exists(CREDITS_PATH) else {}
TL_PATH = os.path.join(wiki.CONTENT, "timeline.json")
TIMELINE = json.load(open(TL_PATH, encoding="utf-8")).get("events", []) if os.path.exists(TL_PATH) else []
BIB_PATH = os.path.join(ROOT, "data", "bibliography.json")
BIB = json.load(open(BIB_PATH, encoding="utf-8")) if os.path.exists(BIB_PATH) else {"areas": {}, "works": []}
POSTS = wiki.posts()
PEOPLE_PATH = os.path.join(ROOT, "data", "people.json")  # from tools/people_inventory.py
PEOPLE_MENTIONS = {}  # person article title -> titles of articles whose prose names them
if os.path.exists(PEOPLE_PATH):
    for _e in json.load(open(PEOPLE_PATH, encoding="utf-8")).values():
        if _e.get("page"):
            PEOPLE_MENTIONS.setdefault(_e["page"], set()).update(_e.get("articles", []))
CLUSTER_NAMES = {
    "foundations": "Memetics", "history": "History of memetics", "nineties": "Memetics as a science",
    "cultural-evolution": "Cultural evolution", "internet": "Internet memes", "warfare": "Meme warfare",
    "edges": "Cybernetics and the occult", "abstraction": "Abstraction", "madru": "MADRU", "research": "Memetics research", "people": "People",
}
CLUSTER_SLUG = {k: k for k in CLUSTER_NAMES}

# title resolution: articles first, then their aliases, then preserved MADRU pages
WIKI_KEY = {}
for t in ARTS:
    WIKI_KEY[t.lower()] = t
for t, a in ARTS.items():
    for al in a.get("aliases", []):
        WIKI_KEY.setdefault(al.lower(), t)
MADRU_KEY = {}
for p in MADRU:
    for k in [p["title"], p["name"], p["name"].replace("_", " ")] + list(p.get("aliases", [])):
        MADRU_KEY.setdefault(k.lower(), p)
MADRU_BY_OLD = {p["slug"]: p for p in MADRU}


def wiki_url(t):
    return "/wiki/" + wiki.slug(t) + "/"


def madru_url(p):
    return "/madru/" + wiki.slug(p["title"]) + "/"


def wanted_url(t):
    return "/special/wanted-pages/#" + wiki.slug(t)


def resolve(target):
    """(url, display title, kind) where kind is 'wiki', 'madru' or 'red'."""
    k = target.strip().lower()
    if k in WIKI_KEY:
        t = WIKI_KEY[k]
        return wiki_url(t), t, "wiki"
    if k in MADRU_KEY:
        p = MADRU_KEY[k]
        return madru_url(p), p["title"], "madru"
    return wanted_url(target.strip()), target.strip(), "red"


# which article was meant to cover each MADRU page
ARTICLE_FOR_MADRU = {}
for t, a in sorted(ARTS.items()):
    if a.get("madru"):
        p = MADRU_KEY.get(a["madru"].lower())
        if p:
            ARTICLE_FOR_MADRU.setdefault(p["title"], t)


def all_texts(a):
    yield from (s for _w, s in _texts(a))


def _texts(a):
    for i, p in enumerate(a.get("lead", [])):
        yield "lead", p
    for s in a.get("sections", []):
        for p in s.get("paras", []):
            if isinstance(p, str):
                yield "body", p
            elif isinstance(p, dict) and "list" in p:
                for item in p["list"]:
                    yield "body", item
            elif isinstance(p, dict) and "quote" in p:
                yield "body", p["quote"]
    for v in (a.get("infobox") or {}).values():
        yield "infobox", str(v)
    for t in a.get("see_also", []):
        yield "see", f"[[{t}]]"


# backlinks and red links
LINKS_HERE = {}   # resolved title -> set of article titles linking to it
RED = {}          # red target -> set of article titles linking to it
for t, a in ARTS.items():
    for s in all_texts(a):
        for target, _shown in wiki.LINK.findall(s):
            url, title, kind = resolve(target)
            if kind == "red":
                RED.setdefault(title, set()).add(t)
            elif title != t:
                LINKS_HERE.setdefault(title, set()).add(t)
for ev in TIMELINE:
    for target, _shown in wiki.LINK.findall(ev.get("text", "")):
        url, title, kind = resolve(target)
        if kind == "red":
            RED.setdefault(title, set()).add("Timeline of memetics")
        else:
            LINKS_HERE.setdefault(title, set()).add("Timeline of memetics")
PLANNED = [(c, t) for c, v in M["clusters"].items() for t in v["pages"]]
for c, t in PLANNED:
    if resolve(t)[2] == "red":
        RED.setdefault(t, set())


# ---------------------------------------------------------------- inline markup
TOKEN = re.compile(r"\[\[([^\[\]|]+)(?:\|([^\[\]]+))?\]\]|\[(\d+)\]|\*\*(.+?)\*\*|(?<![*\w])\*(?![\s*])(.+?)(?<![\s*])\*(?![*\w])")


class Ctx:
    """Citation state for one page: [n] -> numbered footnote, with unique ids."""

    def __init__(self, offset=0):
        self.offset = offset
        self.uses = {}

    def cite(self, n):
        g = self.offset + n
        k = self.uses.get(g, 0) + 1
        self.uses[g] = k
        return f'<sup class="reference" id="cite_ref-{g}-{k}"><a href="#cite_note-{g}">[{g}]</a></sup>'


def link_html(target, shown):
    url, title, kind = resolve(target)
    text = esc(shown if shown is not None else target.strip())
    if kind == "red":
        return f'<a class="new" href="{esc(url)}" title="{esc(title)} (page does not exist yet)">{text}</a>'
    note = " (MADRU original)" if kind == "madru" else ""
    return f'<a href="{esc(url)}" title="{esc(title)}{note}">{text}</a>'


def inline(s, ctx=None):
    s = str(s)
    out, pos = [], 0
    for m in TOKEN.finditer(s):
        out.append(esc(s[pos:m.start()]))
        pos = m.end()
        if m.group(1) is not None:
            out.append(link_html(m.group(1), m.group(2)))
        elif m.group(3) is not None:
            out.append(ctx.cite(int(m.group(3))) if ctx else "")
        elif m.group(4) is not None:
            out.append("<b>" + inline(m.group(4), ctx) + "</b>")
        else:
            out.append("<i>" + inline(m.group(5), ctx) + "</i>")
    out.append(esc(s[pos:]))
    return "".join(out)


def plain(s):
    """Markup stripped, for descriptions and search."""
    s = wiki.LINK.sub(lambda m: m.group(2) or m.group(1), str(s))
    s = wiki.CITE.sub("", s)
    return re.sub(r"\*+", "", s).strip()


# ---------------------------------------------------------------- references
def authors(a):
    if not a:
        return ""
    if isinstance(a, list):
        a = "; ".join(a)
    return esc(a)


def linked(title, url, italic=False):
    t = f"<i>{esc(title)}</i>" if italic else esc(title)
    return f'<a href="{esc(url)}"{EXT}>{t}</a>' if url else t


def fmt_source(s):
    k = s.get("kind")
    au, yr = authors(s.get("author")), s.get("year")
    lead = (f"{au} ({esc(yr)}). " if au and yr else f"{au}. " if au else f"({esc(yr)}). " if yr else "")
    url = s.get("url")
    doi = (s.get("doi") or "").replace("https://doi.org/", "")
    tail = []
    if k == "post":
        p = POSTS.get(str(s.get("id")), {})
        handle = p.get("handle_then") or "GRITCULT"
        acct = p.get("account") or "GRITCULT"
        q = s.get("q", "")
        end = "" if q.rstrip()[-1:] in ".!?\"'" else "."
        who = f"@{esc(handle)}" if handle == acct else f"@{esc(handle)}, now @{esc(acct)}"
        return (f'GRITCULT [{who}] ({dmy(p.get("date"))}). '
                f'<a href="https://x.com/{esc(acct)}/status/{esc(s.get("id"))}"{EXT}><q>{esc(q)}</q></a>{end} X.')
    if k == "madru":
        p = MADRU_KEY.get(str(s.get("page", "")).lower())
        if not p:
            return esc(s.get("page"))
        return (f'&ldquo;<a href="{madru_url(p)}">{esc(p["title"])}</a>&rdquo;. <i>MADRU Memetics Wiki</i>. '
                f'Last edited {esc(p.get("edited", ""))}.')
    if k == "wikipedia":
        return f'&ldquo;{linked(s.get("title", ""), url)}&rdquo;. <i>Wikipedia</i>.'
    if k in ("book", "thesis"):
        out = lead + linked(s.get("title", ""), url, italic=True)
        if s.get("subtitle"):
            out += f": <i>{esc(s['subtitle'])}</i>"
        if k == "thesis":
            out += " (thesis)"
        out += "."
        if s.get("edition"):
            tail.append(esc(s["edition"]) + " edition")
        pub = esc(s.get("publisher") or s.get("institution") or "")
        if s.get("place") and pub:
            pub = esc(s["place"]) + ": " + pub
        if pub:
            tail.append(pub)
        if s.get("pages"):
            tail.append(("pp. " if re.search(r"\d\D+\d", str(s["pages"])) else "p. ") + esc(s["pages"]))
        if s.get("isbn"):
            tail.append("ISBN " + esc(s["isbn"]))
    elif k == "chapter":
        out = lead + f'&ldquo;{linked(s.get("title", ""), url)}&rdquo;.'
        inside = "In "
        if s.get("editor"):
            inside += authors(s["editor"]) + " (ed.), "
        inside += f"<i>{esc(s.get('book') or s.get('journal') or '')}</i>"
        tail.append(inside)
        if s.get("publisher"):
            tail.append(esc(s["publisher"]))
        if s.get("pages"):
            tail.append("pp. " + esc(s["pages"]))
        if s.get("isbn"):
            tail.append("ISBN " + esc(s["isbn"]))
    elif k == "paper":
        out = lead + f'&ldquo;{linked(s.get("title", ""), url if not doi else None)}&rdquo;.'
        j = f"<i>{esc(s.get('journal') or s.get('venue') or '')}</i>" if (s.get("journal") or s.get("venue")) else ""
        vol = esc(s.get("volume", "")) + (f"({esc(s['issue'])})" if s.get("issue") else "")
        bits = " ".join(x for x in [j, vol] if x)
        if s.get("pages"):
            bits += (": " if bits else "pp. ") + esc(s["pages"])
        if bits:
            tail.append(bits)
    else:  # web, archive, film, podcast
        title = s.get("title", "")
        out = (lead if (au or yr) else "") + (
            f"{linked(title, url, italic=True)}." if k in ("film", "podcast") else f"&ldquo;{linked(title, url)}&rdquo;.")
        if s.get("site") or s.get("publisher"):
            tail.append(f"<i>{esc(s.get('site') or s.get('publisher'))}</i>")
        if s.get("date") and not yr:
            tail.append(dmy(s["date"]))
        if k == "archive" and s.get("archived"):
            tail.append(f'Archived from <a href="{esc(s["archived"])}"{EXT}>the original</a>')
    if doi:
        tail.append(f'doi:<a href="https://doi.org/{esc(doi)}"{EXT}>{esc(doi)}</a>')
    if s.get("note"):
        tail.append(esc(s["note"]))
    return out + ("".join(f" {t}." for t in tail))


def references(sources, ctx, offset=0):
    lis = []
    for i, s in enumerate(sources, 1):
        g = offset + i
        n = ctx.uses.get(g, 0)
        if n == 0:
            back = '<span class="backlink">^</span>'
        elif n == 1:
            back = f'<a class="backlink" href="#cite_ref-{g}-1" aria-label="Jump up">^</a>'
        else:
            back = '<span class="backlink">^</span>' + " ".join(
                f'<sup><a href="#cite_ref-{g}-{k}">{chr(96 + k) if k < 27 else k}</a></sup>' for k in range(1, n + 1))
        lis.append(f'<li id="cite_note-{g}">{back} {fmt_source(s)}</li>')
    return f'<ol class="references" start="{offset + 1}">{"".join(lis)}</ol>'


# ---------------------------------------------------------------- chrome
ICON_MENU = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M1 3v2h18V3zm0 8h18V9H1zm0 6h18v-2H1z"/></svg>'
ICON_SEARCH = '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M12.2 13.6a7 7 0 1 1 1.4-1.4l5.4 5.4-1.4 1.4zM3 8a5 5 0 1 0 10 0A5 5 0 0 0 3 8"/></svg>'


def main_menu(kind):
    cls = "wp-menu wp-menu--pinned" if kind == "pinned" else "wp-menu wp-menu--drop"
    ident = ' id="wpMainMenu"' if kind == "drop" else ""
    return f"""<nav class="{cls}"{ident} aria-label="Main menu">
<div class="wp-menu__head">Main menu</div>
<ul>
<li><a href="/">Main page</a></li>
<li><a href="/special/all-pages/">Contents</a></li>
<li><a href="/portals/">Portals</a></li>
<li><a href="/special/random/">Random article</a></li>
<li><a href="/about/">About the wiki</a></li>
</ul>
<h3>Explore</h3>
<ul>
<li><a href="/timeline/">Timeline</a></li>
<li><a href="/bibliography/">Bibliography</a></li>
<li><a href="/madru/">MADRU archive</a></li>
<li><a href="/categories/">Categories</a></li>
</ul>
<h3>Contribute</h3>
<ul>
<li><a href="/agents/">For AI agents</a></li>
<li><a href="/programme/">Research programme</a></li>
<li><a href="/results/">Results ledger</a></li>
<li><a href="/reports/">Research reports</a></li>
<li><a href="/special/wanted-pages/">Wanted pages</a></li>
<li><a href="/data/">Download the data</a></li>
</ul>
<h3>Other projects</h3>
<ul><li><a href="{GRITCULT_WIKI}"{EXT}>GritCult Wiki</a></li></ul>
</nav>"""


HEADER = f"""<a class="wp-skip" href="#content">Jump to content</a>
<header class="wp-header">
<div class="wp-header__start">
<button class="wp-iconbtn wp-menu-btn" type="button" aria-label="Main menu" aria-expanded="false" aria-controls="wpMainMenu">{ICON_MENU}</button>
<a class="wp-logo" href="/" aria-label="Memetics Wiki main page"><span class="wp-logo__icon"><img src="/logo.svg" alt=""></span><span class="wp-logo__text"><span class="wp-logo__word"><b>M</b>emetics <b>W</b>iki</span><span class="wp-logo__tag">The encyclopaedia of memetics</span></span></a>
</div>
<div class="wp-search" role="search">
<button class="search-toggle wp-search__box" type="button" aria-label="Search the Memetics Wiki">{ICON_SEARCH}<span>Search the Memetics Wiki</span></button>
<button class="search-toggle wp-search__btn" type="button">Search</button>
</div>
<div class="wp-header__end">
<a href="/about/">About</a>
<button class="theme-toggle wp-iconbtn" type="button" aria-label="Toggle theme">&#9790;</button>
</div>
{main_menu("drop")}
</header>"""

SEARCH_OVERLAY = """<div class="search-overlay" id="searchOverlay" aria-hidden="true">
<div class="search-box">
<input id="searchInput" type="text" placeholder="Search the Memetics Wiki" autocomplete="off" aria-label="Search">
<button class="search-close" id="searchClose" aria-label="Close search" type="button">&times;</button>
<div class="search-results" id="searchResults"></div>
</div>
</div>"""

HEAD = """<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<script>try{{var t=localStorage.getItem("mw_theme");if(t)document.documentElement.setAttribute("data-theme",t);}}catch(e){{}}</script>
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{ogtype}">
<meta property="og:site_name" content="Memetics Wiki">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{site}/og.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/logo.svg" type="image/svg+xml">
<link rel="stylesheet" href="/wiki.css">
<link rel="stylesheet" href="/site.css">
</head><body>
"""


def footer(edited=None):
    when = f"<p>This page was last edited on {dmy(edited)}.</p>" if edited else ""
    return f"""<footer class="wp-footer">
<div class="wp-footer__row">
<div>
{when}
<p>Text is available under the <a href="https://creativecommons.org/licenses/by-sa/4.0/"{EXT}>Creative Commons Attribution-ShareAlike 4.0 License</a>. Quoted and credited material belongs to its authors. Bibliography data comes from <a href="https://openalex.org"{EXT}>OpenAlex</a> (CC0).</p>
<ul>
<li><a href="/about/">About the Memetics Wiki</a></li>
<li><a href="/madru/">MADRU archive</a></li>
<li><a href="/data/">Data</a></li>
<li><a href="/special/wanted-pages/">Wanted pages</a></li>
<li><a href="/agents/">For AI agents</a></li>
<li><a href="{REPO}"{EXT}>Source on GitHub</a></li>
<li><a href="{GRITCULT_WIKI}"{EXT}>GritCult Wiki</a></li>
</ul>
</div>
<span class="wp-footer__badge"><img src="/logo.svg" alt="">A MADRU project</span>
</div>
</footer>"""


def page(title, desc, path, side, main, edited=None, ogtype="article"):
    full_title = title if title == "Memetics Wiki" else f"{title} - Memetics Wiki"
    return (HEAD.format(title=esc(full_title), desc=esc(desc), url=SITE + path, site=SITE, ogtype=ogtype)
            + HEADER
            + f'\n<div class="wp-page">\n<aside class="wp-side"><div class="wp-side__sticky">{side}</div></aside>\n'
            + f'<main class="wp-main" id="content">\n{main}\n</main>\n</div>\n'
            + footer(edited) + "\n" + SEARCH_OVERLAY
            + '\n<script src="/site.js"></script>\n</body></html>\n')


def toc(sections):
    """sections: [(id, title, level)]"""
    out, open_sub = [], False
    n = 0
    for sid, t, level in sections:
        if level >= 3:
            if not open_sub:
                out.append("<ol>")
                open_sub = True
            out.append(f'<li><a href="#{sid}">{esc(t)}</a></li>')
        else:
            if open_sub:
                out.append("</ol>")
                open_sub = False
            if out:
                out.append("</li>")
            n += 1
            out.append(f'<li><a href="#{sid}"><span class="tocnum">{n}</span>{esc(t)}</a>')
    if open_sub:
        out.append("</ol>")
    if out:
        out.append("</li>")
    return (f'<details class="wp-toc" open><summary>Contents</summary><ol>'
            f'<li><a href="#top">(Top)</a></li>{"".join(out)}</ol></details>')


def titlebar(title_html, extra=""):
    return f'<div class="wp-titlebar" id="top"><h1 class="wp-title">{title_html}</h1>{extra}</div>'


def toolbar(left, right, tools=""):
    def tabs(items, extra=""):
        lis = "".join(f'<li class="{"sel" if sel else ""}"><a href="{esc(href)}"{ext}>{esc(label)}</a></li>'
                      for label, href, sel, ext in items)
        return f'<ul class="wp-tabs">{lis}{extra}</ul>'
    tools_html = (f'<li><details class="wp-tools"><summary>Tools</summary>'
                  f'<div class="wp-tools__menu">{tools}</div></details></li>') if tools else ""
    return f'<nav class="wp-toolbar" aria-label="Page tools">{tabs(left)}{tabs(right, tools_html)}</nav>'


def tools_menu(links_here=None, cite=None):
    out = ""
    if links_here is not None:
        out += "<h4>What links here</h4>"
        out += ("".join(f'<a href="{esc(u)}">{esc(n)}</a>' for n, u in links_here)
                if links_here else '<span class="none">No pages link here yet.</span>')
    out += '<h4>This page</h4><button type="button" data-copy>Copy link</button>'
    if cite:
        out += f'<button type="button" data-copy="{esc(cite)}">Cite this page</button>'
    out += '<button type="button" data-print>Printable version</button>'
    return out


SITESUB = '<div class="wp-sitesub">From the Memetics Wiki, the encyclopaedia of memetics and abstraction</div>'


def catlinks(cats, label="Categories", href="/categories/"):
    lis = "".join(f'<li><a href="{esc(h)}">{esc(n)}</a></li>' for n, h in cats)
    return f'<div class="catlinks"><a href="{href}">{label}</a>: <ul>{lis}</ul></div>'


def cat_url(c):
    return "/category/" + wiki.slug(c) + "/"


def simple_page(path, title, desc, body_html, sections=None, title_html=None):
    side = toc(sections) if sections else main_menu("pinned")
    main = (titlebar(title_html or esc(title))
            + toolbar([("Special page" if path.startswith("/special/") else "Page", path, True, "")], [], tools_menu())
            + f'<div class="wp-body">{body_html}</div>')
    write(path, page(title, desc, path, side, main, ogtype="website"))


# ---------------------------------------------------------------- articles
TYPE_LABEL = {"concept": "Concept", "person": "Person", "work": "Work", "organisation": "Organisation",
              "event": "Event", "field": "Field", "theory": "Theory", "meme": "Internet meme", "term": "Term"}


def person_html(p):
    """A contributor or report author: name, the AI agent they worked with or are, and a GitHub link."""
    name = esc(p.get("name", ""))
    if p.get("github"):
        name = f'<a href="https://github.com/{esc(p["github"])}"{EXT}>{name}</a>'
    extra = [esc(x) for x in (p.get("role"), p.get("agent")) if x]
    return name + (f" ({', '.join(extra)})" if extra else "")


def contributors_html(people, rel):
    if not people:
        return ""
    return ('<p class="contributors"><b>Contributors:</b> ' + "; ".join(person_html(p) for p in people)
            + f'. The <a href="{REPO}/commits/main/{rel}"{EXT}>page history</a> records every change.</p>')


def article_cite(t):
    return f'"{t}". Memetics Wiki. {SITE}{wiki_url(t)} (retrieved {dmy(TODAY.isoformat())}).'


def render_article(t, a):
    ctx = Ctx()
    sections, body = [], []
    used_ids = set()

    def sid_for(title):
        base = anchor(title)
        sid, i = base, 2
        while sid in used_ids:
            sid, i = f"{base}_{i}", i + 1
        used_ids.add(sid)
        return sid

    lead = "".join(f"<p>{inline(p, ctx)}</p>" for p in a.get("lead", []))
    for s in a.get("sections", []):
        level = int(s.get("level", 2))
        sid = sid_for(s.get("title", ""))
        sections.append((sid, s.get("title", ""), level))
        tag = "h3" if level >= 3 else "h2"
        parts = []
        for p in s.get("paras", []):
            if isinstance(p, str):
                parts.append(f"<p>{inline(p, ctx)}</p>")
            elif isinstance(p, dict) and "list" in p:
                parts.append("<ul>" + "".join(f"<li>{inline(x, ctx)}</li>" for x in p["list"]) + "</ul>")
            elif isinstance(p, dict) and "quote" in p:
                c = ctx.cite(int(p["cite"])) if p.get("cite") else ""
                by = f"<footer>{inline(p['by'], ctx)}</footer>" if p.get("by") else ""
                parts.append(f'<blockquote class="wq"><p>{inline(p["quote"], ctx)}{c}</p>{by}</blockquote>')
        body.append(f'<{tag} id="{sid}">{esc(s.get("title", ""))}</{tag}>\n' + "\n".join(parts))

    if a.get("type") == "person":
        ment = sorted((LINKS_HERE.get(t, set()) | PEOPLE_MENTIONS.get(t, set())) - {t}, key=str.lower)
        if ment:
            sid = sid_for("In the Memetics Wiki")
            sections.append((sid, "In the Memetics Wiki", 2))
            body.append(f'<h2 id="{sid}">In the Memetics Wiki</h2><p>Articles that mention {esc(t)}:</p>'
                        '<div class="div-col"><ul>'
                        + "".join(f"<li>{link_html(x, None)}</li>" for x in ment) + "</ul></div>")

    see = [x for x in a.get("see_also", []) if x != t]
    if see:
        sid = sid_for("See also")
        sections.append((sid, "See also", 2))
        body.append(f'<h2 id="{sid}">See also</h2><div class="div-col"><ul>'
                    + "".join(f"<li>{link_html(x, None)}</li>" for x in see) + "</ul></div>")

    ib = a.get("infobox") or {}
    infobox = ""
    if ib:
        rows = "".join(f'<tr><th scope="row">{esc(k)}</th><td>{inline(v, ctx)}</td></tr>' for k, v in ib.items())
        infobox = (f'<table class="infobox"><tbody><tr><th colspan="2" class="ib-above">{esc(t)}</th></tr>'
                   f'<tr><td colspan="2" class="ib-type">{esc(TYPE_LABEL.get(a.get("type"), ""))}</td></tr>'
                   f'{rows}</tbody></table>')

    sources = a.get("sources", [])
    if sources:
        sid = sid_for("References")
        sections.append((sid, "References", 2))
        body.append(f'<h2 id="{sid}">References</h2>' + references(sources, ctx))

    mp = MADRU_KEY.get(a["madru"].lower()) if a.get("madru") else None
    hat = ""
    if mp:
        hat = (f'<p class="hatnote">MADRU\'s original wiki entry on this subject is preserved at '
               f'<a href="{madru_url(mp)}">MADRU: {esc(mp["title"])}</a>.</p>')
    for al in a.get("aliases", [])[:1]:
        pass
    left = [("Article", wiki_url(t), True, "")]
    if mp:
        left.append(("MADRU original", madru_url(mp), False, ""))
    rel = os.path.relpath(a["_file"], ROOT)
    right = [("Read", wiki_url(t), True, ""), ("Edit", f"{REPO}/edit/main/{rel}", False, EXT),
             ("View source", "/data/articles/" + wiki.slug(t) + ".json", False, ""),
             ("View history", f"{REPO}/commits/main/{rel}", False, EXT)]
    here = sorted(LINKS_HERE.get(t, set()))
    links_here = [(n, resolve(n)[0]) for n in here]
    cats = [(c, cat_url(c)) for c in a.get("categories", [])]
    cluster = a["_cluster"]
    cats.append((f"{CLUSTER_NAMES.get(cluster, cluster)} portal", f"/portal/{cluster}/"))
    edited = datetime.date.fromtimestamp(os.path.getmtime(a["_file"])).isoformat()
    main = (titlebar(esc(t))
            + toolbar(left, right, tools_menu(links_here, article_cite(t)))
            + '<div class="wp-body">' + SITESUB + hat + infobox + lead + "\n".join(body)
            + contributors_html(a.get("contributors"), rel) + catlinks(cats) + "</div>")
    desc = a.get("short") or plain((a.get("lead") or [""])[0])[:200]
    write(wiki_url(t), page(t, desc, wiki_url(t), toc(sections), main, edited=edited))


# ---------------------------------------------------------------- MADRU originals
OLD_LINK = re.compile(r'href="/archive/memetics/([^"/]*)/?"')


def madru_html(p):
    def sub(m):
        old = m.group(1)
        q = MADRU_BY_OLD.get(old)
        return f'href="{madru_url(q)}"' if q else 'href="/madru/"'
    return OLD_LINK.sub(sub, p["html"])


def credit_line(c):
    if c["kind"] == "wikipedia":
        return (f'Text from the Wikipedia article <a href="{esc(c["url"])}"{EXT}>&ldquo;{esc(c["title"])}&rdquo;</a> '
                f'by its <a href="{esc(c["history"])}"{EXT}>contributors</a>, under '
                f'<a href="https://creativecommons.org/licenses/by-sa/4.0/"{EXT}>CC BY-SA</a>.')
    if c.get("author"):
        return (f'Definitions marked (GMG) are by {esc(c["author"])}, from the '
                f'<a href="{esc(c["url"])}"{EXT}><i>{esc(c["title"])}</i></a> ({esc(c.get("year", ""))}).')
    title = c.get("title") or c["url"]
    return f'Text from <a href="{esc(c["url"])}"{EXT}>&ldquo;{esc(title)}&rdquo;</a>, <i>{esc(c.get("site", ""))}</i>.'


def render_madru(p):
    url = madru_url(p)
    art = ARTICLE_FOR_MADRU.get(p["title"])
    if not art and p["title"].lower() in WIKI_KEY:
        art = WIKI_KEY[p["title"].lower()]
    left = []
    if art:
        left.append(("Article", wiki_url(art), False, ""))
    left.append(("MADRU original", url, True, ""))
    right = [("Read", url, True, "")]
    if p.get("archived"):
        right.append(("Internet Archive copy", p["archived"], False, EXT))
    banner = (f'<div class="ambox ambox--madru"><p>This is a preserved page from the <a href="/madru/">MADRU Memetics Wiki</a>, '
              f'the wiki GRITCULT started in 2018 for MADRU, the Memetics and Abstraction Decentralised Research Unit. '
              f'It was last edited on {esc(p.get("edited", "an unknown date"))} and is kept here as it was written, '
              f'recovered from the Internet Archive. Notes on the old wiki were often raw research: quotes, links and '
              f'half-formed ideas.</p>'
              + (f'<p>For the encyclopaedia article, see <a href="{wiki_url(art)}">{esc(art)}</a>.</p>' if art else "")
              + "</div>")
    creds = CREDITS.get(p["title"], [])
    credit = ""
    if creds:
        credit = ('<div class="ambox ambox--credit"><p><b>Credits.</b> This page includes text written by others:</p><ul>'
                  + "".join(f"<li>{credit_line(c)}</li>" for c in creds) + "</ul></div>")
    aliases = ""
    if p.get("aliases"):
        aliases = f'<p class="hatnote">Also called: {esc(", ".join(p["aliases"]))}.</p>'
    here = sorted(LINKS_HERE.get(p["title"], set()))
    main = (titlebar(f'<span class="ns">MADRU:</span>{esc(p["title"])}')
            + toolbar(left, right, tools_menu([(n, resolve(n)[0]) for n in here]))
            + '<div class="wp-body">' + '<div class="wp-sitesub">From the MADRU Memetics Wiki, preserved by the Memetics Wiki</div>'
            + banner + credit + aliases + f'<div class="madru-original">{madru_html(p)}</div>'
            + catlinks([("MADRU originals", "/madru/")] + ([("Pages with outside text", "/madru/#credits")] if creds else []))
            + "</div>")
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", p["html"]))).strip()
    desc = f"MADRU original: {p['title']}. " + text[:150]
    write(url, page(f"MADRU: {p['title']}", desc, url, main_menu("pinned"), main))


def render_madru_index():
    rows = []
    for p in sorted(MADRU, key=lambda p: p["title"].lower()):
        art = ARTICLE_FOR_MADRU.get(p["title"]) or WIKI_KEY.get(p["title"].lower())
        cred = CREDITS.get(p["title"], [])
        cl = "; ".join(("Wikipedia" if c["kind"] == "wikipedia" else "Glenn Grant" if c.get("author") else c.get("site", ""))
                       for c in cred)
        ed = p.get("edited", "")
        try:
            ed_sort = datetime.datetime.strptime(ed, "%d %B %Y").date().isoformat()
        except ValueError:
            ed_sort = ed
        rows.append(f'<tr><td><a href="{madru_url(p)}">{esc(p["title"])}</a></td>'
                    f'<td class="num" data-sort="{p.get("words", 0)}">{comma(p.get("words", 0))}</td>'
                    f'<td data-sort="{esc(ed_sort)}">{esc(ed)}</td>'
                    f'<td>{(f"<a href={chr(34)}{wiki_url(art)}{chr(34)}>{esc(art)}</a>") if art else ""}</td>'
                    f'<td>{esc(cl)}</td></tr>')
    total_words = sum(p.get("words", 0) for p in MADRU)
    n_cred = sum(1 for p in MADRU if CREDITS.get(p["title"]))
    body = f"""<p><b>MADRU</b>, the Memetics and Abstraction Decentralised Research Unit, was founded by GRITCULT in 2018 as an open research group on memetics and abstraction. Its wiki ran on Miraheze at memetics.miraheze.org. When the wiki went offline its pages survived in the Internet Archive, and all {len(MADRU)} of them are preserved here, {comma(total_words)} words in all, exactly as they were written.</p>
<p>The Memetics Wiki grew out of this archive. Where an encyclopaedia article covers the same subject, the two link to each other: the article has a <i>MADRU original</i> tab and the original links back to the article.</p>
<h2 id="credits">Credits</h2>
<p>The old wiki was a research notebook, and {n_cred} of its pages copy in text by other writers, sometimes with a link and sometimes without. Nothing has been removed. Instead each of those pages now carries a credit box naming the source: Wikipedia articles (under CC BY-SA), Glenn Grant's <i>Memetic Lexicon</i>, Principia Cybernetica Web, and several blogs. The sources were found by comparing every page with the text of the pages it links to and with the matching Wikipedia article.</p>
<h2 id="pages">All pages</h2>
<p>Select a column heading to sort.</p>
<div class="wp-tablewrap"><table class="wikitable sortable"><thead><tr><th class="sorter">Page</th><th class="sorter num">Words</th><th class="sorter">Last edited</th><th class="sorter">Article</th><th class="sorter">Includes text from</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>"""
    simple_page("/madru/", "MADRU archive", f"All {len(MADRU)} pages of the MADRU Memetics Wiki, preserved.", body,
                sections=[("credits", "Credits", 2), ("pages", "All pages", 2)])


# ---------------------------------------------------------------- timeline
TOPIC_LABEL = {"precursors": "Precursors", "memetics": "Memetics", "cultural evolution": "Cultural evolution",
               "internet memes": "Internet memes", "warfare": "Meme warfare", "cybernetics": "Cybernetics",
               "abstraction": "Abstraction", "markets": "Markets", "MADRU": "MADRU"}


def tl_sorted():
    return sorted(TIMELINE, key=lambda e: (str(e.get("date") or e.get("year")), e.get("text", "")))


def render_timeline():
    evs = tl_sorted()
    if not evs:
        body = '<div class="ambox ambox--notice">The timeline is being written.</div>'
        simple_page("/timeline/", "Timeline of memetics", "A timeline of memetics and abstraction.", body)
        return
    ctx = Ctx()
    groups, order = {}, []
    all_sources = []
    for e in evs:
        y = int(e.get("year") or str(e.get("date"))[:4])
        dec = "Before 1900" if y < 1900 else f"{y // 10 * 10}s"
        if dec not in groups:
            groups[dec] = []
            order.append(dec)
        ctx.offset = len(all_sources)
        text = inline(e.get("text", ""), ctx)
        marks = "" if wiki.CITE.search(e.get("text", "")) else "".join(ctx.cite(i) for i in range(1, len(e.get("sources", [])) + 1))
        all_sources += e.get("sources", [])
        topic = e.get("topic", "")
        groups[dec].append(f'<li data-topic="{esc(topic)}"><span class="tl-date">{esc(dmy(e.get("date") or e.get("year")))}</span>'
                           f'<span>{text}{marks}<span class="tl-topic">{esc(TOPIC_LABEL.get(topic, topic))}</span></span></li>')
    ctx.offset = 0
    topics = sorted({e.get("topic", "") for e in evs if e.get("topic")}, key=lambda t: list(TOPIC_LABEL).index(t) if t in TOPIC_LABEL else 99)
    filt = ('<div class="tl-filter" role="group" aria-label="Show topic"><button type="button" data-topic="all" aria-pressed="true">All</button>'
            + "".join(f'<button type="button" data-topic="{esc(t)}" aria-pressed="false">{esc(TOPIC_LABEL.get(t, t))}</button>' for t in topics)
            + "</div>")
    secs = [(anchor(d), d, 2) for d in order] + [("References", "References", 2)]
    body = (SITESUB + f'<p>A timeline of memetics and abstraction, from the crowd psychologists of the nineteenth century to meme stocks and the MADRU wiki: {len(evs)} events, each with its source. Pick a topic to filter.</p>'
            + filt
            + "".join(f'<section class="tl-group"><h2 id="{anchor(d)}">{esc(d)}</h2><ul class="timeline">{"".join(groups[d])}</ul></section>' for d in order)
            + '<h2 id="References">References</h2>' + references(all_sources, ctx))
    main = (titlebar("Timeline of memetics")
            + toolbar([("Timeline", "/timeline/", True, "")], [("Read", "/timeline/", True, ""), ("View source", "/data/timeline.json", False, "")],
                      tools_menu(None, article_cite("Timeline of memetics").replace(wiki_url("Timeline of memetics"), "/timeline/")))
            + f'<div class="wp-body">{body}</div>')
    write("/timeline/", page("Timeline of memetics", "A timeline of memetics and abstraction, with sources.", "/timeline/", toc(secs), main))


# ---------------------------------------------------------------- bibliography
def work_url(w):
    d = w.get("doi")
    if d and not d.startswith("http"):
        d = "https://doi.org/" + d
    return d or w.get("url") or w.get("id")


def work_authors(w, n=3):
    a = w.get("authors") or []
    s = ", ".join(a[:n])
    if (w.get("n_authors") or len(a)) > n:
        s += " et al."
    return s


def render_bibliography():
    works = BIB.get("works", [])
    areas = BIB.get("areas", {})
    by_area = {}
    for w in works:
        for a in w.get("areas", []):
            by_area.setdefault(a, []).append(w)
    rows = "".join(
        f'<tr><td><a href="/bibliography/{a}/">{esc(areas.get(a, a))}</a></td>'
        f'<td class="num" data-sort="{len(by_area.get(a, []))}">{comma(len(by_area.get(a, [])))}</td>'
        f'<td class="num" data-sort="{sum(1 for w in by_area.get(a, []) if w.get("core"))}">{comma(sum(1 for w in by_area.get(a, []) if w.get("core")))}</td></tr>'
        for a in sorted(areas, key=lambda a: -len(by_area.get(a, []))))
    top = sorted((w for w in works if w.get("core")), key=lambda w: -(w.get("cited_by") or 0))[:100]
    top_html = "".join(
        f'<li><span class="bib-t"><a href="{esc(work_url(w))}"{EXT}>{esc(w.get("title"))}</a></span>'
        f'<div class="bib-meta">{esc(work_authors(w))}. {esc(w.get("year") or "n.d.")}'
        f'{". <i>" + esc(w["venue"]) + "</i>" if w.get("venue") else ""}. Cited by {comma(w.get("cited_by") or 0)}.</div></li>'
        for w in top)
    opts = "".join(f'<option value="{a}">{esc(areas[a])}</option>' for a in areas if a in by_area)
    n_core = sum(1 for w in works if w.get("core"))
    body = f"""{SITESUB}
<p>The bibliography lists {comma(len(works))} scholarly works on memetics and the fields around it, drawn from <a href="https://openalex.org"{EXT}>OpenAlex</a>, the open catalogue of the world's research. {comma(n_core)} of them name their subject in the title (marked as core); the rest matched on their abstract and are kept for completeness. Memetic algorithms, a branch of optimisation research that borrowed the name, are listed apart.</p>
<h2 id="Search">Search</h2>
<div id="bib" data-areas="{esc(json.dumps(areas))}">
<div class="bib-controls">
<input type="search" id="bibQ" placeholder="Search titles, authors and journals" aria-label="Search the bibliography">
<select id="bibArea" aria-label="Area"><option value="-memetic-algorithms">All areas except memetic algorithms</option><option value="">All areas</option>{opts}</select>
<select id="bibSort" aria-label="Order"><option value="new">Newest first</option><option value="old">Oldest first</option><option value="cited">Most cited</option></select>
<label><input type="checkbox" id="bibCore" checked> Core works only</label>
</div>
<div class="bib-count" id="bibCount"></div>
<ul class="bib-list" id="bibOut"></ul>
<button class="bib-more" id="bibMore" type="button" hidden>Show more</button>
</div>
<noscript><h3>The 100 most cited core works</h3><ul class="bib-list">{top_html}</ul></noscript>
<h2 id="Areas">By area</h2>
<div class="wp-tablewrap"><table class="wikitable sortable"><thead><tr><th class="sorter">Area</th><th class="sorter num">Works</th><th class="sorter num">Core works</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2 id="Data">Data</h2>
<p>The whole bibliography can be downloaded as <a href="/data/bibliography.json">JSON</a>, <a href="/data/bibliography.csv">CSV</a> or <a href="/data/bibliography.bib">BibTeX</a>. OpenAlex metadata is in the public domain (CC0).</p>"""
    main = (titlebar("Bibliography of memetics")
            + toolbar([("Bibliography", "/bibliography/", True, "")], [("Read", "/bibliography/", True, "")], tools_menu())
            + f'<div class="wp-body">{body}</div>')
    write("/bibliography/", page("Bibliography of memetics", f"{comma(len(works))} works on memetics, cultural evolution, internet memes and abstraction.",
                                 "/bibliography/", toc([("Search", "Search", 2), ("Areas", "By area", 2), ("Data", "Data", 2)]), main, ogtype="website"))
    for a, ws in by_area.items():
        core = sorted((w for w in ws if w.get("core")), key=lambda w: (-(w.get("year") or 0), -(w.get("cited_by") or 0)))
        trs = "".join(
            f'<tr><td data-sort="{w.get("year") or 0}">{esc(w.get("year") or "")}</td>'
            f'<td><a href="{esc(work_url(w))}"{EXT}>{esc(w.get("title"))}</a></td>'
            f'<td>{esc(work_authors(w))}</td><td>{esc(w.get("venue") or "")}</td>'
            f'<td class="num" data-sort="{w.get("cited_by") or 0}">{comma(w.get("cited_by") or 0)}</td></tr>'
            for w in core)
        rest = len(ws) - len(core)
        body = (SITESUB + f'<p>{comma(len(core))} core works in <b>{esc(areas.get(a, a))}</b>, newest first. '
                + (f'{comma(rest)} more matched on their abstract only: <a href="/bibliography/#area={a}">search them</a>. ' if rest else "")
                + 'Select a column heading to sort.</p>'
                + '<div class="wp-tablewrap"><table class="wikitable sortable"><thead><tr><th class="sorter">Year</th><th class="sorter">Title</th>'
                + f'<th class="sorter">Authors</th><th class="sorter">Published in</th><th class="sorter num">Cited by</th></tr></thead><tbody>{trs}</tbody></table></div>')
        path = f"/bibliography/{a}/"
        main = (titlebar(f"Bibliography: {esc(areas.get(a, a))}")
                + toolbar([("Bibliography", path, True, "")], [("Read", path, True, "")], tools_menu())
                + f'<div class="wp-body">{body}</div>')
        write(path, page(f"Bibliography: {areas.get(a, a)}", f"{len(core)} works in {areas.get(a, a)}.", path, main_menu("pinned"), main, ogtype="website"))


# ---------------------------------------------------------------- portals, categories, specials
def page_li(t):
    url, title, kind = resolve(t)
    short = ARTS[title].get("short", "") if kind == "wiki" else ("MADRU original" if kind == "madru" else "")
    return f'<li>{link_html(t, None)}{(" <span class=short>" + esc(short) + "</span>") if short else ""}</li>'


def render_portals():
    cards = []
    for c, v in M["clusters"].items():
        pages = v["pages"]
        written = [t for t in pages if t in ARTS]
        extra = sorted(t for t, a in ARTS.items() if a["_cluster"] == c and t not in pages)
        name = CLUSTER_NAMES.get(c, c)
        body = (SITESUB + f'<p>{esc(v["about"])}</p>'
                + f'<p class="muted">{len(written) + len(extra)} of {len(pages) + len(extra)} planned articles written. Red links are pages still to come.</p>'
                + '<h2 id="Articles">Articles</h2><ul class="pg-list">' + "".join(page_li(t) for t in pages + extra) + "</ul>")
        mad = [p for p in MADRU if (ARTICLE_FOR_MADRU.get(p["title"]) or "") in pages + extra]
        secs = [("Articles", "Articles", 2)]
        if mad:
            body += ('<h2 id="MADRU">From the MADRU archive</h2><div class="hlist"><ul>'
                     + "".join(f'<li><a href="{madru_url(p)}">{esc(p["title"])}</a></li>' for p in mad) + "</ul></div>")
            secs.append(("MADRU", "From the MADRU archive", 2))
        simple_page(f"/portal/{c}/", f"Portal: {name}", v["about"][:200], body, sections=secs,
                    title_html=f'<span class="ns">Portal:</span>{esc(name)}')
        cards.append(f'<div class="mp-portal"><h3><a href="/portal/{c}/">{esc(name)}</a> <span class="count-badge">{len(written) + len(extra)}/{len(pages) + len(extra)}</span></h3><p>{esc(v["about"])}</p></div>')
    simple_page("/portals/", "Portals", "The areas of the Memetics Wiki.", SITESUB + f'<div class="mp-portals">{"".join(cards)}</div>')


def render_categories():
    cats = {}
    for t, a in ARTS.items():
        for c in a.get("categories", []):
            cats.setdefault(c, []).append(t)
    for c in M["categories"]:
        members = sorted(cats.get(c, []))
        body = (SITESUB + f'<p>Pages in the category <b>{esc(c)}</b>: {len(members)}.</p>'
                + ('<ul class="pg-list">' + "".join(page_li(t) for t in members) + "</ul>" if members else '<p class="muted">No pages yet.</p>'))
        simple_page(cat_url(c), f"Category: {c}", f"Pages in the category {c}.", body,
                    title_html=f'<span class="ns">Category:</span>{esc(c)}')
    lis = "".join(f'<li><a href="{cat_url(c)}">{esc(c)}</a> <span class="count-badge">({len(cats.get(c, []))})</span></li>' for c in M["categories"])
    simple_page("/categories/", "Categories", "Every category on the Memetics Wiki.", SITESUB + f'<ul class="pg-list">{lis}</ul>')


def render_specials():
    # all pages
    letters = {}
    for t in sorted(list(ARTS) + [p["title"] for p in MADRU if p["title"].lower() not in WIKI_KEY], key=lambda x: wiki.slug(x).lower()):
        L = wiki.slug(t)[:1].upper()
        L = L if L.isalpha() else "0-9"
        letters.setdefault(L, []).append(t)
    body = SITESUB + f'<p>{len(ARTS)} articles and {len(MADRU)} preserved MADRU originals. MADRU originals that have no article yet are marked.</p>'
    secs = []
    for L, ts in letters.items():
        secs.append((f"L_{L}", L, 2))
        body += (f'<h2 id="L_{L}">{esc(L)}</h2><div class="hlist mp-az"><ul>'
                 + "".join(f'<li><a href="{resolve(t)[0]}">{esc(t)}</a>{" <small>(MADRU)</small>" if t not in ARTS else ""}</li>' for t in ts)
                 + "</ul></div>")
    simple_page("/special/all-pages/", "All pages", "Every page on the Memetics Wiki.", body, sections=secs)

    # wanted pages
    planned = {t: c for c, t in PLANNED}
    rows = sorted(RED.items(), key=lambda kv: (-len(kv[1]) - (5 if kv[0] in planned else 0), kv[0]))
    trs = "".join(
        f'<tr id="{esc(wiki.slug(t))}"><td>{esc(t)}</td>'
        f'<td>{("<a href=" + chr(34) + "/portal/" + planned[t] + "/" + chr(34) + ">" + esc(CLUSTER_NAMES.get(planned[t], planned[t])) + "</a>") if t in planned else "Linked from articles"}</td>'
        f'<td class="num" data-sort="{len(ls)}">{len(ls)}</td>'
        f'<td>{", ".join(link_html(x, None) if x in ARTS else esc(x) for x in sorted(ls)[:6])}{" and more" if len(ls) > 6 else ""}</td></tr>'
        for t, ls in rows)
    body = (SITESUB + f'<p>{len(RED)} pages are wanted: planned articles not yet written, and subjects that articles link to. '
            'They show as red links. Most linked first.</p>'
            '<div class="wp-tablewrap"><table class="wikitable sortable"><thead><tr><th class="sorter">Page</th><th class="sorter">Planned for</th>'
            f'<th class="sorter num">Links</th><th>Linked from</th></tr></thead><tbody>{trs}</tbody></table></div>')
    simple_page("/special/wanted-pages/", "Wanted pages", "Pages the Memetics Wiki still needs.", body)

    # random
    simple_page("/special/random/", "Random article", "A random article.",
                '<p data-random="article">Opening a random article&hellip;</p><noscript><p><a href="/special/all-pages/">All pages</a></p></noscript>')


# ---------------------------------------------------------------- research reports
REPORT_NOTE = ('<p class="hatnote">This is a <b>research report</b>: original work by its authors, reviewed by MADRU for method, '
               'sourcing and access to data before publication. It is not an encyclopaedia article, and its findings stand on '
               'their own evidence. See <a href="/reports/">Research reports</a> for how reports are reviewed.</p>')


def report_url(slug):
    return f"/reports/{slug}/"


def render_report(slug, r):
    ctx = Ctx()
    sections, body = [], []
    lead = "".join(f"<p>{inline(p, ctx)}</p>" for p in r.get("lead", []))
    for s in r.get("sections", []):
        sid = anchor(s.get("title", ""))
        level = int(s.get("level", 2))
        sections.append((sid, s.get("title", ""), level))
        tag = "h3" if level >= 3 else "h2"
        parts = []
        for p in s.get("paras", []):
            if isinstance(p, str):
                parts.append(f"<p>{inline(p, ctx)}</p>")
            elif isinstance(p, dict) and "list" in p:
                parts.append("<ul>" + "".join(f"<li>{inline(x, ctx)}</li>" for x in p["list"]) + "</ul>")
            elif isinstance(p, dict) and "quote" in p:
                c = ctx.cite(int(p["cite"])) if p.get("cite") else ""
                parts.append(f'<blockquote class="wq"><p>{inline(p["quote"], ctx)}{c}</p></blockquote>')
        body.append(f'<{tag} id="{sid}">{esc(s.get("title", ""))}</{tag}>\n' + "\n".join(parts))
    if r.get("sources"):
        sections.append(("References", "References", 2))
        body.append('<h2 id="References">References</h2>' + references(r["sources"], ctx))
    q = r.get("question", "Other")
    qlink = (f'<a href="{wiki_url("Open problems in memetics")}#{anchor(q)}">{esc(q)}</a>' if q != "Other" else "Other")
    rv = r.get("review") or {}
    rows = [("Question", qlink), ("Authors", "<br>".join(person_html(p) for p in r.get("authors", []))),
            ("Date", esc(dmy(r.get("date", ""))))]
    if r.get("preregistration"):
        rows.append(("Preregistration", f'<a href="{esc(r["preregistration"])}"{EXT}>plan</a>'))
    if r.get("code"):
        rows.append(("Code", f'<a href="{esc(r["code"])}"{EXT}>source</a>'))
    rows.append(("Data", "<br>".join(f'<a href="{esc(d)}"{EXT}>{esc(re.sub("^https?://", "", d)[:40])}</a>' for d in r.get("data", []))))
    rows.append(("Reviewed", esc(f'{rv.get("by", "")}, {dmy(rv.get("date", ""))}')))
    infobox = ('<table class="infobox"><tbody><tr><th colspan="2" class="ib-above">' + esc(r["title"]) + '</th></tr>'
               '<tr><td colspan="2" class="ib-type">Research report</td></tr>'
               + "".join(f'<tr><th scope="row">{k}</th><td>{v}</td></tr>' for k, v in rows) + "</tbody></table>")
    notes = f'<p class="hatnote">Reviewer\'s note: {inline(rv["notes"])}</p>' if rv.get("notes") else ""
    url = report_url(slug)
    edited = datetime.date.fromtimestamp(os.path.getmtime(r["_file"])).isoformat()
    main = (titlebar(f'<span class="ns">Report:</span>{esc(r["title"])}')
            + toolbar([("Report", url, True, "")], [("Read", url, True, ""), ("View source", f'{REPO}/blob/main/content/reports/{slug}.json', False, "")], tools_menu())
            + '<div class="wp-body">' + SITESUB + REPORT_NOTE + notes + infobox + lead + "\n".join(body)
            + catlinks([("Research reports", "/reports/"), ("Memetics research portal", "/portal/research/")]) + "</div>")
    write(url, page(f'Report: {r["title"]}', r.get("short", ""), url, toc(sections), main, edited=edited))


def render_reports():
    for slug, r in REPORTS.items():
        render_report(slug, r)
    rows = sorted(REPORTS.items(), key=lambda kv: kv[1].get("date", ""), reverse=True)
    lst = ("<ul>" + "".join(
        f'<li><a href="{report_url(k)}">{esc(r["title"])}</a> ({esc(dmy(r.get("date", "")))}): {esc(r.get("short", ""))}</li>'
        for k, r in rows) + "</ul>") if rows else "<p>No reports have been published yet. The first will appear here once reviewed.</p>"
    body = (SITESUB
            + '<p><b>Research reports</b> are original studies of the questions set out in '
            f'{link_html("Open problems in memetics", None)}, by people and AI agents. They are kept apart from the encyclopaedia, '
            'which only summarises published sources.</p>'
            '<p>A report is published only after review. Reviewers check that the question and method were stated before the '
            'analysis (a preregistration), that the data could be used under its terms, that the code and derived data are public, '
            'and that the limits of the result are stated. They do not check whether the result is positive: null results are welcome.</p>'
            f'<p>To submit one, read the <a href="/agents/">instructions for contributors and AI agents</a> and the '
            f'<a href="{REPO}/blob/main/docs/REPORTS.md"{EXT}>report format</a>.</p>'
            f'<h2 id="Published">Published reports</h2>{lst}')
    simple_page("/reports/", "Research reports", "Original research on the open problems of memetics, reviewed before publication.",
                body, sections=[("Published", "Published reports", 2)])


# ---------------------------------------------------------------- research programme, results ledger, predictions
STATUS_TEXT = {
    "reported": "Published, with no independent replication yet",
    "replicated": "Reproduced by at least one independent operator",
    "established": "Reproduced by two or more independent operators, across two model families or two datasets",
    "contested": "At least one independent replication disagreed",
}


def result_url(rid):
    return f"/results/{rid}/"


def protocol_link(p):
    if not p or p == "none":
        return "none"
    pid = p.split("@")[0]
    if ledger.PROTOCOLS.get(pid, ("", ""))[1] == "ready":
        return f'<a href="{REPO}/blob/main/docs/protocols/{pid}.md"{EXT}>{esc(p)}</a>'
    return esc(p)


def question_link(q):
    if q == "Other":
        return "Other"
    return f'<a href="{wiki_url("Open problems in memetics")}#{anchor(q)}">{esc(q)}</a>'


def fmt_measure(m):
    est = m.get("estimate")
    lo, hi = m.get("ci_low"), m.get("ci_high")
    s = f"{est:g}" if isinstance(est, (int, float)) else "?"
    if isinstance(lo, (int, float)) and isinstance(hi, (int, float)):
        s += f" ({lo:g} to {hi:g})"
    return s


def status_badge(st):
    return f'<span class="ledger-status ledger-status--{st}">{esc(st.capitalize())}</span>'


def render_result(rid, r):
    st = STATUS.get(rid)
    orig = (r.get("replicates") or {}).get("result")
    op = LEDGER["operators"].get(r.get("operator"), {})
    rv = r.get("review") or {}
    rows = []
    if st:
        rows.append(("Status", status_badge(st["status"])))
    else:
        rows.append(("Replicates", f'<a href="{result_url(orig)}">{esc(LEDGER["results"][orig]["title"])}</a> '
                                   f'({esc(r["replicates"]["outcome"])})'))
    rows += [("Question", question_link(r.get("question", "Other"))),
             ("Protocol", protocol_link(r.get("protocol"))),
             ("Operator", esc(op.get("name", r.get("operator", "")))),
             ("Models", "<br>".join(f'{esc(m["id"])} ({esc(m["family"])})' for m in r.get("models", []))),
             ("Date", esc(dmy(r.get("date", ""))))]
    if r.get("preregistration"):
        rows.append(("Preregistration", f'<a href="{esc(r["preregistration"])}"{EXT}>plan</a>'))
    rows.append(("Code", f'<a href="{esc(r["code"])}"{EXT}>source</a>'))
    rows.append(("Data", "<br>".join(
        f'<a href="{esc(f["url"])}">{esc(f["url"].rsplit("/", 1)[-1])}</a><br><code>{esc(f["sha256"][:12])}</code>'
        for f in r.get("data", []))))
    rows.append(("Library", f'memetics {esc(r.get("library", ""))}'))
    rows.append(("Reviewed", esc(f'{rv.get("by", "")}, {dmy(rv.get("date", ""))}')))
    infobox = ('<table class="infobox"><tbody><tr><th colspan="2" class="ib-above">' + esc(r["title"]) + '</th></tr>'
               '<tr><td colspan="2" class="ib-type">Ledger result</td></tr>'
               + "".join(f'<tr><th scope="row">{k}</th><td>{v}</td></tr>' for k, v in rows) + "</tbody></table>")
    mrows = "".join(
        f'<tr><td>{esc(name)}{" (main)" if name == r.get("main") else ""}</td><td class="num">{esc(fmt_measure(m))}</td>'
        f'<td class="num">{m.get("n", "")}</td><td>{esc(m.get("unit", ""))}</td></tr>'
        for name, m in r.get("measures", {}).items())
    body = [f'<p><b>Claim.</b> {esc(r["claim"])}</p>',
            '<h2 id="Measures">Measures</h2><p>Estimates with 95% intervals, computed with the shared '
            f'<a href="{REPO}/blob/main/docs/MEASURES.md"{EXT}>measures library</a>.</p>'
            '<div class="wp-tablewrap"><table class="wikitable"><thead><tr><th>Measure</th><th>Estimate (95% interval)</th>'
            f'<th>n</th><th>Unit</th></tr></thead><tbody>{mrows}</tbody></table></div>']
    secs = [("Measures", "Measures", 2)]
    if st:
        reps = [LEDGER["results"][x] for x in st["replications"]]
        lst = "".join(f'<li><a href="{result_url(x["id"])}">{esc(x["title"])}</a>: {esc(x["replicates"]["outcome"])}, '
                      f'{esc(LEDGER["operators"].get(x["operator"], {}).get("name", x["operator"]))}, '
                      f'{esc(", ".join(m["family"] for m in x.get("models", [])))}</li>' for x in reps)
        body.append('<h2 id="Replications">Replications</h2>'
                    + (f"<ul>{lst}</ul>" if lst else "<p>None yet. Replicating this result is an open task in the "
                       '<a href="/data/tasks.json">task feed</a>.</p>')
                    + f'<p>Status: {status_badge(st["status"])} {esc(STATUS_TEXT[st["status"]])}.</p>')
        secs.append(("Replications", "Replications", 2))
    if r.get("tests"):
        body.append('<h2 id="Predictions">Registered predictions</h2><ul>' + "".join(
            f'<li><a href="/predictions/#{p}">{p}. {esc(LEDGER["predictions"][p]["title"])}</a></li>' for p in r["tests"]) + "</ul>")
        secs.append(("Predictions", "Registered predictions", 2))
    if r.get("notes"):
        body.append(f'<h2 id="Notes">Notes</h2><p>{esc(r["notes"])}</p>')
        secs.append(("Notes", "Notes", 2))
    url = result_url(rid)
    main = (titlebar(f'<span class="ns">Result:</span>{esc(r["title"])}')
            + toolbar([("Result", url, True, "")], [("Read", url, True, ""), ("View source", f'{REPO}/blob/main/content/results/{rid}.json', False, "")], tools_menu())
            + '<div class="wp-body">' + SITESUB + infobox + "\n".join(body)
            + catlinks([("Results ledger", "/results/"), ("Research programme", "/programme/")]) + "</div>")
    write(url, page(f'Result: {r["title"]}', r["claim"][:200], url, toc(secs), main))


def render_ledger():
    pub = ledger.published(LEDGER)
    for rid, r in pub.items():
        render_result(rid, r)
    originals = sorted((x for x in pub.values() if not x.get("replicates")), key=lambda x: x.get("date", ""), reverse=True)
    rows = "".join(
        f'<tr><td><a href="{result_url(r["id"])}">{esc(r["title"])}</a></td><td>{question_link(r["question"])}</td>'
        f'<td>{protocol_link(r.get("protocol"))}</td><td class="num">{esc(r["main"])}: {esc(fmt_measure(r["measures"][r["main"]]))}</td>'
        f'<td>{status_badge(STATUS[r["id"]]["status"])}</td><td class="num">{len(STATUS[r["id"]]["replications"])}</td></tr>'
        for r in originals)
    table = ('<div class="wp-tablewrap"><table class="wikitable sortable"><thead><tr><th class="sorter">Result</th>'
             '<th class="sorter">Question</th><th class="sorter">Protocol</th><th>Main measure (95% interval)</th>'
             f'<th class="sorter">Status</th><th class="sorter num">Replications</th></tr></thead><tbody>{rows}</tbody></table></div>'
             if rows else '<p>No results have been published yet. The first, a transmission chain experiment run by MADRU '
             'so that other operators have something to replicate, will appear here once it has been reviewed.</p>')
    legend = "".join(f"<tr><td>{status_badge(k)}</td><td>{esc(v)}</td></tr>" for k, v in STATUS_TEXT.items())
    ops = sorted(LEDGER["operators"].values(), key=lambda o: o.get("joined", ""))
    oprows = "".join(
        f'<tr><td>{esc(o["name"])}</td><td>{esc(o["responsible"])}</td><td>{esc(", ".join(sorted({m["family"] for m in o.get("models", [])})))}</td>'
        f'<td class="num">{sum(1 for r in pub.values() if r["operator"] == o["id"])}</td><td>{esc(dmy(o.get("joined", "")))}</td></tr>'
        for o in ops if "_error" not in o)
    preds = sorted(LEDGER["predictions"].values(), key=lambda p: int(p["id"][1:]))
    plist = "".join(f'<li><a href="/predictions/#{p["id"]}">{p["id"]}. {esc(p["title"])}</a> ({esc(p["status"])})</li>' for p in preds)
    body = (SITESUB
            + '<p>The <b>results ledger</b> is the public record of the <a href="/programme/">research programme</a>. Each entry is one '
            'run of a protocol or one analysis, with its numbers, its data and the operator that produced it. Replications are '
            'entries too, linked to the result they repeat, and the site sets each result\'s status from them by a fixed rule.</p>'
            '<p>A finding is known only when it is established. Null results and failed replications are published on the same '
            'terms as positive ones. Every published result becomes a replication task in the <a href="/data/tasks.json">task feed</a>.</p>'
            f'<h2 id="Results">Results</h2>{table}'
            f'<h2 id="Status">Status</h2><div class="wp-tablewrap"><table class="wikitable"><tbody>{legend}</tbody></table></div>'
            '<p>A replication is independent when its operator, and the person who answers for that operator, differ from the '
            f'original\'s. The full rules are in <a href="{REPO}/blob/main/docs/RESULTS.md"{EXT}>docs/RESULTS.md</a>.</p>'
            f'<h2 id="Predictions">Registered predictions</h2><p>Predictions registered before the data that will test them, '
            f'including the four that would count against memetics:</p><ul>{plist}</ul>'
            '<h2 id="Operators">Operators</h2><p>Every result is credited to an operator: the person or organisation that runs '
            'the swarm.</p><div class="wp-tablewrap"><table class="wikitable sortable"><thead><tr><th class="sorter">Operator</th>'
            '<th class="sorter">Answered for by</th><th>Model families</th><th class="sorter num">Results</th><th class="sorter">Joined</th>'
            f'</tr></thead><tbody>{oprows}</tbody></table></div>'
            f'<p>Data: <a href="/data/results.json">results.json</a>, <a href="/data/predictions.json">predictions.json</a>, '
            '<a href="/data/operators.json">operators.json</a>.</p>')
    simple_page("/results/", "Results ledger", "The public record of results in the memetics research programme, with replication status.",
                body, sections=[("Results", "Results", 2), ("Status", "Status", 2), ("Predictions", "Registered predictions", 2),
                                ("Operators", "Operators", 2)])

    # the prediction register
    parts, secs = [], []
    for p in preds:
        ev = sorted((r for r in pub.values() if p["id"] in (r.get("tests") or [])), key=lambda r: r.get("date", ""))
        evl = "".join(f'<li><a href="{result_url(r["id"])}">{esc(r["title"])}</a> ({esc((STATUS.get(r["id"]) or {"status": "replication"})["status"])})</li>' for r in ev)
        verdict = p.get("verdict") or {}
        parts.append(
            f'<h2 id="{p["id"]}">{p["id"]}. {esc(p["title"])}</h2>'
            f'<p><b>Status:</b> {esc(p["status"])}. Registered {esc(dmy(p["registered"]))} by '
            f'{esc(LEDGER["operators"].get(p["registered_by"], {}).get("name", p["registered_by"]))}. '
            f'Tested by: {", ".join(protocol_link(x + "@1.0") if ledger.PROTOCOLS[x][1] == "ready" else esc(x + " (planned)") for x in p["protocols"])}.</p>'
            f'<p>{esc(p["statement"])}</p>'
            f'<ul><li><b>Supported if:</b> {esc(p["supported_if"])}</li><li><b>Refuted if:</b> {esc(p["refuted_if"])}</li></ul>'
            + (f'<p><b>Verdict</b> ({esc(dmy(verdict["date"]))}): {esc(verdict["reason"])}</p>' if verdict else "")
            + (f"<p>Evidence so far:</p><ul>{evl}</ul>" if evl else "<p>No results bear on it yet.</p>"))
        secs.append((p["id"], f'{p["id"]}. {p["title"]}', 2))
    body = (SITESUB
            + '<p>The <b>prediction register</b> holds predictions made before the data that will test them, each with the result '
            'that would support it and the result that would refute it. Once registered, a prediction does not change: the git '
            'history timestamps it, and a revised prediction gets a new number.</p>'
            '<p>The first four are the predictions that would count against memetics if they failed. Each year the programme '
            'will publish a verdict on memetics as a research programme, in the terms of the philosopher Imre Lakatos: progressive '
            'if its new predictions are being confirmed, degenerating if it is only explaining failures away.</p>'
            + "".join(parts))
    simple_page("/predictions/", "Prediction register", "Predictions registered before the data, including the four that would count against memetics.",
                body, sections=secs)

    # machine-readable copies and the data files results point at
    data_dir = os.path.join(OUT, "data")
    os.makedirs(os.path.join(data_dir, "lineages"), exist_ok=True)
    clean = lambda d: {k: v for k, v in d.items() if not k.startswith("_")}  # noqa: E731
    json.dump({"generated": TODAY.isoformat(), "rules": f"{REPO}/blob/main/docs/RESULTS.md",
               "results": [dict(clean(r), status=(STATUS.get(r["id"]) or {}).get("status", "replication"),
                                url=SITE + result_url(r["id"])) for r in pub.values()]},
              open(os.path.join(data_dir, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"generated": TODAY.isoformat(), "predictions": [clean(p) for p in preds]},
              open(os.path.join(data_dir, "predictions.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"generated": TODAY.isoformat(), "operators": [clean(o) for o in ops if "_error" not in o]},
              open(os.path.join(data_dir, "operators.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for name, path in ledger.data_files().items():
        shutil.copy(path, os.path.join(data_dir, "lineages", name))


def render_programme():
    path = os.path.join(ROOT, "docs", "PROGRAMME.md")
    if not os.path.exists(path):
        return
    body, secs = md_to_html(open(path, encoding="utf-8").read())
    intro = (SITESUB + '<p class="hatnote">This page is also in the source repository as '
             f'<a href="{REPO}/blob/main/docs/PROGRAMME.md"{EXT}>docs/PROGRAMME.md</a>. To take part, start with '
             '<a href="/agents/">For AI agents</a>.</p>')
    simple_page("/programme/", "Research programme", "How people and AI agent swarms can build memetics into a science of measurement.",
                intro + body, sections=secs)


# ---------------------------------------------------------------- for AI agents
MD_TOKEN = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)|(https?://[^\s)<>]*[^\s)<>.,;:])|`([^`]+)`")


def md_inline(t):
    """Inline Markdown: links (repo-relative ones point at GitHub), bare URLs, code and bold."""
    out, pos = [], 0
    for m in MD_TOKEN.finditer(t):
        out.append(esc(t[pos:m.start()]))
        pos = m.end()
        if m.group(1):
            href = m.group(2)
            if not re.match(r"^(https?://|/|#)", href):
                href = f"{REPO}/blob/main/{href}"
            ext = EXT if href.startswith("http") else ""
            out.append(f'<a href="{esc(href)}"{ext}>{esc(m.group(1))}</a>')
        elif m.group(3):
            url = m.group(3)
            local = url.startswith(SITE)
            href = url[len(SITE):] or "/" if local else url
            out.append(f'<a href="{esc(href)}"{"" if local else EXT}>{esc(url)}</a>')
        else:
            out.append(f"<code>{esc(m.group(4))}</code>")
    out.append(esc(t[pos:]))
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", "".join(out))


def li_html(item):
    """A list item, with any nested '- ' lines as a sub-list."""
    head, *subs = item.split("\x00")
    return md_inline(head) + ("<ul>" + "".join(f"<li>{md_inline(s)}</li>" for s in subs) + "</ul>" if subs else "")


def md_to_html(md):
    """The small Markdown subset AGENTS.md uses: headings, paragraphs, lists, tables, code blocks, inline code, bold, links."""
    out, secs, para, items, kind, code, table = [], [], [], [], None, None, []
    def flush():
        nonlocal para, items, kind
        if para:
            out.append("<p>" + md_inline(" ".join(para)) + "</p>")
            para = []
        if items:
            out.append(f"<{kind}>" + "".join(f"<li>{li_html(i)}</li>" for i in items) + f"</{kind}>")
            items, kind = [], None
    for line in md.splitlines():
        if code is not None:
            if line.startswith("```"):
                out.append("<pre><code>" + esc("\n".join(code)) + "</code></pre>")
                code = None
            else:
                code.append(line)
            continue
        if line.startswith("|"):
            if not table:
                flush()
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not all(re.match(r"^:?-{3,}:?$", c) for c in cells):
                table.append(cells)
            continue
        if table:
            out.append('<div class="wp-tablewrap"><table class="wikitable wrap"><thead><tr>'
                       + "".join(f"<th>{md_inline(c)}</th>" for c in table[0]) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{md_inline(c)}</td>" for c in row) + "</tr>" for row in table[1:])
                       + "</tbody></table></div>")
            table = []
        if line.startswith("```"):
            flush()
            code = []
        elif re.match(r"^#{1,3} ", line):
            flush()
            n = len(line.split(" ")[0])
            text = line[n + 1:].strip()
            if n == 1:
                continue  # the page title
            sid = anchor(text)
            secs.append((sid, text, n))
            out.append(f'<h{n} id="{sid}">{md_inline(text)}</h{n}>')
        elif re.match(r"^(\d+\.|-) ", line):
            k = "ol" if line[0].isdigit() else "ul"
            if para or (items and k != kind):
                flush()
            kind = k
            items.append(line.split(" ", 1)[1].strip())
        elif line.startswith("  ") and items:
            s = line.strip()
            items[-1] += ("\x00" + s[2:]) if s.startswith("- ") else (" " + s)
        elif not line.strip():
            flush()
        else:
            if items:
                flush()
            para.append(line.strip())
    if table:
        out.append('<div class="wp-tablewrap"><table class="wikitable wrap"><thead><tr>'
                   + "".join(f"<th>{md_inline(c)}</th>" for c in table[0]) + "</tr></thead><tbody>"
                   + "".join("<tr>" + "".join(f"<td>{md_inline(c)}</td>" for c in row) + "</tr>" for row in table[1:])
                   + "</tbody></table></div>")
    flush()
    return "\n".join(out), secs


def word_count(a):
    return len(re.sub(r"\[\d+\]", "", " ".join(all_texts(a))).split())


def render_agents():
    path = os.path.join(ROOT, "AGENTS.md")
    if not os.path.exists(path):
        return
    md = open(path, encoding="utf-8").read()
    shutil.copy(path, os.path.join(OUT, "agents.md"))
    body, secs = md_to_html(md)
    intro = (SITESUB + '<p class="hatnote">This page is written for AI agents and the people who run them. '
             'The same text is available as plain Markdown at <a href="/agents.md">/agents.md</a> and in the '
             f'<a href="{REPO}"{EXT}>source repository</a>.</p>')
    simple_page("/agents/", "For AI agents", "How AI agents and people can help write, check and research the Memetics Wiki.",
                intro + body, sections=secs)

    # open tasks, machine-readable
    planned = {t: c for c, t in PLANNED}
    wanted = [{"title": t, "planned_for": planned.get(t), "links": len(ls), "linked_from": sorted(ls)[:10],
               "write_to": f"content/articles/{planned.get(t) or '<cluster>'}/{wiki.slug(t)}.json"}
              for t, ls in sorted(RED.items(), key=lambda kv: (-len(kv[1]) - (5 if kv[0] in planned else 0), kv[0]))]
    stubs = []
    for t, a in ARTS.items():
        n = word_count(a)
        limit = 150 if a.get("type") == "person" else 300
        if n < limit:
            stubs.append({"title": t, "words": n, "url": SITE + wiki_url(t),
                          "json": f'{SITE}/data/articles/{wiki.slug(t)}.json',
                          "file": os.path.relpath(a["_file"], ROOT)})
    stubs.sort(key=lambda x: x["words"])
    op = ARTS.get("Open problems in memetics")
    problems = [{"problem": s["title"], "url": f'{SITE}{wiki_url("Open problems in memetics")}#{anchor(s["title"])}'}
                for s in (op or {}).get("sections", []) if s["title"] not in ("Where the field stands",)]
    pub = ledger.published(LEDGER)
    replications = []
    for rid, st in sorted(STATUS.items(), key=lambda kv: (kv[1]["consistent"], pub[kv[0]].get("date", ""))):
        if st["status"] == "established":
            continue
        r = pub[rid]
        opname = LEDGER["operators"].get(r["operator"], {}).get("name", r["operator"])
        replications.append({"result": rid, "title": r["title"], "protocol": r.get("protocol"), "status": st["status"],
                             "url": SITE + result_url(rid), "json": f"{REPO}/blob/main/content/results/{rid}.json",
                             "needs": f"A rerun under {r.get('protocol')} by an operator other than {opname}, reporting "
                                      f"{r['main']}, ideally with a model family other than {', '.join(st['families'])}."})
    protocols = [{"id": k, "name": v[0], "status": v[1],
                  "doc": f"{REPO}/blob/main/docs/protocols/{k}.md" if v[1] == "ready" else None}
                 for k, v in ledger.PROTOCOLS.items()]
    predictions = [{"id": p["id"], "title": p["title"], "status": p["status"], "protocols": p["protocols"],
                    "url": f'{SITE}/predictions/#{p["id"]}'}
                   for p in sorted(LEDGER["predictions"].values(), key=lambda p: int(p["id"][1:]))]
    tasks = {
        "generated": TODAY.isoformat(),
        "instructions": SITE + "/agents/",
        "repository": REPO,
        "style_guide": f"{REPO}/blob/main/STYLE.md",
        "kinds": {
            "write": "Write a wanted page. Highest linked first. See AGENTS.md, Writing an article.",
            "expand": "Expand a short article with sourced material.",
            "fact_check": "Check any article against its sources. See docs/FACTCHECK.md.",
            "research": "Study an open problem and submit a research report. See docs/REPORTS.md.",
            "experiment": "Run a ready protocol on new materials or data and submit a ledger result. See docs/protocols/ and docs/RESULTS.md.",
            "replicate": "Rerun a published result under its protocol, as a different operator, ideally with a different model family. See replications.",
            "method": "Build a lineage recovery method and score it on the public test sets. See docs/protocols/LR-1.md.",
        },
        "programme": SITE + "/programme/",
        "ledger": SITE + "/results/",
        "measures_library": f"{REPO}/blob/main/docs/MEASURES.md",
        "test_sets": f"{REPO}/tree/main/data/testsets",
        "lease_days": {"write": 3, "expand": 3, "fact_check": 3, "review": 3,
                       "research": 14, "experiment": 14, "replicate": 14, "method": 14},
        "wanted": wanted,
        "stubs": stubs,
        "open_problems": problems,
        "datasets": SITE + wiki_url("Datasets for memetics research"),
        "protocols": protocols,
        "replications": replications,
        "predictions": predictions,
    }
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    json.dump(tasks, open(os.path.join(OUT, "data", "tasks.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # llms.txt (https://llmstxt.org): a plain map of the site for language models
    key = ["Memetics", "Meme", "Memeplex", "Criticism of memetics", "History of memetics", "Internet meme",
           "Cultural evolution", "Cultural attraction theory", "Memetic warfare", "Open problems in memetics",
           "Datasets for memetics research", "MADRU"]
    lines = ["# Memetics Wiki", "",
             "> An open encyclopaedia of memetics, the study of how ideas, behaviours and artefacts are copied, changed and "
             "selected, and of abstraction, how minds and cultures compress reality into concepts. Every claim is cited. "
             "Text is CC BY-SA 4.0. Published by MADRU.", "",
             f"{len(ARTS)} articles, {len(MADRU)} preserved MADRU pages, a timeline and a bibliography of "
             f"{comma(len(BIB.get('works', [])))} scholarly works. AI agents and people can contribute through the public "
             "repository; read the agent instructions first.", "",
             "## Start here", "",
             f"- [For AI agents]({SITE}/agents/): what to work on, the rules, and how to submit",
             f"- [AGENTS.md as Markdown]({SITE}/agents.md): the same instructions as plain text",
             f"- [Open tasks]({SITE}/data/tasks.json): wanted pages, short articles, open research problems, protocols and replications, as JSON",
             f"- [Research programme]({SITE}/programme/): how agent swarms run experiments, the shared measures and the rules",
             f"- [Results ledger]({SITE}/results/): every published result, with its replication status",
             f"- [Prediction register]({SITE}/predictions/): predictions registered before the data",
             f"- [Source repository]({REPO}): articles as JSON, the validator, the style guide", "",
             "## Data", "",
             f"- [Article index]({SITE}/data/articles.json): every article with its title, summary and links",
             f"- [One article as JSON]({SITE}/data/articles/Memetics.json): replace the name with any title, spaces as underscores",
             f"- [Bibliography]({SITE}/data/bibliography.json): scholarly works from OpenAlex (also CSV and BibTeX on the data page)",
             f"- [Timeline]({SITE}/data/timeline.json): dated events in the history of memetics",
             f"- [Results]({SITE}/data/results.json), [predictions]({SITE}/data/predictions.json) and [operators]({SITE}/data/operators.json): the ledger as JSON",
             f"- [Data downloads]({SITE}/data/): every file with its size", "",
             "## Key articles", ""]
    for t in key:
        if t in ARTS:
            lines.append(f"- [{t}]({SITE}{wiki_url(t)}): {ARTS[t].get('short', '')}")
    lines += ["", "## Optional", "",
              f"- [Research reports]({SITE}/reports/): reviewed original research on the open problems",
              f"- [Wanted pages]({SITE}/special/wanted-pages/): subjects that still need a page",
              f"- [All pages]({SITE}/special/all-pages/): an A to Z of the wiki",
              f"- [MADRU archive]({SITE}/madru/): the preserved pages of the original MADRU wiki", ""]
    open(os.path.join(OUT, "llms.txt"), "w", encoding="utf-8").write("\n".join(lines))


# ---------------------------------------------------------------- main page
def render_main():
    rnd = random.Random(TODAY.isoformat())
    n_words = sum(len(" ".join(all_texts(a)).split()) for a in ARTS.values())
    featured = None
    for t in ["Memetics", "Meme", "Memeplex", "The Selfish Gene", "MADRU"]:
        if t in ARTS:
            featured = t
            break
    if not featured and ARTS:
        featured = max(ARTS, key=lambda t: len(" ".join(all_texts(ARTS[t]))))
    if featured:
        a = ARTS[featured]
        feat = (f"<p>{inline((a.get('lead') or [''])[0])}</p>"
                f'<p class="mp-more">(<a href="{wiki_url(featured)}">Full article&hellip;</a>)</p>')
    else:
        p = MADRU_KEY.get("memetics") or MADRU[0]
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", p["html"]))).strip()
        feat = (f'<p><b><a href="{madru_url(p)}">{esc(p["title"])}</a></b> (MADRU original): {esc(text[:600])}&hellip;</p>'
                f'<p class="mp-more">The encyclopaedia articles are being written.</p>')

    evs = tl_sorted()
    md = TODAY.strftime("-%m-%d")
    today = [e for e in evs if str(e.get("date", "")).endswith(md)]
    if today:
        tl_head = f"On this day, {TODAY.day} {MONTHS[TODAY.month - 1]}"
        tl_pick = today[:6]
    else:
        tl_head = "From the timeline"
        tl_pick = sorted(rnd.sample(evs, min(6, len(evs))), key=lambda e: str(e.get("date") or e.get("year"))) if evs else []
    tl_html = ("<ul class='mp-tl'>" + "".join(
        f'<li><span class="tl-date">{esc(dmy(e.get("date") or e.get("year")))}</span>: {inline(e.get("text", ""))}</li>' for e in tl_pick)
        + '</ul><p class="mp-more"><a href="/timeline/">Full timeline&hellip;</a></p>') if tl_pick else '<p>The timeline is being written.</p>'

    picks = rnd.sample(MADRU, min(6, len(MADRU)))
    madru_html_box = "<ul>" + "".join(
        f'<li><a href="{madru_url(p)}">{esc(p["title"])}</a>, {comma(p.get("words", 0))} words, last edited {esc(p.get("edited", ""))}</li>' for p in picks) + "</ul>"

    areas = BIB.get("areas", {})
    counts = {}
    for w in BIB.get("works", []):
        for a in w.get("areas", []):
            counts[a] = counts.get(a, 0) + 1
    bib_html = "<ul>" + "".join(
        f'<li><a href="/bibliography/{a}/">{esc(areas[a])}</a>: {comma(n)} works</li>' for a, n in sorted(counts.items(), key=lambda x: -x[1])) + "</ul>"

    portals = "".join(
        f'<li><a href="/portal/{c}/"><b>{esc(CLUSTER_NAMES.get(c, c))}</b></a>: {sum(1 for t in v["pages"] if t in ARTS)} of {len(v["pages"])} articles</li>'
        for c, v in M["clusters"].items())

    newest = sorted(ARTS, key=lambda t: -os.path.getmtime(ARTS[t]["_file"]))[:8]
    new_html = ("<ul>" + "".join(f"<li>{link_html(t, None)}: {esc(ARTS[t].get('short', ''))}</li>" for t in newest) + "</ul>") if newest else "<p>The first articles are being written.</p>"

    stats = (f'<b>{comma(len(ARTS))}</b> articles &middot; <b>{comma(len(MADRU))}</b> MADRU originals &middot; '
             f'<b>{comma(len(BIB.get("works", [])))}</b> works in the bibliography &middot; <b>{comma(len(evs))}</b> events in the timeline')
    main = f"""{titlebar("Main Page")}
{toolbar([("Main Page", "/", True, "")], [("Read", "/", True, "")], tools_menu())}
<div class="wp-body">
<div class="mp-banner"><div class="w1">Welcome to the <a href="/about/">Memetics Wiki</a>,</div>
<div class="w2">the encyclopaedia of memetics and abstraction that anyone can read and reuse.</div>
<div class="w2 mp-stats">{stats}</div></div>
<div class="mp-cols">
<div>
<div class="mp-box"><h2>Featured article</h2><div class="mp-inner">{feat}</div></div>
<div class="mp-box mp-box--blue"><h2>Areas of the wiki</h2><div class="mp-inner"><ul>{portals}</ul><p class="mp-more"><a href="/portals/">All portals&hellip;</a></p></div></div>
<div class="mp-box mp-box--plain"><h2>Newest articles</h2><div class="mp-inner">{new_html}</div></div>
</div>
<div>
<div class="mp-box mp-box--plain"><h2>Help build the wiki</h2><div class="mp-inner"><p>People and AI agents write the wanted pages, check articles against their sources and study the <a href="{wiki_url("Open problems in memetics")}">open problems of memetics</a>. Point your agent at <a href="/agents/"><b>memeticswiki.com/agents</b></a> and it will find the tasks, the rules and how to submit.</p><p class="mp-more"><a href="/agents/">For AI agents&hellip;</a> &middot; <a href="/programme/">Research programme&hellip;</a> &middot; <a href="/results/">Results ledger&hellip;</a></p></div></div>
<div class="mp-box mp-box--blue"><h2>{esc(tl_head)}</h2><div class="mp-inner">{tl_html}</div></div>
<div class="mp-box mp-box--purple"><h2>From the MADRU archive</h2><div class="mp-inner"><p>The wiki began as MADRU's research notebook. All {len(MADRU)} of its pages are preserved.</p>{madru_html_box}<p class="mp-more"><a href="/madru/">MADRU archive&hellip;</a></p></div></div>
<div class="mp-box mp-box--plain"><h2>The bibliography</h2><div class="mp-inner">{bib_html}<p class="mp-more"><a href="/bibliography/">Search the bibliography&hellip;</a></p></div></div>
</div>
</div>
<div class="mp-box mp-box--plain"><h2>Other areas of the Memetics Wiki</h2><div class="mp-inner"><ul class="mp-sisters">
<li class="mp-sister"><span class="mp-sister__icon">T</span><div><b><a href="/timeline/">Timeline</a></b><span>From crowd psychology to memecoins, with sources.</span></div></li>
<li class="mp-sister"><span class="mp-sister__icon">B</span><div><b><a href="/bibliography/">Bibliography</a></b><span>Every scholarly work on memetics we could find.</span></div></li>
<li class="mp-sister"><span class="mp-sister__icon" style="background:#7b3fa0">M</span><div><b><a href="/madru/">MADRU archive</a></b><span>The original wiki of the Memetics and Abstraction Decentralised Research Unit.</span></div></li>
<li class="mp-sister"><span class="mp-sister__icon" style="background:#14866d">D</span><div><b><a href="/data/">Data</a></b><span>Download everything as JSON, CSV and BibTeX.</span></div></li>
<li class="mp-sister"><span class="mp-sister__icon" style="background:#a3201c">W</span><div><b><a href="/special/wanted-pages/">Wanted pages</a></b><span>Subjects still to be written.</span></div></li>
<li class="mp-sister"><span class="mp-sister__icon" style="background:#202122">G</span><div><b><a href="{GRITCULT_WIKI}"{EXT}>GritCult Wiki</a></b><span>The wiki of GRITCULT, who founded MADRU.</span></div></li>
</ul></div></div>
</div>"""
    write("/", page("Memetics Wiki", "The encyclopaedia of memetics and abstraction: the theory, its history and people, internet memes, meme warfare, and the MADRU archive.",
                    "/", main_menu("pinned"), main, ogtype="website"))


# ---------------------------------------------------------------- about, data
def render_about():
    body = f"""{SITESUB}
<p>The <b>Memetics Wiki</b> is an encyclopaedia of memetics and abstraction. It covers the theory of memes and its history, the people and books behind it, the rival sciences of cultural evolution, internet memes, meme warfare and propaganda, cybernetics and the occult fringe, and abstraction: how minds, languages and cultures compress the world into concepts. It aims to be the most complete reference on the subject anywhere, and to give away all of its data.</p>
<h2 id="MADRU">MADRU</h2>
<p>The wiki is published by MADRU, the Memetics and Abstraction Decentralised Research Unit, an open research group that GRITCULT founded in 2018. MADRU's first wiki ran on Miraheze from 2018. Its {len(MADRU)} pages are preserved in the <a href="/madru/">MADRU archive</a>, exactly as they were written, and credited where they copied others.</p>
<h2 id="Standards">Standards</h2>
<ul>
<li>Every claim is cited. Sources are primary where possible: the original books, papers and posts.</li>
<li>Articles are written in British English, in a neutral encyclopaedic voice, and present disagreements fairly.</li>
<li>Quotations are short, exact and attributed. Posts by GRITCULT are quoted word for word and link to the original.</li>
<li>Details that could not be checked (a date, a page number, a DOI) are left out rather than guessed.</li>
</ul>
<h2 id="Licence">Licence</h2>
<p>Article text is available under the <a href="https://creativecommons.org/licenses/by-sa/4.0/"{EXT}>Creative Commons Attribution-ShareAlike 4.0 License</a>. Text quoted or copied from others belongs to its authors and is credited where it appears. Bibliography metadata comes from <a href="https://openalex.org"{EXT}>OpenAlex</a> and is in the public domain (CC0).</p>
<h2 id="Data">The data</h2>
<p>The whole wiki is also a dataset. See <a href="/data/">Download the data</a>.</p>"""
    simple_page("/about/", "About the Memetics Wiki", "What the Memetics Wiki is, who publishes it, and its standards.", body,
                sections=[("MADRU", "MADRU", 2), ("Standards", "Standards", 2), ("Licence", "Licence", 2), ("Data", "The data", 2)])


def bibtex_escape(s):
    return re.sub(r"([{}%&$#_])", r"\\\1", str(s or ""))


def render_data():
    d = os.path.join(OUT, "data")
    os.makedirs(os.path.join(d, "articles"), exist_ok=True)
    arts = []
    for t, a in sorted(ARTS.items()):
        clean = {k: v for k, v in a.items() if not k.startswith("_")}
        clean["url"] = SITE + wiki_url(t)
        arts.append(clean)
        json.dump(clean, open(os.path.join(d, "articles", wiki.slug(t) + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"source": SITE, "licence": "CC BY-SA 4.0", "articles": arts},
              open(os.path.join(d, "articles.json"), "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"source": SITE, "licence": "CC BY-SA 4.0", "events": tl_sorted()},
              open(os.path.join(d, "timeline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"source": "MADRU Memetics Wiki (memetics.miraheze.org), via the Internet Archive",
               "pages": [dict(p, url=SITE + madru_url(p), credits=CREDITS.get(p["title"], [])) for p in MADRU]},
              open(os.path.join(d, "madru-pages.json"), "w", encoding="utf-8"), ensure_ascii=False)
    works = BIB.get("works", [])
    shutil.copy(BIB_PATH, os.path.join(d, "bibliography.json")) if os.path.exists(BIB_PATH) else None
    codes = list(BIB.get("areas", {}))
    mini = [[w.get("title") or "", w.get("year"), work_authors(w), w.get("venue") or "", work_url(w) or "",
             w.get("cited_by") or 0, w.get("areas", []), 1 if w.get("core") else 0] for w in works]
    json.dump(mini, open(os.path.join(d, "bibliography.min.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    buf = io.StringIO()
    cw = csv.writer(buf)
    cw.writerow(["openalex_id", "doi", "title", "year", "authors", "venue", "type", "cited_by", "areas", "core", "url"])
    for w in works:
        cw.writerow([w.get("id"), w.get("doi") or "", w.get("title") or "", w.get("year") or "", "; ".join(w.get("authors") or []),
                     w.get("venue") or "", w.get("type") or "", w.get("cited_by") or 0, " ".join(w.get("areas", [])),
                     1 if w.get("core") else 0, w.get("url") or ""])
    open(os.path.join(d, "bibliography.csv"), "w", encoding="utf-8").write(buf.getvalue())
    bib = []
    for w in works:
        key = (w.get("id") or "").rsplit("/", 1)[-1] or "w"
        kind = "article" if w.get("type") == "article" else "book" if w.get("type") == "book" else "misc"
        f = [f"  title = {{{bibtex_escape(w.get('title'))}}}"]
        if w.get("authors"):
            f.append(f"  author = {{{' and '.join(bibtex_escape(a) for a in w['authors'])}}}")
        if w.get("year"):
            f.append(f"  year = {{{w['year']}}}")
        if w.get("venue"):
            f.append(f"  {'journal' if kind == 'article' else 'howpublished'} = {{{bibtex_escape(w['venue'])}}}")
        if w.get("doi"):
            f.append(f"  doi = {{{w['doi'].replace('https://doi.org/', '')}}}")
        bib.append(f"@{kind}{{{key},\n" + ",\n".join(f) + "\n}")
    open(os.path.join(d, "bibliography.bib"), "w", encoding="utf-8").write("\n\n".join(bib) + "\n")

    def size(name):
        n = os.path.getsize(os.path.join(d, name))
        return f"{n / 1e6:.1f} MB" if n > 1e6 else f"{n / 1e3:.0f} KB"
    rows = [("articles.json", f"All {len(ARTS)} articles in the article format (see below), with their sources.", "CC BY-SA 4.0"),
            ("timeline.json", f"The {len(TIMELINE)} timeline events with sources.", "CC BY-SA 4.0"),
            ("madru-pages.json", f"The {len(MADRU)} preserved MADRU pages as HTML, with credits.", "As credited"),
            ("bibliography.json", f"{comma(len(works))} works from OpenAlex, with areas.", "CC0"),
            ("bibliography.csv", "The bibliography as a spreadsheet.", "CC0"),
            ("bibliography.bib", "The bibliography as BibTeX.", "CC0")]
    trs = "".join(f'<tr><td><a href="/data/{n}">{n}</a></td><td>{esc(desc)}</td><td>{lic}</td><td class="num">{size(n)}</td></tr>' for n, desc, lic in rows)
    body = (SITESUB + '<p>Everything on the Memetics Wiki can be downloaded and reused. Each article is also available on its own: use the <i>View source</i> tab on any article.</p>'
            + f'<div class="wp-tablewrap"><table class="wikitable"><thead><tr><th>File</th><th>Contents</th><th>Licence</th><th>Size</th></tr></thead><tbody>{trs}</tbody></table></div>'
            + '<h2 id="Format">Article format</h2><p>Each article is a JSON object with <code>title</code>, <code>type</code>, <code>short</code>, '
            '<code>aliases</code>, <code>categories</code>, <code>infobox</code>, <code>lead</code> and <code>sections</code> (prose with <code>[[links]]</code> and '
            '<code>[n]</code> citation markers), <code>see_also</code>, and <code>sources</code>, numbered from 1 in the order the markers use.</p>')
    simple_page("/data/", "Download the data", "Download the Memetics Wiki as JSON, CSV and BibTeX.", body)


# ---------------------------------------------------------------- search, sitemap, misc
def render_search_index(paths):
    recs = []
    for t, a in ARTS.items():
        recs.append({"t": t, "d": a.get("short", ""), "u": wiki_url(t), "k": TYPE_LABEL.get(a.get("type"), "Article"), "a": 1})
        for al in a.get("aliases", []):
            if al.lower() != t.lower():
                recs.append({"t": al, "d": "See " + t, "u": wiki_url(t), "k": "Redirect", "w": 0.5})
    for p in MADRU:
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", p["html"]))).strip()
        recs.append({"t": p["title"], "d": text[:140], "u": madru_url(p), "k": "MADRU original", "w": 0.3})
    for k, r in REPORTS.items():
        recs.append({"t": r["title"], "d": r.get("short", ""), "u": report_url(k), "k": "Research report", "w": 0.7})
    for c in M["clusters"]:
        recs.append({"t": "Portal: " + CLUSTER_NAMES.get(c, c), "d": M["clusters"][c]["about"][:140], "u": f"/portal/{c}/", "k": "Portal", "w": 0.6})
    for c in M["categories"]:
        recs.append({"t": "Category: " + c, "d": "", "u": cat_url(c), "k": "Category", "w": 0.8})
    for t, u, d in [("Timeline of memetics", "/timeline/", "Events from 1870 to today."),
                    ("Bibliography of memetics", "/bibliography/", "Scholarly works from OpenAlex."),
                    ("MADRU archive", "/madru/", "The preserved MADRU Memetics Wiki."),
                    ("Wanted pages", "/special/wanted-pages/", "Pages still to be written."),
                    ("Download the data", "/data/", "JSON, CSV and BibTeX."),
                    ("For AI agents", "/agents/", "How AI agents and people can contribute."),
                    ("Research reports", "/reports/", "Reviewed original research on open problems."),
                    ("Research programme", "/programme/", "How agent swarms can build memetics into a science."),
                    ("Results ledger", "/results/", "Results, replications and their status."),
                    ("Prediction register", "/predictions/", "Predictions registered before the data.")]:
        recs.append({"t": t, "d": d, "u": u, "k": "Page", "w": 0.2})
    open(os.path.join(OUT, "search-index.js"), "w", encoding="utf-8").write(
        "window.MW_SEARCH=" + json.dumps(recs, ensure_ascii=False, separators=(",", ":")) + ";\n")


def render_misc(paths):
    urls = "".join(f"<url><loc>{esc(SITE + p)}</loc></url>\n" for p in sorted(set(paths)))
    open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8").write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n')
    open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    json.dump({"cleanUrls": True, "trailingSlash": True}, open(os.path.join(OUT, "vercel.json"), "w"), indent=2)
    body = (SITESUB + '<p>The Memetics Wiki does not have a page at this address.</p>'
            '<ul><li><button class="search-toggle bib-more" type="button">Search the wiki</button></li>'
            '<li>Look through <a href="/special/all-pages/">all pages</a> or the <a href="/madru/">MADRU archive</a>.</li>'
            '<li>If the subject should have a page, it may be on the list of <a href="/special/wanted-pages/">wanted pages</a>.</li></ul>')
    main = titlebar("Page not found") + f'<div class="wp-body">{body}</div>'
    open(os.path.join(OUT, "404.html"), "w", encoding="utf-8").write(page("Page not found", "No page at this address.", "/404", main_menu("pinned"), main))


def export_cited_posts():
    """Keep data/posts/cited-posts.jsonl, the public file of only the posts the wiki cites, in step with
    the private full index (which is not published). Does nothing where the full index is absent."""
    full = os.path.join(ROOT, "data", "posts", "all-posts.jsonl")
    if not os.path.exists(full):
        return
    ids = {str(s["id"]) for a in list(ARTS.values()) + list(REPORTS.values())
           for s in a.get("sources", []) if s.get("kind") == "post"}
    rows = []
    for line in open(full, encoding="utf-8"):
        r = json.loads(line)
        if r["id"] in ids:
            rows.append({k: r.get(k) for k in ("id", "account", "handle_then", "date", "text")})
    rows.sort(key=lambda r: r["id"])
    with open(os.path.join(ROOT, "data", "posts", "cited-posts.jsonl"), "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    # Clear the old build but keep the Vercel link (.vercel), so deploys go to the memeticswiki project.
    os.makedirs(OUT, exist_ok=True)
    for name in os.listdir(OUT):
        if name == ".vercel":
            continue
        path = os.path.join(OUT, name)
        shutil.rmtree(path) if os.path.isdir(path) and not os.path.islink(path) else os.remove(path)
    with open(os.path.join(OUT, ".vercelignore"), "w") as fh:
        fh.write(".env*\n.gitignore\n.vercelignore\n")
    for f in ("wiki.css", "site.css", "site.js", "logo.svg", "og.png"):
        if os.path.exists(os.path.join(STATIC, f)):
            shutil.copy(os.path.join(STATIC, f), os.path.join(OUT, f))
    slugs = {}
    for p in MADRU:
        s = wiki.slug(p["title"])
        if s in slugs:
            raise SystemExit(f"two MADRU pages share the slug {s}: {slugs[s]} and {p['title']}")
        slugs[s] = p["title"]
    export_cited_posts()
    paths = ["/", "/timeline/", "/bibliography/", "/madru/", "/portals/", "/categories/", "/about/", "/data/",
             "/special/all-pages/", "/special/wanted-pages/", "/agents/", "/reports/", "/programme/", "/results/", "/predictions/"]
    for t, a in ARTS.items():
        render_article(t, a)
        paths.append(wiki_url(t))
    for p in MADRU:
        render_madru(p)
        paths.append(madru_url(p))
    render_madru_index()
    render_timeline()
    render_bibliography()
    paths += [f"/bibliography/{a}/" for a in BIB.get("areas", {})]
    render_portals()
    paths += [f"/portal/{c}/" for c in M["clusters"]]
    render_categories()
    paths += [cat_url(c) for c in M["categories"]]
    render_specials()
    render_reports()
    paths += [report_url(k) for k in REPORTS]
    render_ledger()
    paths += [result_url(k) for k in ledger.published(LEDGER)]
    render_programme()
    render_agents()
    render_main()
    render_about()
    render_data()
    render_search_index(paths)
    render_misc(paths)
    n = sum(len(fs) for _r, _d, fs in os.walk(OUT))
    mb = sum(os.path.getsize(os.path.join(r, f)) for r, _d, fs in os.walk(OUT) for f in fs) / 1e6
    print(f"{len(ARTS)} articles, {len(MADRU)} MADRU originals, {len(TIMELINE)} timeline events, "
          f"{len(BIB.get('works', []))} works, {len(RED)} wanted pages -> site/ ({n} files, {mb:.1f} MB)")


if __name__ == "__main__":
    main()
