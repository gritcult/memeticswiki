"""Fidelity, attraction, spread and lineage recovery (docs/MEASURES.md)."""

import bisect
import random
from itertools import combinations

from .io import Lineage
from .similarity import VERSION as SIM, Matcher, sim
from .stats import bootstrap, mean, r, slope, wilson

MIN_UNITS_FOR_INTERVAL = 5
FORM_THRESHOLD = 0.6


def _unit_name(L):
    return "chains" if any((it.get("meta") or {}).get("chain") for it in L.items.values()) else "roots"


def _gen(L, iid):
    return L.items[iid]["t"] - L.items[L.root(iid)]["t"]


# ---------------------------------------------------------------- 1. fidelity
def fidelity(d):
    """Per-step fidelity, with retention by generation. Needs events."""
    L = Lineage(d)
    if not L.parent:
        raise ValueError("fidelity needs copying events")
    per_unit = {}
    for c, p in L.parent.items():
        per_unit.setdefault(L.unit(c), []).append(sim(L.items[p]["content"], L.items[c]["content"]))
    units = list(per_unit.values())
    total = sum(len(u) for u in units)
    est = sum(sum(u) for u in units) / total

    def pooled(sample):
        n = sum(len(u) for u in sample)
        return sum(sum(u) for u in sample) / n if n else float("nan")

    lo, hi = bootstrap(units, pooled) if len(units) >= MIN_UNITS_FOR_INTERVAL else (None, None)
    by_gen, xs, ys = {}, [], []
    for iid in L.parent:
        g = _gen(L, iid)
        s = sim(L.items[L.root(iid)]["content"], L.items[iid]["content"])
        by_gen.setdefault(g, []).append(s)
        xs.append(g)
        ys.append(s)
    return {"estimate": r(est), "ci_low": r(lo), "ci_high": r(hi), "n": len(units), "unit": _unit_name(L),
            "similarity": SIM, "events": total, "retention_slope": r(slope(xs, ys)),
            "per_generation": {str(g): r(mean(v)) for g, v in sorted(by_gen.items())}}


# ---------------------------------------------------------------- 2. attraction
def _forms(texts):
    """Clusters of texts linked at similarity >= FORM_THRESHOLD (single linkage)."""
    n = len(texts)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, j in combinations(range(n), 2):
        if sim(texts[i], texts[j]) >= FORM_THRESHOLD:
            parent[find(i)] = find(j)
    return len({find(i) for i in range(n)})


def attraction(d):
    """Change in similarity between descendants of different starting versions, per group."""
    L = Lineage(d)
    groups = {}
    for iid in L.items:
        groups.setdefault(L.group(iid), []).append(iid)
    per_group, curves, forms0, forms1, skipped = {}, {}, 0, 0, 0
    for g, ids in sorted(groups.items()):
        gen = {i: _gen(L, i) for i in ids}
        if any(not float(x).is_integer() for x in gen.values()):
            raise ValueError("attraction needs whole-number generations (t counted in copying steps)")
        last = {}
        for i in ids:
            if gen[i] > 0:
                u = L.unit(i)
                last[u] = max(last.get(u, 0), gen[i])
        G = min(last.values()) if last else 0
        at = {}
        for i in ids:
            at.setdefault(gen[i], []).append(i)
        # compare like with like: only starting versions that still have copies at generation G
        live = {L.root(i) for i in at.get(G, [])} if G > 0 else set()
        live = {x for x in live if L.group(x) == g}
        if len(live) < 2:
            skipped += 1
            continue
        curve = {}
        for k in sorted(x for x in at if x <= G):
            members = sorted(i for i in at[k] if L.root(i) in live)
            pairs = [sim(L.items[a]["content"], L.items[b]["content"])
                     for a, b in combinations(members, 2) if L.root(a) != L.root(b)]
            if pairs:
                curve[k] = mean(pairs)
        if 0 not in curve or G not in curve:
            skipped += 1
            continue
        per_group[g] = curve[G] - curve[0]
        curves[g] = curve
        forms0 += _forms([L.items[i]["content"] for i in sorted(at.get(0, [])) if i in live])
        forms1 += _forms([L.items[i]["content"] for i in sorted(at.get(G, [])) if L.root(i) in live])
    if not per_group:
        raise ValueError("attraction needs at least one group with two or more starting versions that still have copies")
    vals = list(per_group.values())
    lo, hi = bootstrap(vals, mean) if len(vals) >= MIN_UNITS_FOR_INTERVAL else (None, None)
    gens = sorted({k for c in curves.values() for k in c})
    return {"estimate": r(mean(vals)), "ci_low": r(lo), "ci_high": r(hi), "n": len(vals), "unit": "groups",
            "similarity": SIM, "by_group": {g: r(v) for g, v in per_group.items()},
            "per_generation": {str(k): r(mean([c[k] for c in curves.values() if k in c])) for k in gens},
            "forms_start": forms0, "forms_end": forms1, "groups_skipped": skipped}


