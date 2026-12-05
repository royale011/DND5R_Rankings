"""Check both independent prerequisites and the separate confirmation on site."""

import gzip
import json
from types import SimpleNamespace
from unittest import TestCase

from strength.function.civil_revision import ARCHIVE, INPUTS, audit, evaluate
from strength.function.gates import functional, civil_independent
from strength.function.core import sha


class CivilWitnesses(TestCase):
    def test_signed_evidence_replays_both_cohorts(self):
        doc = json.loads(gzip.decompress(INPUTS.read_bytes()))
        saved = json.loads((ARCHIVE / "civil-update.json").read_bytes())
        self.assertEqual(saved["inputs_sha256"], sha(INPUTS))
        result = audit(doc)
        for k, v in result.items():
            self.assertEqual(v, saved[k])
        monk = [row for row in doc["records"] if row[0] == "Monk" and row[2:5] == [2, 0, "连续签收"]]
        self.assertEqual({r[1]: r[6] for r in monk}, {0: 0, 1: 1})
        for row in monk:
            case = evaluate(row, doc["peers"]["2"])
            self.assertEqual([round(x, 3) for x in case["civil"]], [37.5, 37.5, 0, 0])
            self.assertEqual([round(x, 3) for x in case["controlled"]], [-27.5, -12.5, 0, -19.75])
            self.assertAlmostEqual(case["field"], 17.6025390625)
            self.assertFalse(case["independent"])
            self.assertFalse(case["passed"])
        self.assertEqual(len(saved["tier_evidence"]), 12)
        self.assertEqual(len(saved["named_tiers"]), 4)

    def test_two_tasks_and_family_corroboration(self):
        self.assertFalse(civil_independent([40, 24.99, 0, 0], [40, 0, 0, 0]))
        self.assertFalse(civil_independent([25, 25], [4.99, 0, 0, 0]))
        self.assertTrue(civil_independent([25, 25], [5, 0, 0, 0]))

    def test_protocol_on_real_gate_path(self):
        def results(axis, family=0.45, field=0.7, second=0.65):
            # Both civic families clear the two-task test. Only one has a
            # separate controlled witness. The 65% floor is for the civic
            # outcomes and site, not for this independent 5 pp witness.
            def data(co, name, lv, env, mode):
                own = name == "Monk"
                panel = [[0.40] * 4 for _ in range(11)]
                if own:
                    panel[axis][0] = family
                c = dict(
                    source=1,
                    panel=panel,
                    ward=[[0, 0]] * 16,
                    alarm=[0] * 24,
                    civil=[0.65, second, 0.65, second, 0, 0] if own else [0.40] * 6,
                )
                fs = {}
                for i in range(17):
                    for branch in (0, 1):
                        x = (field if own else 0.65) if i in (13, 16) else 0
                        fs[i, branch, int(i < 6)] = dict(a=x, b=x, source=1)
                return {}, fs, c

            store = SimpleNamespace(
                _cohort=lambda *_: 0,
                names={"Monk": {"class_name": "Monk"}},
                _region=lambda *_: (None, 0),
                _data=data,
                meta=SimpleNamespace(execute=lambda *_: [(0, "[]")]),
            )
            return {row["predicate"]: row for row in functional(store, "Monk", 2)}

        for axis, label, other in [(7, "抄签与口令", "连续签收"), (10, "连续签收", "抄签与口令")]:
            with self.subTest(axis=axis):
                self.assertTrue(results(axis)[label]["passed"])
                self.assertFalse(results(axis)[other]["passed"])
                self.assertFalse(results(axis, field=0.699)[label]["passed"])
                self.assertFalse(results(axis, family=0.449, field=1)[label]["independent"])
                self.assertFalse(results(axis, second=0.649)[label]["independent"])
