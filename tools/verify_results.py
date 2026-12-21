"""Re-execution check: recompute a ledger result's measures from its published data.

    python3 tools/verify_results.py [content/results/<id>.json ...]   # default: every result

For each result, the script finds every data file (in the repository, or by downloading its
URL), checks its SHA-256, reruns the shared measures on the lineage or frequency file, and
compares every estimate and interval with the result's numbers. With more than one lineage or
frequency file, each measure names its file in `file`. Lineage recovery is rerun only for the
built-in nearest-earlier method; other methods are checked by a reviewer by hand.
"""
import json
import os
import sys
import tempfile
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ledger  # noqa: E402
import wiki  # noqa: E402
from memetics import io as mio  # noqa: E402
from memetics import measures as mm  # noqa: E402
from memetics import selection as ms  # noqa: E402

TOL = 1e-4
MAX_DOWNLOAD = 200 * 1024 * 1024


def fetch(f, local, tmp):
    name = f["url"].rsplit("/", 1)[-1]
    if name in local:
        return local[name]
    path = os.path.join(tmp, name)
    req = urllib.request.Request(f["url"], headers={"User-Agent": "memeticswiki-verify"})
    with urllib.request.urlopen(req, timeout=60) as r, open(path, "wb") as out:
        n = 0
        for chunk in iter(lambda: r.read(1 << 16), b""):
            n += len(chunk)
            if n > MAX_DOWNLOAD:
                raise ValueError("data file is larger than 200 MB: verify by hand")
            out.write(chunk)
    return path


def recompute(name, m, d):
    if name == "fidelity":
        return mm.fidelity(d)
    if name == "attraction":
        return mm.attraction(d)
    if name == "spread":
        return mm.spread(d)
    if name == "selection":
        return ms.selection(d, neutral_runs=0)
    if name == "recovery" and m.get("method") == "nearest-earlier":
        return mm.recovery(d, mm.nearest_earlier(d), method="nearest-earlier")
    return None


def verify(r, local, tmp):
    """Return (problems, notes)."""
    problems, notes = [], []
    loaded = {}
    for f in r.get("data") or []:
        try:
            path = fetch(f, local, tmp)
        except Exception as e:
            problems.append(f"could not get {f['url']}: {e}")
            continue
        if ledger.sha256(path) != f["sha256"]:
            problems.append(f"{f['url']}: SHA-256 does not match")
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                fmt = str(json.load(fh).get("format", ""))
        except (ValueError, UnicodeDecodeError, AttributeError):
            continue  # not a lineage or frequency file (code, materials and so on)
        if fmt.startswith(("lineage/", "frequencies/")):
            try:
                loaded[f["url"]] = mio.load(path)
            except ValueError as e:
                problems.append(str(e))
    if problems:
        return problems, notes
    if not loaded:
        return ["data holds no lineage or frequency file to rerun the measures on"], notes
    for name, m in (r.get("measures") or {}).items():
        if name not in ledger.MEASURE_NAMES:
            problems.append(f"{name}: not a measure in docs/MEASURES.md")
            continue
        src = m.get("file")
        if src is None and len(loaded) == 1:
            src = next(iter(loaded))
        if src not in loaded:
            problems.append(f"{name}: with more than one lineage or frequency file in data, the measure must name its file")
            continue
        try:
            got = recompute(name, m, loaded[src])
        except ValueError as e:
            problems.append(f"{name}: {e}")
            continue
        if got is None:
            notes.append(f"{name}: method {m.get('method')!r} is not rerun automatically; the reviewer scores it with memetics score")
            continue
        for k in ("estimate", "ci_low", "ci_high", "n"):
            a, b = m.get(k), got.get(k)
            if a is None and b is None:
                continue
            if a is None or b is None or abs(a - b) > TOL:
                problems.append(f"{name}.{k}: the result says {a}, the data give {b}")
    return problems, notes


def main():
    L = ledger.load()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ids = [os.path.basename(a)[:-5] for a in args] if args else sorted(L["results"])
    local = ledger.data_files()
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for rid in ids:
            r = L["results"].get(rid)
            if not r or "_error" in r:
                continue
            problems, notes = verify(r, local, tmp)
            print(f"{rid}: {'ok' if not problems else 'FAILED'}")
            for p in problems:
                print(f"  ERROR {p}")
            for n in notes:
                print(f"  note  {n}")
            bad += bool(problems)
    print(f"{len(ids)} results checked, {bad} failed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