# ---------------------------------------------------------------- 3. spread
def spread(d):
    """Copies per exposure, pooled, with a Wilson interval."""
    L = Lineage(d)
    rows = [(iid, it["exposures"], len(L.children.get(iid, []))) for iid, it in L.items.items() if "exposures" in it]
    if not rows:
        raise ValueError("spread needs exposures on items")
    over = [iid for iid, e, c in rows if c > e]
    if over:
        raise ValueError(f"{len(over)} items have more copies than exposures, such as {over[0]!r}")
    k = sum(c for _i, _e, c in rows)
    n = sum(e for _i, e, _c in rows)
    if n == 0:
        raise ValueError("spread needs at least one exposure")
    lo, hi = wilson(k, n)
    rates = sorted(c / e for _i, e, c in rows if e > 0)
    med = rates[len(rates) // 2] if len(rates) % 2 else (rates[len(rates) // 2 - 1] + rates[len(rates) // 2]) / 2
    rel = sorted(((iid, (c / e) / med) for iid, e, c in rows if e > 0), key=lambda x: -x[1])[:20] if med > 0 else []
    return {"estimate": r(k / n), "ci_low": r(lo), "ci_high": r(hi), "n": n, "unit": "exposures",
            "items": len(rows), "copies": k, "median_item_rate": r(med),
            "top_relative": [{"id": iid, "relative": r(v)} for iid, v in rel] if med > 0 else None}


# ---------------------------------------------------------------- 5. lineage recovery
def _earlier_index(L):
    """For each group, items sorted by (t, id), with their t values for bisecting."""
    idx = {}
    for iid, it in L.items.items():
        idx.setdefault(L.group(iid), []).append((it["t"], iid))
    out = {}
    for g, rows in idx.items():
        rows.sort()
        out[g] = ([t for t, _ in rows], [i for _, i in rows])
    return out


def nearest_earlier(d):
    """Baseline reconstruction: each item's parent is its most similar earlier item in the same group."""
    L = Lineage(d)
    idx = _earlier_index(L)
    parents = {}
    for iid, it in L.items.items():
        ts, ids = idx[L.group(iid)]
        cands = ids[:bisect.bisect_left(ts, it["t"])]
        if not cands:
            parents[iid] = None
            continue
        m = Matcher(it["content"])
        best, best_s = None, -1.0
        for c in cands:  # already in (t, id) order, so ties keep the earliest
            s = m(L.items[c]["content"])
            if s > best_s:
                best, best_s = c, s
        parents[iid] = best
    return parents


def recovery(d, parents, method=None):
    """Score a reconstruction against the true copying tree: accuracy, chance and lift."""
    L = Lineage(d)
    if d.get("truth") != "complete":
        raise ValueError("lineage recovery is scored only on files with truth complete")
    missing = [i for i in L.items if i not in parents]
    if missing:
        raise ValueError(f"the reconstruction has no entry for {len(missing)} items, such as {missing[0]!r}")
    idx = _earlier_index(L)
    grouped = any(it.get("group") is not None for it in L.items.values())
    per_unit = {}
    roots_null = roots = 0
    for iid, it in L.items.items():
        if iid not in L.parent:
            roots += 1
            roots_null += parents[iid] is None
            continue
        ts, _ids = idx[L.group(iid)]
        n_cand = bisect.bisect_left(ts, it["t"])
        u = L.group(iid) if grouped else L.root(iid)
        row = per_unit.setdefault(u, [0, 0, 0.0])
        row[0] += parents[iid] == L.parent[iid]
        row[1] += 1
        row[2] += 1 / n_cand if n_cand else 1.0

    def lift(sample):
        c = sum(x[0] for x in sample)
        n = sum(x[1] for x in sample)
        ch = sum(x[2] for x in sample) / n if n else float("nan")
        return (c / n - ch) / (1 - ch) if n and ch < 1 else float("nan")

    units = list(per_unit.values())
    if not units:
        raise ValueError("no items with a true parent to score")
    c = sum(x[0] for x in units)
    n = sum(x[1] for x in units)
    ch = sum(x[2] for x in units) / n
    lo, hi = bootstrap(units, lift) if len(units) >= MIN_UNITS_FOR_INTERVAL else (None, None)
    return {"estimate": r(lift(units)), "ci_low": r(lo), "ci_high": r(hi), "n": len(units),
            "unit": "groups" if grouped else "roots", "similarity": SIM, "method": method,
            "accuracy": r(c / n), "chance": r(ch), "items": n, "roots_left_without_parent": f"{roots_null}/{roots}"}


def strip(d, seed=None):
    """Remove events, agents and meta, and rename items, for a blind reconstruction. Returns (file, mapping).

    The renaming is random from the operating system unless a seed is given, and the mapping is the
    secret: anyone holding it, or able to reproduce the shuffle, knows the answers.
    """
    rng = random.SystemRandom() if seed is None else random.Random(seed)
    items = list(d["items"])
    rng.shuffle(items)
    width = len(str(len(items)))
    mapping, out = {}, []
    for k, it in enumerate(items, 1):
        new = f"x{k:0{width}d}"
        mapping[new] = it["id"]
        row = {"id": new, "t": it["t"], "content": it["content"]}
        if it.get("group") is not None:
            row["group"] = it["group"]
        out.append(row)
    out.sort(key=lambda x: (x.get("group", ""), x["t"], x["id"]))
    stripped = {"format": d["format"], "id": "blind-" + "".join(rng.choice("0123456789abcdef") for _ in range(10)),
                "description": "A lineage file with its events removed, for blind reconstruction.",
                "source": {"kind": d["source"].get("kind"), "licence": d["source"].get("licence")}, "truth": "none",
                "items": out, "events": []}
    return stripped, mapping
