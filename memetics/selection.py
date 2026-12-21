"""Selection: the frequency increment test, the Price decomposition and a neutral reference (docs/MEASURES.md)."""

import math
import random
from collections import Counter

from .stats import bh_adjust, r, t_test, wilson

MIN_COUNT = 10        # a time point is used only if the variant, and the rest, each have at least this count
MIN_INCREMENTS = 5
ALPHA = 0.05
NEUTRAL_N = 200
NEUTRAL_MU = 0.01
NEUTRAL_RUNS = 200


# ---------------------------------------------------------------- frequency increment test
def fit_test(points):
    """Frequency increment test (Feder, Kryazhimskiy and Plotkin 2014) on [(t, count, total), ...].

    Returns {"p": ..., "t": ..., "increments": n} or None if the series is too short to test.
    """
    kept = [(t, c / n) for t, c, n in sorted(points) if c >= MIN_COUNT and n - c >= MIN_COUNT]
    ys = []
    for (t0, v0), (t1, v1) in zip(kept, kept[1:]):
        ys.append((v1 - v0) / math.sqrt(2 * v0 * (1 - v0) * (t1 - t0)))
    if len(ys) < MIN_INCREMENTS:
        return None
    t, _df, p = t_test(ys)
    return {"p": p, "t": t, "increments": len(ys), "direction": "rising" if t > 0 else "falling"}


def _fit_all(d):
    variants = {}
    for s in d["series"]:
        for v, c in s["counts"].items():
            variants.setdefault(v, []).append((s["t"], c, s["total"]))
    tested = {}
    for v, pts in variants.items():
        res = fit_test(pts)
        if res:
            tested[v] = res
    if tested:
        names = sorted(tested)
        for v, q in zip(names, bh_adjust([tested[v]["p"] for v in names])):
            tested[v]["q"] = q
    return tested, len(variants)


def neutral_frequencies(T, N=NEUTRAL_N, mu=NEUTRAL_MU, seed=12345, burn_in=None):
    """A frequency file from random copying with innovation (Wright-Fisher, infinite variants)."""
    rng = random.Random(seed)
    burn = 2 * N if burn_in is None else burn_in
    pop, nxt, series = [0] * N, 1, []
    log1mu = math.log(1 - mu) if 0 < mu < 1 else None
    for gen in range(burn + T):
        pop = [pop[int(rng.random() * N)] for _ in range(N)]
        if log1mu is not None:
            i = int(math.log(1 - rng.random()) / log1mu)
            while i < N:
                pop[i] = nxt
                nxt += 1
                i += 1 + int(math.log(1 - rng.random()) / log1mu)
        if gen >= burn:
            series.append({"t": gen - burn, "total": N, "counts": {f"v{k}": c for k, c in sorted(Counter(pop).items())}})
    return {"format": "frequencies/0.1", "id": f"neutral-n{N}-mu{mu}-s{seed}",
            "description": f"Random copying with innovation: N={N}, mu={mu}, burn-in {burn} generations, seed {seed}.",
            "source": {"kind": "artificial", "licence": "CC0"}, "unit": "generation", "series": series}


def false_positive_rate(T, runs=NEUTRAL_RUNS, N=NEUTRAL_N, mu=NEUTRAL_MU, seed=12345):
    """Share of tested variants the test flags on neutral data with T time points."""
    flagged = tested = 0
    for k in range(runs):
        res, _n = _fit_all(neutral_frequencies(T, N=N, mu=mu, seed=seed + k))
        tested += len(res)
        flagged += sum(1 for x in res.values() if x["q"] < ALPHA)
    lo, hi = wilson(flagged, tested)
    return {"estimate": r(flagged / tested) if tested else None, "ci_low": r(lo), "ci_high": r(hi),
            "tested": tested, "runs": runs, "N": N, "mu": mu}


def selection(d, neutral_runs=NEUTRAL_RUNS):
    """Share of variants whose trajectories depart from drift, beside the neutral false-positive rate."""
    tested, total = _fit_all(d)
    k = sum(1 for x in tested.values() if x["q"] < ALPHA)
    n = len(tested)
    lo, hi = wilson(k, n)
    out = {"estimate": r(k / n) if n else None, "ci_low": r(lo), "ci_high": r(hi), "n": n, "unit": "variants",
           "test": "FIT, Benjamini-Hochberg q < 0.05", "variants_in_file": total, "variants_not_tested": total - n,
           "departing": [{"variant": v, "q": r(x["q"], 6), "direction": x["direction"]}
                         for v, x in sorted(tested.items(), key=lambda kv: kv[1]["q"]) if x["q"] < ALPHA][:50]}
    if neutral_runs:
        out["neutral_false_positive"] = false_positive_rate(len(d["series"]), runs=neutral_runs)
    return out


# ---------------------------------------------------------------- Price decomposition
def price(z, w, z_next):
    """Split the change in a population's mean trait into selection and transmission terms (Price 1970).

    z: trait value of each item; w: number of copies each item made;
    z_next: mean trait of each item's copies (ignored where w is 0).
    """
    n = len(z)
    if not (n == len(w) == len(z_next)) or n == 0:
        raise ValueError("z, w and z_next must be lists of the same, non-zero length")
    mw = sum(w) / n
    if mw == 0:
        raise ValueError("no item made any copies")
    mz = sum(z) / n
    cov = sum(wi * zi for wi, zi in zip(w, z)) / n - mw * mz
    sel = cov / mw
    trans = sum(wi * (zn - zi) for wi, zi, zn in zip(w, z, z_next) if wi) / n / mw
    denom = abs(sel) + abs(trans)
    return {"selection": r(sel, 6), "transmission": r(trans, 6), "change": r(sel + trans, 6),
            "selection_share": r(abs(sel) / denom) if denom else None}
