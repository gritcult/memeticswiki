"""Build the public test sets in data/testsets/: synthetic files whose measures are known in advance.

The files are frozen: rerunning this script must reproduce them byte for byte, and
tests/test_memetics.py checks the library against data/testsets/answers.json.
Hidden test sets for the benchmark are made the same way with seeds MADRU keeps private.

    python3 tools/make_testsets.py
"""

import json
import math
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "testsets")
SRC = {"kind": "artificial", "protocol": None, "dataset": None, "licence": "CC0"}


def vocab(rng, n=400):
    cons, vows = "bdfgklmnprstvz", "aeiou"
    words = set()
    while len(words) < n:
        words.add("".join(rng.choice(cons) + rng.choice(vows) for _ in range(rng.choice((2, 3)))))
    return sorted(words)


def tree(fid, desc, rng, edit, groups=6, roots=3, chains=2, gens=5, length=40, roots_from=None):
    """Chains of copies. edit(words, rng, group) returns the copy of a word list."""
    V = vocab(rng)
    items, events = [], []
    for g in range(1, groups + 1):
        gid = f"g{g}"
        for v in range(1, roots + 1):
            rid = f"{gid}-r{v}"
            words = roots_from(rng, V, gid) if roots_from else [rng.choice(V) for _ in range(length)]
            items.append({"id": rid, "t": 0, "group": gid, "content": " ".join(words), "meta": {"version": v}})
            for c in range(1, chains + 1):
                chain, prev, cur = f"{rid}-c{c}", rid, words
                for k in range(1, gens + 1):
                    cur = edit(list(cur), rng, gid)
                    iid = f"{chain}-g{k}"
                    items.append({"id": iid, "t": k, "group": gid, "content": " ".join(cur), "meta": {"chain": chain}})
                    events.append({"child": iid, "parent": prev, "t": k})
                    prev = iid
    return {"format": "lineage/0.1", "id": fid, "description": desc, "source": SRC, "truth": "complete",
            "items": items, "events": events}


def main(out=OUT):
    os.makedirs(out, exist_ok=True)
    files = {}

    # 1. Perfect copies: fidelity 1, attraction 0, nearest-earlier always picks the root.
    files["copy-perfect"] = tree("copy-perfect", "Exact copies along every chain.", random.Random(101), lambda w, rng, g: w)

    # 2. Each copy replaces exactly 4 of 40 words with a word never used before: per-step similarity 0.9.
    fresh = iter(f"new{k:05d}" for k in range(100000))

    def substitute(w, rng, g):
        for i in rng.sample(range(len(w)), 4):
            w[i] = next(fresh)
        return w
    files["copy-substitute"] = tree("copy-substitute", "Each copy replaces 4 of 40 words with new words.",
                                    random.Random(102), substitute)

    # 3. Convergence: every group has a hidden attractor text; each copy moves 4 words towards it.
    rng3 = random.Random(103)
    V3 = vocab(random.Random(1003))
    attractor = {f"g{g}": [rng3.choice(V3) for _ in range(40)] for g in range(1, 7)}

    def from_attractor(rng, V, gid):
        w = list(attractor[gid])
        for i in rng.sample(range(40), 24):
            w[i] = rng.choice(V3)
        return w

    def converge(w, rng, gid):
        diff = [i for i in range(len(w)) if w[i] != attractor[gid][i]]
        for i in rng.sample(diff, min(4, len(diff))):
            w[i] = attractor[gid][i]
        return w
    files["converge"] = tree("converge", "Starting versions share 16 of 40 words with a hidden attractor; each copy restores 4 more.",
                             rng3, converge, roots_from=from_attractor)

    # 4. Spread: items with known exposures and copies.
    items, events = [], []
    rng4 = random.Random(104)
    for k in range(1, 21):
        items.append({"id": f"a{k}", "t": 0, "content": f"item {k}", "exposures": 50})
    n = 0
    for k in range(1, 21):
        for _ in range(k % 5 + 1):  # 1 to 5 copies each: 60 copies in all over 1,000 exposures
            n += 1
            items.append({"id": f"b{n}", "t": 1, "content": f"item {k}"})
            events.append({"child": f"b{n}", "parent": f"a{k}", "t": 1})
    rng4.shuffle(items)
    files["spread"] = {"format": "lineage/0.1", "id": "spread", "description": "20 items, 50 exposures each, 60 copies in all.",
                       "source": SRC, "truth": "complete", "items": items, "events": events}

    # 5. Frequencies: neutral drift, and the same with one variant under selection.
    import sys
    sys.path.insert(0, ROOT)
    from memetics.selection import neutral_frequencies
    files["neutral"] = neutral_frequencies(30, N=200, mu=0.01, seed=105)
    files["neutral"]["id"] = "neutral"
    rng6 = random.Random(106)
    series, v = [], 0.2
    for t in range(30):
        total = 10000
        counts = {}
        c = sum(1 for _ in range(total) if rng6.random() < v)
        counts["favoured"] = c
        rest = total - c
        shares = [0.25 + 0.02 * math.sin(t / 3 + j) for j in range(4)]  # four neutral variants share the rest
        for j, share in enumerate(shares):
            counts[f"other{j + 1}"] = int(rest * share / sum(shares))
        series.append({"t": t, "total": total, "counts": counts})
        v = v + 0.08 * v * (1 - v)
    files["favoured"] = {"format": "frequencies/0.1", "id": "favoured",
                         "description": "One variant rising under selection (s = 0.08) from 20%, sampled from 10,000 each step.",
                         "source": SRC, "unit": "generation", "series": series}

    for name, d in files.items():
        ext = "frequencies" if d["format"].startswith("frequencies") else "lineage"
        with open(os.path.join(out, f"{name}.{ext}.json"), "w", encoding="utf-8") as fh:
            json.dump(d, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
    print(f"wrote {len(files)} test sets to {out}")


if __name__ == "__main__":
    main()
