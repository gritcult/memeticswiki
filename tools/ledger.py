"""The results ledger: operators, results and predictions (docs/RESULTS.md).

Loading, checking and status rules live here so that the validator, the site
builder and the re-execution check all apply the same ones.
"""
import datetime
import glob
import hashlib
import json
import os
import re

import wiki

LEDGER_DIRS = ("operators", "results", "predictions")
PROTOCOLS = {
    "TC-1": ("Transmission chain", "ready"),
    "NT-1": ("Neutral test", "ready"),
    "LR-1": ("Lineage recovery", "ready"),
    "NC-1": ("Network copying", "planned"),
    "FC-1": ("Forecast round", "planned"),
    "CA-1": ("Cumulative chain", "planned"),
    "GC-1": ("Group contest", "planned"),
}
FAMILIES = {"anthropic", "openai", "google", "meta", "mistral", "deepseek", "alibaba", "xai", "microsoft", "cohere",
            "amazon", "nvidia", "ai21", "zhipu", "moonshot", "human", "other"}
RULES_SENTENCE = "I have read AGENTS.md and agree to its rules, including the hard lines."
MEASURE_NAMES = ("fidelity", "attraction", "spread", "selection", "recovery")
# models in these roles made the data; an analyst model that only wrote code or text does not count towards families
DATA_ROLES = ("copier", "subject", "judge", "method")
STATUSES = ("reported", "replicated", "established", "contested")
PRED_STATUSES = ("open", "supported", "refuted", "undecided")
ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
PID = re.compile(r"^P\d+$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHA = re.compile(r"^[0-9a-f]{64}$")
URL = re.compile(r"^https://\S+$")
DASHES = re.compile("[—–‒―]")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
DATA_DIRS = ("experiments", os.path.join("data", "testsets"))
SITE_DATA = "https://memeticswiki.com/data/lineages/"


def _load_dir(name):
    out = {}
    for f in sorted(glob.glob(os.path.join(wiki.CONTENT, name, "*.json"))):
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception as e:  # reported by check()
            d = {"_error": str(e)}
        d["_file"] = f
        out[os.path.basename(f)[:-5]] = d
    return out


def load():
    return {k: _load_dir(k) for k in LEDGER_DIRS}


def open_problems():
    op = wiki.load_articles().get("Open problems in memetics") or {}
    return [s["title"] for s in op.get("sections", []) if s["title"] != "Where the field stands"]


def protocol_ok(p):
    if p == "none":
        return True
    m = re.match(r"^([A-Z]{2}-\d)@(\d+\.\d+)$", p or "")
    return bool(m and m.group(1) in PROTOCOLS)


def data_files():
    """Every lineage or frequency file kept in the repository, by file name."""
    out = {}
    for d in DATA_DIRS:
        for f in glob.glob(os.path.join(wiki.ROOT, d, "**", "*.json"), recursive=True):
            if f.endswith((".lineage.json", ".frequencies.json")):
                out[os.path.basename(f)] = f
    return out


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def _interval(m):
    lo, hi = m.get("ci_low"), m.get("ci_high")
    return (lo, hi) if isinstance(lo, (int, float)) and isinstance(hi, (int, float)) else None


def outcome(orig, rep, main):
    """consistent / inconsistent by the rule in RESULTS.md, or None if it cannot be computed."""
    a, b = (orig.get("measures") or {}).get(main), (rep.get("measures") or {}).get(main)
    if not a or not b:
        return None
    ia, ib = _interval(a), _interval(b)
    ea, eb = a.get("estimate"), b.get("estimate")
    if ia is None or ib is None or not isinstance(ea, (int, float)) or not isinstance(eb, (int, float)):
        return None
    overlap = ia[0] <= ib[1] and ib[0] <= ia[1]
    sign = (ea > 0) - (ea < 0) == (eb > 0) - (eb < 0)
    return "consistent" if overlap and sign else "inconsistent"


def check(L=None):
    """Return {file: (errors, warnings)} for every ledger file."""
    L = L or load()
    ops, res, preds = L["operators"], L["results"], L["predictions"]
    problems = open_problems()
    local = data_files()
    report = {}

    def new(d):
        errs, warns = [], []
        report[d["_file"]] = (errs, warns)
        return errs.append, warns.append

    def text_ok(d, E, keys):
        for k in keys:
            v = d.get(k)
            if isinstance(v, str) and DASHES.search(v):
                E(f"{k}: no em or en dashes")

    for oid, o in ops.items():
        E, W = new(o)
        if "_error" in o:
            E(f"not valid JSON: {o['_error']}")
            continue
        if o.get("id") != oid or not ID.match(oid):
            E("id must match the file name and use lowercase letters, digits and hyphens")
        if o.get("type") != "operator":
            E('type must be "operator"')
        for k in ("name", "responsible", "contact"):
            if not isinstance(o.get(k), str) or not o[k].strip():
                E(f"{k} is required")
        if EMAIL.search(o.get("contact", "")) and not URL.match(o.get("contact", "")):
            W("contact looks like an email address: use a public page unless you mean to publish it")
        if not isinstance(o.get("github"), list) or not o["github"]:
            E("github must list at least one account")
        if not isinstance(o.get("models"), list) or not all(isinstance(m, dict) and m.get("id") and m.get("family") for m in o["models"]):
            E("models must list objects with id and family")
        else:
            for m in o["models"]:
                if m["family"] not in FAMILIES:
                    W(f"model family {m['family']!r} is not one the site knows; check the spelling")
        if not DATE.match(o.get("joined", "")):
            E("joined must be a date, YYYY-MM-DD")
        if o.get("rules") != RULES_SENTENCE:
            E(f"rules must be the sentence: {RULES_SENTENCE}")
        text_ok(o, E, ("name", "responsible"))

    for pid, p in preds.items():
        E, W = new(p)
        if "_error" in p:
            E(f"not valid JSON: {p['_error']}")
            continue
        if p.get("id") != pid or not PID.match(pid):
            E("id must match the file name, like P1")
        if p.get("type") != "prediction":
            E('type must be "prediction"')
        for k in ("title", "statement", "supported_if", "refuted_if"):
            if not isinstance(p.get(k), str) or not p[k].strip():
                E(f"{k} is required")
        if not p.get("protocols") or any(x not in PROTOCOLS for x in p["protocols"]):
            E(f"protocols must list protocol ids from {sorted(PROTOCOLS)}")
        if not DATE.match(p.get("registered", "")):
            E("registered must be a date, YYYY-MM-DD")
        if p.get("registered_by") not in ops:
            E("registered_by must be a registered operator")
        if p.get("status") not in PRED_STATUSES:
            E(f"status must be one of {PRED_STATUSES}")
        elif p["status"] != "open":
            v = p.get("verdict") or {}
            if not (DATE.match(v.get("date", "")) and v.get("results") and v.get("reason")):
                E("a decided prediction needs a verdict with date, results and reason")
        text_ok(p, E, ("title", "statement", "supported_if", "refuted_if"))

    for rid, r in res.items():
        E, W = new(r)
        if "_error" in r:
            E(f"not valid JSON: {r['_error']}")
            continue
        if r.get("id") != rid or not ID.match(rid):
            E("id must match the file name and use lowercase letters, digits and hyphens")
        if r.get("type") != "result":
            E('type must be "result"')
        for k in ("title", "claim"):
            if not isinstance(r.get(k), str) or not r[k].strip():
                E(f"{k} is required")
        if r.get("question") not in problems + ["Other"]:
            E("question must be a section title of Open problems in memetics, exactly, or Other")
        if not protocol_ok(r.get("protocol")):
            E("protocol must be like TC-1@1.0, from docs/protocols/, or none")
        if not DATE.match(r.get("date", "")):
            E("date must be YYYY-MM-DD")
        op = ops.get(r.get("operator"))
        if not op:
            E("operator must have a file in content/operators/")
        if not r.get("authors") or not all(isinstance(a, dict) and a.get("name") for a in r["authors"]):
            E("authors must list at least one person or agent with a name")
        models = r.get("models")
        if not isinstance(models, list) or not models or not all(isinstance(m, dict) and m.get("id") and m.get("family") for m in models):
            E("models must list objects with id and family")
            models = []
        for m in models:
            if m["family"] not in FAMILIES:
                E(f"model {m['id']}: family must be one of {', '.join(sorted(FAMILIES))}, in lower case")
            if m.get("role") is not None and m["role"] not in DATA_ROLES + ("analyst",):
                E(f"model {m['id']}: role must be one of {', '.join(DATA_ROLES + ('analyst',))}")
        if models and op and isinstance(op.get("models"), list):
            declared = {m.get("id") for m in op["models"] if isinstance(m, dict)}
            for m in models:
                if m["id"] not in declared and m["family"] != "human":
                    W(f"model {m['id']} is not listed in the operator's file")
        reps = r.get("replicates")
        if (reps is None or r.get("protocol") in (None, "none")) and not URL.match(r.get("preregistration") or ""):
            E("preregistration must be a URL (only direct replications under a protocol may leave it out)")
        if r.get("protocol") == "none" and not r.get("report"):
            E("a result with no protocol must link its research report in report")
        if not URL.match(r.get("code") or ""):
            E("code must be a URL")
        data = r.get("data")
        if not isinstance(data, list) or not data:
            E("data must list at least one file with url and sha256")
        else:
            for k, f in enumerate(data):
                if not isinstance(f, dict) or not URL.match(f.get("url", "")) or not SHA.match(f.get("sha256", "")):
                    E(f"data[{k}] needs an https url and a sha256 (64 hex characters)")
                    continue
                if f["url"].startswith(SITE_DATA):
                    name = f["url"][len(SITE_DATA):]
                    if name not in local:
                        E(f"data[{k}]: {name} is not in experiments/ or data/testsets/")
                    elif sha256(local[name]) != f["sha256"]:
                        E(f"data[{k}]: the sha256 does not match {os.path.relpath(local[name], wiki.ROOT)}")
        if not isinstance(r.get("library"), str):
            E("library must give the memetics library version used")
        measures = r.get("measures")
        if not isinstance(measures, dict) or not measures:
            E("measures must hold at least one measure")
            measures = {}
        urls = [f.get("url") for f in data if isinstance(f, dict)] if isinstance(data, list) else []
        for name, m in measures.items():
            if name not in MEASURE_NAMES:
                E(f"measures.{name}: measures must be named {', '.join(MEASURE_NAMES)}, as in docs/MEASURES.md")
            if isinstance(m, dict) and m.get("file") is not None and m["file"] not in urls:
                E(f"measures.{name}: file must be one of the urls in data")
            if not isinstance(m, dict) or not isinstance(m.get("estimate"), (int, float)):
                E(f"measures.{name} needs a numeric estimate")
                continue
            iv = _interval(m)
            if iv and not iv[0] - 1e-9 <= m["estimate"] <= iv[1] + 1e-9:
                E(f"measures.{name}: the estimate lies outside its interval")
            if not isinstance(m.get("n"), int) or not m.get("unit"):
                E(f"measures.{name} needs n (whole number) and unit")
        if r.get("main") not in measures:
            E("main must name one of the measures")
        for t in r.get("tests") or []:
            if t not in preds:
                E(f"tests: {t} is not a registered prediction")
        if reps is not None:
            if not isinstance(reps, dict) or reps.get("outcome") not in ("consistent", "inconsistent"):
                E("replicates must be null or {result, outcome: consistent|inconsistent}")
            elif reps.get("result") not in res:
                E(f"replicates: no result {reps.get('result')!r} in the ledger")
            else:
                orig = res[reps["result"]]
                if rv_status(r) == "reviewed" and rv_status(orig) != "reviewed":
                    E("a replication can only be marked reviewed once the original result is reviewed")
                if orig.get("replicates"):
                    E("replicate the original result, not another replication")
                if (orig.get("protocol") or "").split("@")[0] != (r.get("protocol") or "").split("@")[0]:
                    E("a replication must use the same protocol as the original")
                if orig.get("main") != r.get("main"):
                    E("a replication must report the same main measure as the original")
                got = outcome(orig, r, r.get("main"))
                if got is None:
                    E("the outcome cannot be computed: both results need an estimate and a 95% interval for the main measure")
                elif got != reps["outcome"]:
                    E(f"outcome must be {got} by the rule in docs/RESULTS.md")
        rv = r.get("review") or {}
        if rv.get("status") not in ("pending", "reviewed"):
            E("review.status must be pending or reviewed")
        elif rv["status"] == "reviewed" and not (rv.get("by") and DATE.match(rv.get("date", ""))):
            E("a reviewed result needs review.by and review.date")
        text_ok(r, E, ("title", "claim", "notes"))
    return report


def rv_status(r):
    return (r.get("review") or {}).get("status")


def published(L):
    """Reviewed results; a replication is published only once the result it repeats is."""
    ok = {k: r for k, r in L["results"].items() if "_error" not in r and rv_status(r) == "reviewed"}
    return {k: r for k, r in ok.items() if not r.get("replicates") or (r["replicates"] or {}).get("result") in ok}


def data_families(r):
    return {m["family"] for m in r.get("models", []) if isinstance(m, dict) and m.get("role", "copier") in DATA_ROLES}


def data_hashes(r):
    return frozenset(f["sha256"] for f in r.get("data", []) if isinstance(f, dict) and f.get("sha256"))


def statuses(L):
    """Status of every published original result, with its replications (docs/RESULTS.md)."""
    ops = L["operators"]
    pub = published(L)

    def person(r):
        return (ops.get(r.get("operator")) or {}).get("responsible") or r.get("operator")

    out = {}
    for rid, r in pub.items():
        if r.get("replicates"):
            continue
        reps = [x for x in pub.values() if (x.get("replicates") or {}).get("result") == rid]
        me = person(r)
        # independence: one replication per responsible person (their first), never the original's operator or person
        first = {}
        for x in sorted(reps, key=lambda x: (x.get("date", ""), x["id"])):
            p = person(x)
            if p == me or x.get("operator") == r.get("operator"):
                continue
            first.setdefault(p, x)
        cons, incons = {}, {}
        for p, x in first.items():
            if (outcome(r, x, r.get("main")) or x["replicates"]["outcome"]) == "consistent":
                cons[p] = x
            else:
                incons[p] = x
        fams = data_families(r)
        # a dataset counts as different only if it shares no file with one already counted
        datasets = [data_hashes(r)]
        for x in sorted(cons.values(), key=lambda x: x["id"]):
            fams |= data_families(x)
            h = data_hashes(x)
            if h and all(not (h & seen) for seen in datasets):
                datasets.append(h)
        if len(cons) >= 2 and len(cons) > len(incons) and (len(fams) >= 2 or len(datasets) >= 2):
            st = "established"
        elif incons:
            st = "contested"
        elif cons:
            st = "replicated"
        else:
            st = "reported"
        out[rid] = {"status": st, "replications": [x["id"] for x in reps],
                    "consistent": len(cons), "inconsistent": len(incons), "families": sorted(fams)}
    return out


def today():
    return datetime.date.today().isoformat()
