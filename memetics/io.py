"""Loading and checking lineage and frequency files (docs/LINEAGE.md)."""

import hashlib
import json
import re

LINEAGE = "lineage/0.1"
FREQUENCIES = "frequencies/0.1"
ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path):
    """Read a lineage or frequency file and check it. Raises ValueError listing every problem."""
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    fmt = d.get("format") if isinstance(d, dict) else None
    if fmt == LINEAGE:
        errors = check_lineage(d)
    elif fmt == FREQUENCIES:
        errors = check_frequencies(d)
    else:
        errors = [f"unknown format {fmt!r}: expected {LINEAGE} or {FREQUENCIES}"]
    if errors:
        raise ValueError(f"{path}: " + "; ".join(errors))
    return d


def _source(d, E):
    s = d.get("source")
    if not isinstance(s, dict):
        E("source must be an object")
        return
    if s.get("kind") not in ("artificial", "observational", "human"):
        E("source.kind must be artificial, observational or human")
    if not s.get("licence"):
        E("source.licence is required")


def check_lineage(d):
    errors = []
    E = errors.append
    if d.get("format") != LINEAGE:
        E(f"format must be {LINEAGE}")
    if not isinstance(d.get("id"), str) or not ID.match(d.get("id", "")):
        E("id must be lowercase letters, digits and hyphens")
    _source(d, E)
    if d.get("truth") not in ("complete", "partial", "none"):
        E("truth must be complete, partial or none")
    items = d.get("items")
    if not isinstance(items, list) or not items:
        E("items must be a non-empty list")
        return errors
    seen = {}
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            E(f"items[{i}] is not an object")
            continue
        iid = it.get("id")
        if not isinstance(iid, str) or not iid:
            E(f"items[{i}] has no id")
            continue
        if iid in seen:
            E(f"item id {iid!r} is used twice")
        if not isinstance(it.get("t"), (int, float)) or isinstance(it.get("t"), bool):
            E(f"item {iid!r}: t must be a number")
        if not isinstance(it.get("content"), str):
            E(f"item {iid!r}: content must be text")
        if "exposures" in it and (not isinstance(it["exposures"], int) or it["exposures"] < 0):
            E(f"item {iid!r}: exposures must be a whole number")
        if it.get("group") is not None and not isinstance(it["group"], str):
            E(f"item {iid!r}: group must be text")
        if it.get("meta") is not None and not isinstance(it["meta"], dict):
            E(f"item {iid!r}: meta must be an object")
        seen[iid] = it
    events = d.get("events", [])
    if not isinstance(events, list):
        E("events must be a list")
        return errors
    if d.get("truth") == "none" and events:
        E("a file with truth none has no events")
    parents = {}
    for k, ev in enumerate(events):
        if not isinstance(ev, dict) or not isinstance(ev.get("child"), str) or not isinstance(ev.get("parent"), str):
            E(f"events[{k}] must be an object with child and parent ids")
            continue
        c, p = ev.get("child"), ev.get("parent")
        if c not in seen or p not in seen:
            E(f"events[{k}] refers to an item not in the file")
            continue
        if c in parents:
            E(f"item {c!r} has more than one parent (version 0.1 allows one)")
        parents[c] = p
        if isinstance(seen[c].get("t"), (int, float)) and isinstance(seen[p].get("t"), (int, float)):
            if not seen[p]["t"] < seen[c]["t"]:
                E(f"events[{k}]: the parent {p!r} is not earlier than the child {c!r}")
    # cycles cannot happen when every parent is strictly earlier
    return errors


def check_frequencies(d):
    errors = []
    E = errors.append
    if d.get("format") != FREQUENCIES:
        E(f"format must be {FREQUENCIES}")
    if not isinstance(d.get("id"), str) or not ID.match(d.get("id", "")):
        E("id must be lowercase letters, digits and hyphens")
    _source(d, E)
    series = d.get("series")
    if not isinstance(series, list) or len(series) < 2:
        E("series must list at least two time points")
        return errors
    last = None
    for k, s in enumerate(series):
        if not isinstance(s, dict):
            E(f"series[{k}] must be an object")
            continue
        t, total, counts = s.get("t"), s.get("total"), s.get("counts")
        if not isinstance(t, (int, float)):
            E(f"series[{k}]: t must be a number")
        elif last is not None and t <= last:
            E(f"series[{k}]: t must increase")
        else:
            last = t
        if not isinstance(total, int) or total <= 0:
            E(f"series[{k}]: total must be a positive whole number")
        if not isinstance(counts, dict):
            E(f"series[{k}]: counts must be an object")
            continue
        for v, c in counts.items():
            if not isinstance(c, int) or c < 0:
                E(f"series[{k}]: the count for {v!r} must be a whole number")
            elif isinstance(total, int) and c > total:
                E(f"series[{k}]: the count for {v!r} is larger than total")
        if isinstance(total, int) and all(isinstance(c, int) for c in counts.values()) and sum(counts.values()) > total:
            E(f"series[{k}]: the counts add up to more than total")
    return errors


class Lineage:
    """Indexes over a checked lineage file."""

    def __init__(self, d):
        self.d = d
        self.items = {it["id"]: it for it in d["items"]}
        self.parent = {ev["child"]: ev["parent"] for ev in d.get("events", [])}
        self.children = {}
        for c, p in self.parent.items():
            self.children.setdefault(p, []).append(c)
        self._root = {}

    def root(self, iid):
        if iid in self._root:
            return self._root[iid]
        path = [iid]
        while path[-1] in self.parent:
            path.append(self.parent[path[-1]])
        for x in path:
            self._root[x] = path[-1]
        return path[-1]

    def group(self, iid):
        g = self.items[iid].get("group")
        return g if g is not None else ""

    def unit(self, iid):
        """The independent unit an item belongs to: its chain if named, else its root."""
        meta = self.items[iid].get("meta") or {}
        chain = meta.get("chain")
        return f"{self.root(iid)}|{chain}" if chain else self.root(iid)
