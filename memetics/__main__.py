"""Command line: python3 -m memetics <command> ... (see docs/MEASURES.md)."""

import argparse
import json
import sys

from . import __version__
from .io import FREQUENCIES, LINEAGE, load, sha256
from .measures import attraction, fidelity, nearest_earlier, recovery, spread, strip
from .selection import neutral_frequencies, selection

LINEAGE_MEASURES = ("fidelity", "attraction", "spread", "recovery")


def _dump(obj, out=None):
    text = json.dumps(obj, indent=2, ensure_ascii=False) + "\n"
    if out:
        open(out, "w", encoding="utf-8").write(text)
    else:
        sys.stdout.write(text)


def cmd_check(a):
    bad = 0
    for path in a.files:
        try:
            d = load(path)
            kind = "items" if d["format"] == LINEAGE else "time points"
            n = len(d["items"]) if d["format"] == LINEAGE else len(d["series"])
            print(f"{path}: ok ({d['format']}, {n} {kind})")
        except (ValueError, OSError) as e:
            bad += 1
            print(f"ERROR {e}")
    return 1 if bad else 0


def cmd_measure(a):
    d = load(a.file)
    wanted = [m.strip() for m in a.measures.split(",")] if a.measures else None
    out = {"library": __version__, "file": a.file, "sha256": sha256(a.file), "id": d["id"], "measures": {}, "skipped": {}}
    if d["format"] == FREQUENCIES:
        for m in wanted or ["selection"]:
            if m != "selection":
                out["skipped"][m] = "frequency files support only selection"
                continue
            out["measures"]["selection"] = selection(d, neutral_runs=a.neutral_runs)
    else:
        for m in wanted or LINEAGE_MEASURES:
            try:
                if m == "fidelity":
                    out["measures"][m] = fidelity(d)
                elif m == "attraction":
                    out["measures"][m] = attraction(d)
                elif m == "spread":
                    out["measures"][m] = spread(d)
                elif m == "recovery":
                    out["measures"][m] = recovery(d, nearest_earlier(d), method="nearest-earlier")
                else:
                    out["skipped"][m] = "unknown measure"
            except ValueError as e:
                out["skipped"][m] = str(e)
    if not out["skipped"]:
        del out["skipped"]
    _dump(out, a.out)
    return 0


def cmd_recover(a):
    d = load(a.file)
    if a.method != "nearest-earlier":
        print("only the nearest-earlier baseline is built in; other methods write their own parents file")
        return 2
    _dump({"format": "parents/0.1", "lineage": d["id"], "method": a.method, "library": __version__,
           "parents": nearest_earlier(d)}, a.out)
    return 0


def cmd_score(a):
    d = load(a.file)
    p = json.load(open(a.parents, encoding="utf-8"))
    parents = p.get("parents", p)
    if a.mapping:
        m = json.load(open(a.mapping, encoding="utf-8"))
        parents = {m[k]: (m[v] if v is not None else None) for k, v in parents.items()}
    _dump({"library": __version__, "file": a.file, "sha256": sha256(a.file), "id": d["id"],
           "measures": {"recovery": recovery(d, parents, method=p.get("method"))}}, a.out)
    return 0


def cmd_strip(a):
    d = load(a.file)
    if d["format"] != LINEAGE:
        print("strip works on lineage files")
        return 2
    s, m = strip(d, seed=a.seed)
    _dump(s, a.out)
    _dump(m, a.mapping)
    return 0


def cmd_neutral(a):
    _dump(neutral_frequencies(a.T, N=a.N, mu=a.mu, seed=a.seed), a.out)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python3 -m memetics", description=f"memetics {__version__}: shared measures")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("check", help="check lineage and frequency files")
    s.add_argument("files", nargs="+")
    s.set_defaults(fn=cmd_check)
    s = sub.add_parser("measure", help="compute measures on a file")
    s.add_argument("file")
    s.add_argument("--measures", help="comma-separated: fidelity,attraction,spread,recovery or selection")
    s.add_argument("--neutral-runs", type=int, default=200, help="neutral simulations for the selection false-positive rate")
    s.add_argument("--out")
    s.set_defaults(fn=cmd_measure)
    s = sub.add_parser("recover", help="rebuild the copying tree with a built-in method")
    s.add_argument("file")
    s.add_argument("--method", default="nearest-earlier")
    s.add_argument("--out")
    s.set_defaults(fn=cmd_recover)
    s = sub.add_parser("score", help="score a parents file against the true tree")
    s.add_argument("file")
    s.add_argument("parents")
    s.add_argument("--mapping", help="the mapping written by strip, if the parents use stripped ids")
    s.add_argument("--out")
    s.set_defaults(fn=cmd_score)
    s = sub.add_parser("strip", help="remove events and rename items for a blind reconstruction")
    s.add_argument("file")
    s.add_argument("--out", required=True)
    s.add_argument("--mapping", required=True)
    s.add_argument("--seed", type=int, default=None, help="only for tests: a fixed seed makes the renaming reproducible")
    s.set_defaults(fn=cmd_strip)
    s = sub.add_parser("neutral", help="simulate a neutral frequency file")
    s.add_argument("--T", type=int, default=20)
    s.add_argument("--N", type=int, default=200)
    s.add_argument("--mu", type=float, default=0.01)
    s.add_argument("--seed", type=int, default=12345)
    s.add_argument("--out")
    s.set_defaults(fn=cmd_neutral)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
