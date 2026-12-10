"""Pull the bibliography from OpenAlex (data is CC0) into data/openalex/.

    python3 tools/pull_openalex.py            # every set
    python3 tools/pull_openalex.py memetics   # one set

Each set is one OpenAlex filter. Results are written as JSON lines, one work
per line, with only the metadata we republish (no abstracts). Re-running a set
overwrites its file. tools/merge_bibliography.py dedupes the sets afterwards.
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "openalex")
API = "https://api.openalex.org/works"
FIELDS = ("id,doi,title,publication_year,publication_date,type,authorships,"
          "primary_location,cited_by_count,open_access,language,primary_topic")

# name -> (OpenAlex filter, what the set is)
SETS = {
    "memetics": ('title_and_abstract.search.exact:memetics OR memetic OR memeplex OR memeplexes',
                 "works that use memetics, memetic or memeplex in the title or abstract"),
    "meme-titles": ('title.search.exact:meme OR memes OR memecoin OR memecoins OR "meme coin" OR "meme coins" OR "meme stock" OR "meme stocks"',
                    "works with meme or memes in the title (French 'meme' and the MEME motif tool are filtered out later)"),
    "cultural-evolution": ('title_and_abstract.search.exact:"cultural evolution" OR "cultural transmission" OR "gene-culture coevolution" OR "dual inheritance" OR "cultural attraction" OR "cultural selection"',
                           "cultural evolution, cultural transmission and dual inheritance theory"),
    "contagion": ('title_and_abstract.search.exact:"social contagion" OR "thought contagion" OR "information cascade" OR "information cascades" OR "idea diffusion" OR "viral marketing"',
                  "social contagion, information cascades and viral spread"),
    "replicators": ('title_and_abstract.search.exact:"universal darwinism" OR "evolutionary epistemology" OR "cultural replicator" OR "cultural replicators" OR "replicator theory"',
                    "universal Darwinism, evolutionary epistemology and replicator theory"),
    "fringe": ('title_and_abstract.search.exact:hyperstition OR egregore OR egregores OR "information hazard" OR "information hazards" OR infohazard OR "memetic warfare" OR "meme war" OR "meme warfare"',
               "hyperstition, egregores, information hazards and meme warfare"),
    "abstraction-semantics": ('title_and_abstract.search.exact:"ladder of abstraction" OR "general semantics" OR "map-territory" OR "map and territory" OR "abstraction hierarchy" OR "structural differential"',
                              "the ladder of abstraction, general semantics and the map and territory"),
    "abstraction-cognition": ('title_and_abstract.search.exact:"abstract concepts" OR "abstract thought" OR "abstract thinking" OR "concept formation" OR "conceptual abstraction" OR "cognitive abstraction"',
                              "abstraction in cognition: abstract concepts, abstract thought and concept formation"),
    "abstraction-levels": ('title_and_abstract.search.exact:"levels of abstraction" OR "level of abstraction" OR "leaky abstraction" OR "leaky abstractions"',
                           "levels of abstraction, mostly in computing and systems design"),
}


def get(url, tries=6):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "memetics-wiki-bibliography/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # rate limits and timeouts: back off and retry
            wait = 2 ** i
            print(f"  retry {i + 1} in {wait}s: {e}", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"gave up on {url}")


def slim(w):
    loc = w.get("primary_location") or {}
    src = loc.get("source") or {}
    oa = w.get("open_access") or {}
    topic = w.get("primary_topic") or {}
    return {
        "id": w["id"].rsplit("/", 1)[-1],
        "doi": (w.get("doi") or "").replace("https://doi.org/", "") or None,
        "title": w.get("title"),
        "year": w.get("publication_year"),
        "date": w.get("publication_date"),
        "type": w.get("type"),
        "authors": [a["author"]["display_name"] for a in (w.get("authorships") or [])[:12] if a.get("author")],
        "n_authors": len(w.get("authorships") or []),
        "venue": src.get("display_name"),
        "url": loc.get("landing_page_url"),
        "oa_url": oa.get("oa_url"),
        "cited_by": w.get("cited_by_count", 0),
        "language": w.get("language"),
        "topic": topic.get("display_name"),
    }


KEY = os.environ.get("OPENALEX_API_KEY", "")  # optional; without one OpenAlex allows ~100 requests a day
PAGE_CAP = 10000  # page= paging stops at 10,000 results, so bigger sets are split by year


def query(flt, page, per_page=200):
    params = {"filter": flt, "per-page": per_page, "page": page, "select": FIELDS}
    if KEY:
        params["api_key"] = KEY
    return get(f"{API}?{urllib.parse.urlencode(params)}")


def count(flt):
    return query(flt, 1, per_page=1)["meta"]["count"]


def slices(flt, lo=1500, hi=2030):
    """Year-range filters that each hold under PAGE_CAP works."""
    sub = f"{flt},publication_year:{lo}-{hi}"
    if lo == hi or count(sub) <= PAGE_CAP:
        return [sub]
    mid = (lo + hi) // 2
    return slices(flt, lo, mid) + slices(flt, mid + 1, hi)


def pull(name):
    flt, _what = SETS[name]
    path = os.path.join(OUT, f"{name}.jsonl")
    tmp = path + ".part"
    total = count(flt)
    parts = [flt] if total <= PAGE_CAP else slices(flt)
    n = 0
    with open(tmp, "w", encoding="utf-8") as f:
        for part in parts:
            page = 1
            while True:
                d = query(part, page)
                for w in d["results"]:
                    if w.get("title"):
                        f.write(json.dumps(slim(w), ensure_ascii=False) + "\n")
                        n += 1
                if len(d["results"]) < 200 or page * 200 >= PAGE_CAP:
                    break
                page += 1
                time.sleep(0.15)
            print(f"  {name}: {n}/{total}", file=sys.stderr)
    os.replace(tmp, path)
    print(f"{name}: {n} works (OpenAlex count {total})")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for s in (sys.argv[1:] or list(SETS)):
        pull(s)
