"""Merge data/openalex/*.jsonl into data/bibliography.json.

    python3 tools/merge_bibliography.py

Dedupes works by OpenAlex id, files each one under one or more areas, and
marks "core" works: ones whose title names the subject outright (meme,
memetics, memeplex, cultural evolution, abstraction and so on). The rest
matched on their abstract only and are kept, but listed after the core works.
"""
import glob
import json
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "data", "bibliography.json")

AREAS = {
    "memetics": "Memetics",
    "memetic-algorithms": "Memetic algorithms",
    "memes": "Memes and internet culture",
    "cultural-evolution": "Cultural evolution",
    "contagion": "Contagion and virality",
    "replicators": "Universal Darwinism and replicators",
    "fringe": "Hyperstition, egregores and meme warfare",
    "abstraction": "Abstraction",
}
ALG_TITLE = re.compile(r"algorithm|optimi[sz]|scheduling|\bsearch\b|evolutionary computation|metaheuristic|heuristic|solver|routing|"
                       r"np-hard|swarm|genetic programming|multi-?objective|benchmark|clustering|feature selection|particle|tabu|"
                       r"annealing|knapsack|travel+ing salesman|vehicle|allocation|memetic comput|computational intelligence|"
                       r"memetic framework|memetic approach|hybrid", re.I)
ALG_TOPIC = re.compile(r"metaheuristic|optimi[sz]ation|evolutionary algorithm|scheduling|vehicle routing|"
                       r"multi-objective|swarm|neural network|machine learning|fuzzy", re.I)
MEME_WORD = re.compile(r"(?<![A-Za-zÀ-ɏ])(memes?|memetics?|memetically|memeplex(es)?|memecoins?|meme-?coins?|"
                       r"meme stocks?|memeing|memeification|memefication|memescape)(?![A-Za-zÀ-ɏ])", re.I)
MEME_NOISE = re.compile(r"\bMEME\b(?!s)|motif", re.I)  # the MEME motif-discovery tool
CORE = {
    "cultural-evolution": re.compile(r"cultural (evolution|transmission|selection|attraction)|dual inheritance|gene-culture", re.I),
    "contagion": re.compile(r"contagion|cascade|viral|diffusion", re.I),
    "replicators": re.compile(r"darwinism|evolutionary epistemology|replicator", re.I),
    "fringe": re.compile(r"hyperstition|egregore|information hazard|infohazard|memetic warfare|meme war", re.I),
    "abstraction": re.compile(r"abstract|general semantics|map and territory|map-territory|korzybski", re.I),
}


def areas_for(set_name, w):
    t = w.get("title") or ""
    if set_name == "memetics":
        if ALG_TITLE.search(t) or ALG_TOPIC.search(w.get("topic") or ""):
            return ["memetic-algorithms"], bool(re.search(r"memetic", t, re.I))
        return ["memetics"], bool(MEME_WORD.search(t))
    if set_name == "meme-titles":
        if not MEME_WORD.search(t) or (MEME_NOISE.search(t) and not re.search(r"memes|internet", t, re.I)):
            return [], False  # French "meme", or the MEME motif tool
        return ["memes"], True
    if set_name.startswith("abstraction"):
        return ["abstraction"], bool(CORE["abstraction"].search(t))
    return [set_name], bool(CORE.get(set_name, re.compile("x^")).search(t))


def main():
    works = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "openalex", "*.jsonl"))):
        set_name = os.path.basename(path)[:-6]
        for line in open(path, encoding="utf-8"):
            w = json.loads(line)
            areas, core = areas_for(set_name, w)
            if not areas:
                continue
            cur = works.setdefault(w["id"], dict(w, areas=[], core=False))
            for a in areas:
                if a not in cur["areas"]:
                    cur["areas"].append(a)
            cur["core"] = cur["core"] or core
    out = sorted(works.values(), key=lambda w: (-(w.get("year") or 0), -(w.get("cited_by") or 0)))
    json.dump({"source": "OpenAlex (https://openalex.org), CC0", "areas": AREAS, "works": out},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    by = {}
    for w in out:
        for a in w["areas"]:
            by[a] = by.get(a, 0) + 1
    print(f"{len(out)} works ({sum(1 for w in out if w['core'])} core) -> {OUT}")
    for a, n in sorted(by.items(), key=lambda x: -x[1]):
        print(f"  {AREAS[a]}: {n}")


if __name__ == "__main__":
    main()
