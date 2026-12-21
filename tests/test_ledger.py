"""Tests for the results ledger rules (docs/RESULTS.md) and for blinding in lineage recovery.

    python3 -m unittest discover -s tests
"""

import copy
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import ledger  # noqa: E402
from memetics import io, measures  # noqa: E402

SETS = os.path.join(ROOT, "data", "testsets")
SHA = {k: k * 64 for k in "abcdef"}


def result(rid, operator, est, lo, hi, family="anthropic", data="a", replicates=None, date="2026-12-13", reviewed=True):
    r = {"id": rid, "operator": operator, "main": "fidelity", "date": date,
         "models": [{"id": "m", "family": family, "role": "copier"}],
         "data": [{"url": f"https://example.org/{data}.json", "sha256": SHA[data]}],
         "measures": {"fidelity": {"estimate": est, "ci_low": lo, "ci_high": hi, "n": 10, "unit": "chains"}},
         "review": {"status": "reviewed" if reviewed else "pending"}}
    if replicates:
        r["replicates"] = {"result": replicates, "outcome": "consistent"}  # statuses recompute it
    return r


def ledger_of(*results):
    ops = {o: {"responsible": o.upper()} for o in ("orig", "ann", "bob", "cat", "dan")}
    return {"results": {r["id"]: r for r in results}, "operators": ops}


ORIG = result("o", "orig", 0.9, 0.85, 0.95)
GOOD = (0.91, 0.86, 0.96)   # overlaps the original
BAD = (0.5, 0.4, 0.6)       # does not


class Status(unittest.TestCase):
    def status(self, *reps):
        return ledger.statuses(ledger_of(ORIG, *reps))["o"]

    def test_reported_and_replicated(self):
        self.assertEqual(self.status()["status"], "reported")
        self.assertEqual(self.status(result("r1", "ann", *GOOD, replicates="o"))["status"], "replicated")

    def test_same_family_and_data_is_not_established(self):
        s = self.status(result("r1", "ann", *GOOD, replicates="o"), result("r2", "bob", *GOOD, replicates="o"))
        self.assertEqual(s["status"], "replicated")

    def test_second_family_establishes(self):
        s = self.status(result("r1", "ann", *GOOD, replicates="o"),
                        result("r2", "bob", *GOOD, family="openai", replicates="o"))
        self.assertEqual(s["status"], "established")

    def test_new_dataset_must_share_no_file(self):
        r1 = result("r1", "ann", *GOOD, replicates="o")
        r2 = result("r2", "bob", *GOOD, replicates="o")
        r2["data"].append({"url": "https://example.org/b.json", "sha256": SHA["b"]})  # original's file plus one
        self.assertEqual(self.status(r1, r2)["status"], "replicated")
        r3 = result("r3", "bob", *GOOD, data="c", replicates="o")
        self.assertEqual(self.status(r1, r3)["status"], "established")

    def test_one_replication_per_person(self):
        first = result("r1", "ann", *BAD, replicates="o", date="2026-12-14")
        again = result("r2", "ann", *GOOD, family="openai", replicates="o", date="2026-12-15")
        bob = result("r3", "bob", *GOOD, family="openai", replicates="o", date="2026-12-16")
        s = self.status(first, again, bob)
        self.assertEqual((s["consistent"], s["inconsistent"], s["status"]), (1, 1, "contested"))

    def test_own_operator_never_counts(self):
        s = self.status(result("r1", "orig", *GOOD, family="openai", replicates="o"))
        self.assertEqual(s["status"], "reported")

    def test_analyst_model_is_not_a_family(self):
        r2 = result("r2", "bob", *GOOD, replicates="o")
        r2["models"].append({"id": "x", "family": "openai", "role": "analyst"})
        self.assertEqual(self.status(result("r1", "ann", *GOOD, replicates="o"), r2)["status"], "replicated")

    def test_replication_of_unpublished_original_is_hidden(self):
        orig = copy.deepcopy(ORIG)
        orig["review"] = {"status": "pending"}
        pub = ledger.published(ledger_of(orig, result("r1", "ann", *GOOD, replicates="o")))
        self.assertEqual(pub, {})


class Checks(unittest.TestCase):
    def test_family_must_be_listed_in_lower_case(self):
        L = ledger.load()
        r = result("zz-family", "madru", *GOOD)
        r["models"][0]["family"] = "Anthropic"
        r["_file"] = "content/results/zz-family.json"
        L["results"]["zz-family"] = r
        errs, _ = ledger.check(L).get(r["_file"], ([], []))
        self.assertTrue(any("family must be one of" in e for e in errs), errs)

    def test_measure_names_are_fixed(self):
        L = ledger.load()
        r = result("zz-names", "madru", *GOOD)
        r["measures"]["fidelity_v2"] = r["measures"].pop("fidelity")
        r["_file"] = "content/results/zz-names.json"
        L["results"]["zz-names"] = r
        errs, _ = ledger.check(L).get(r["_file"], ([], []))
        self.assertTrue(any("measures must be named" in e for e in errs), errs)


class Blinding(unittest.TestCase):
    def test_strip_reveals_nothing(self):
        d = io.load(os.path.join(SETS, "copy-perfect.lineage.json"))
        a, map_a = measures.strip(d)
        b, map_b = measures.strip(d)
        self.assertNotEqual(map_a, map_b)                     # the renaming is not reproducible
        self.assertNotIn(d["id"], a["id"] + a["description"])  # the original file is not named
        self.assertNotIn("dataset", a["source"])
        # the order of items says nothing about their parents: nearest-earlier does no better than on the original
        truth = {e["child"]: e["parent"] for e in d["events"]}
        order = [map_a[it["id"]] for it in a["items"]]
        hits = sum(truth.get(order[k]) == order[k - 1] for k in range(1, len(order)))
        self.assertLess(hits / len(truth), 0.5)

    def test_fixed_seed_is_reproducible(self):
        d = io.load(os.path.join(SETS, "copy-perfect.lineage.json"))
        self.assertEqual(measures.strip(d, seed=1)[1], measures.strip(d, seed=1)[1])


class Attraction(unittest.TestCase):
    def lineage(self, versions, broken=()):
        items, events = [], []
        for v, text in versions.items():
            items.append({"id": v, "t": 0, "group": "g", "content": text})
            if v in broken:
                continue
            prev = v
            for g in (1, 2):
                iid = f"{v}-c1-g{g}"
                items.append({"id": iid, "t": g, "group": "g", "content": text, "meta": {"chain": "c1"}})
                events.append({"child": iid, "parent": prev, "t": g})
                prev = iid
        return {"format": "lineage/0.1", "id": "t", "source": {"kind": "artificial", "licence": "CC0"},
                "truth": "complete", "items": items, "events": events}

    def test_a_version_with_no_copies_is_left_out(self):
        texts = {"v1": "the cat sat on the mat today", "v2": "a dog ran in the park at noon",
                 "v3": "rain fell over the quiet town"}
        self.assertEqual(measures.attraction(self.lineage(texts))["estimate"], 0.0)
        self.assertEqual(measures.attraction(self.lineage(texts, broken=("v3",)))["estimate"], 0.0)

    def test_chain_names_reused_across_versions(self):
        d = self.lineage({"v1": "one two three four", "v2": "five six seven eight"})
        L = io.Lineage(d)
        self.assertNotEqual(L.unit("v1-c1-g2"), L.unit("v2-c1-g2"))


if __name__ == "__main__":
    unittest.main()
