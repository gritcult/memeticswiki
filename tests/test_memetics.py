"""Tests for the memetics library: known answers on the public test sets, and the statistics.

    python3 -m unittest discover -s tests
"""

import hashlib
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import memetics  # noqa: E402
from memetics import io, measures, selection, stats  # noqa: E402

SETS = os.path.join(ROOT, "data", "testsets")


def field(result, dotted):
    m, k = dotted.split(".")
    return result[m][k]


class KnownAnswers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.answers = json.load(open(os.path.join(SETS, "answers.json")))
        cls.results = {}
        for name in cls.answers:
            if name == "about":
                continue
            d = io.load(os.path.join(SETS, name))
            if d["format"] == io.FREQUENCIES:
                cls.results[name] = {"selection": selection.selection(d, neutral_runs=0)}
            else:
                r = {}
                for m in ("fidelity", "attraction", "spread"):
                    try:
                        r[m] = getattr(measures, m)(d)
                    except ValueError:
                        pass
                r["recovery"] = measures.recovery(d, measures.nearest_earlier(d))
                cls.results[name] = r

    def test_answers(self):
        for name, spec in self.answers.items():
            if name == "about":
                continue
            res = self.results[name]
            for key, (want, tol) in spec.get("exact", {}).items():
                with self.subTest(file=name, field=key):
                    self.assertAlmostEqual(field(res, key), want, delta=tol + 1e-9)
            for key, (lo, hi) in spec.get("range", {}).items():
                with self.subTest(file=name, field=key):
                    self.assertTrue(lo <= field(res, key) <= hi, f"{key} = {field(res, key)}, expected {lo} to {hi}")
            for v in spec.get("departing", []):
                with self.subTest(file=name, variant=v):
                    self.assertIn(v, [x["variant"] for x in res["selection"]["departing"]])

    def test_files_are_frozen(self):
        import make_testsets
        with tempfile.TemporaryDirectory() as tmp:
            make_testsets.main(out=tmp)
            for f in sorted(os.listdir(tmp)):
                a = hashlib.sha256(open(os.path.join(tmp, f), "rb").read()).hexdigest()
                b = hashlib.sha256(open(os.path.join(SETS, f), "rb").read()).hexdigest()
                self.assertEqual(a, b, f"{f} no longer matches what make_testsets.py builds")


class Statistics(unittest.TestCase):
    def test_t_test_matches_tables(self):
        self.assertAlmostEqual(stats.betai(5, 0.5, 10 / 14), 0.07339, places=4)      # t = 2, df = 10
        self.assertAlmostEqual(stats.betai(5, 0.5, 10 / (10 + 2.228 ** 2)), 0.05, places=3)
        self.assertAlmostEqual(stats.t_test([1, 2, 3, 4, 5])[2], 0.01324, places=4)

    def test_wilson(self):
        lo, hi = stats.wilson(5, 10)
        self.assertAlmostEqual(lo, 0.2366, places=4)
        self.assertAlmostEqual(hi, 0.7634, places=4)

    def test_bh(self):
        self.assertEqual([round(x, 4) for x in stats.bh_adjust([0.01, 0.04, 0.03, 0.2])], [0.04, 0.0533, 0.0533, 0.2])

    def test_neutral_false_positives_are_rare(self):
        fp = selection.false_positive_rate(20, runs=40)
        self.assertLess(fp["estimate"], 0.1)


class Price(unittest.TestCase):
    def test_pure_selection(self):
        p = selection.price([0, 1], [1, 3], [0, 1])
        self.assertEqual((p["selection"], p["transmission"], p["selection_share"]), (0.25, 0.0, 1.0))

    def test_pure_transmission(self):
        p = selection.price([0, 1], [2, 2], [0.5, 1])
        self.assertEqual((p["selection"], p["transmission"], p["selection_share"]), (0.0, 0.25, 0.0))


class Files(unittest.TestCase):
    def test_bad_lineage_is_rejected(self):
        d = {"format": "lineage/0.1", "id": "bad", "source": {"kind": "artificial", "licence": "CC0"}, "truth": "complete",
             "items": [{"id": "a", "t": 1, "content": "x"}, {"id": "a", "t": 0, "content": "y"}, {"id": "b", "t": 0, "content": "z"}],
             "events": [{"child": "b", "parent": "a", "t": 0}, {"child": "b", "parent": "c", "t": 0}]}
        errs = " | ".join(io.check_lineage(d))
        for bit in ("used twice", "not earlier", "not in the file"):
            self.assertIn(bit, errs)

    def test_strip_and_score_round_trip(self):
        d = io.load(os.path.join(SETS, "copy-substitute.lineage.json"))
        stripped, mapping = measures.strip(d)
        self.assertEqual(stripped["events"], [])
        self.assertFalse(any("meta" in it or it["id"] in {x["id"] for x in d["items"]} for it in stripped["items"]))
        guess = measures.nearest_earlier(stripped)
        back = {mapping[k]: (mapping[v] if v else None) for k, v in guess.items()}
        self.assertEqual(measures.recovery(d, back)["accuracy"], 1.0)

    def test_version(self):
        self.assertEqual(memetics.__version__, "0.1.0")


if __name__ == "__main__":
    unittest.main()
