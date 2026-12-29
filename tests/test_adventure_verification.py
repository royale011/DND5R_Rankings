"""Versioned evidence and negative controls for the isolated 1E/13/DPR trials."""

from __future__ import annotations
import sys, unittest, json, lzma
from copy import deepcopy
from unittest.mock import patch
from strength.adventure.validation import digest
from strength.storage import ROOT

TOOLS = ROOT / "tools/adventure_increment"
PROOFS = ROOT / "docs/work-notes/verification-20261229"


def frozen():
    return json.loads(lzma.decompress((PROOFS / "receipt.json.xz").read_bytes()))


def reseal(q, r):
    b = r["casting"]
    b["proof"] = digest([q, b["entries"], b["effects"], r["payments"], r["journal"]])


class Seated(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(sys, "path", [str(TOOLS), *sys.path]))
        self.enterContext(patch.dict(sys.modules))


class Charges(Seated):
    def test_who_cast_vs_who_recovered(self):
        from gate_pool import accepted
        from gate_report import per_trial

        pair = frozen()
        for q, r in pair:
            accepted(q, r)
            self.assertEqual((q["index"], q["seed"], q["hero"]), (7, 3620410007, 3))
            [event] = [
                x
                for x in r["casting"]["entries"]
                if x[1] == "seat3" and x[3] == "Healing Word"
            ]
            self.assertEqual(event[2], "seat1")
            self.assertEqual(
                (event[4], event[5], event[7][0], event[8][0]), ("slot", 1, 4, 3)
            )
        v = per_trial(7, q["role"], "square", pair)[0]
        self.assertEqual(v["slots"], v["Healing Word"])
        self.assertEqual(v["slots"], 1)
        self.assertNotEqual(
            pair[0][1]["casting"]["proof"], pair[1][1]["casting"]["proof"]
        )

    def test_witness_changes_fail_even_after_rehash(self):
        from gate_pool import accepted
        from gate_report import per_trial

        for label in (
            "missed",
            "extra",
            "rank",
            "payer",
            "source",
            "target",
            "wrong endpoint",
            "empty",
            "effect",
        ):
            with self.subTest(change=label):
                pair = frozen()
                q, r = pair[0]
                bill = r["casting"]
                [e] = [
                    x
                    for x in bill["entries"]
                    if x[1] == "seat3" and x[3] == "Healing Word"
                ]
                if label == "missed":
                    e[8][0] += 1
                if label == "extra":
                    e[8][0] -= 1
                if label == "rank":
                    e[5] = 2
                if label == "payer":
                    e[1] = "seat1"
                if label == "source":
                    e[6] = "other"
                if label == "target":
                    e[2] = "seat0"
                if label == "wrong endpoint":
                    r["final"][3][4][0] += 1
                if label == "empty":
                    bill["entries"].remove(e)
                if label == "effect":
                    bill["effects"].reverse()
                reseal(q, r)
                with self.assertRaises(ValueError):
                    accepted(q, r)
                with self.assertRaises(ValueError):
                    per_trial(7, q["role"], "square", pair)

    def test_unpaid_and_other_payment_types(self):
        from cast_ledger import delta

        delta([1, 2], [1, 2], "slot", 1, False)
        delta([1, 2], [0, 2], "slot", 1, True)
        delta([1, 2], [1, 2], "cantrip", 0, True)
        delta([1, 2], [1, 2], "free", 1, True, True)
        for actual in (
            ([0, 2], "slot", 1, False, False),
            ([1, 1], "slot", 1, True, False),
            ([1, 2], "free", 1, True, False),
            ([1, 1], "cantrip", 0, True, False),
        ):
            with self.assertRaises(ValueError):
                delta([1, 2], *actual)


class Abilities(Seated):
    def test_follow_source_through_grant_and_level(self):
        from power_grants import authority, check
        from stage_opening import SUB

        life, evoker = SUB[1:]
        self.assertIn("disciple", authority(life, 3))
        self.assertNotIn("blessed", authority(life, 5))
        self.assertNotIn("empowered", authority(evoker, 9))
        self.assertIn("empowered", authority(evoker, 10))
        for role, other, event in (
            (life, evoker, ["blessed", 3, 3]),
            (evoker, life, ["empowered", 3, "Fireball", 5]),
        ):
            check(role, 3, [event])
            for tag, who in [(other, 3), (role, 0), ("Ref", 3)]:
                with self.assertRaises(ValueError):
                    check(tag, who, [event])
        with self.assertRaises(ValueError):
            check(life, 3, [["new-skill", 3]])
        with self.assertRaises(ValueError):
            check(life, 3, [], profile=0, share=1)

    def test_signed_post_read_must_not_authorize_crossed_roles(self):
        import field_report as report
        from stage_opening import SUB
        from strength.adventure.volunteer_confirm import fresh

        case = fresh()[0]
        for role, name in [(SUB[1], "empowered"), (SUB[2], "blessed")]:
            receipts = json.loads(
                lzma.decompress(
                    (
                        ROOT / "docs/work-notes/increment-20261229/field.json.xz"
                    ).read_bytes()
                )
            )
            key = "life" if role == SUB[1] else "evoker"
            active = receipts["tasks"][key]
            meta = {
                "records": [(0, 0, 0, [], {str(i): "verified" for i in range(572)})],
                "actors": [role],
                "positions": list(range(572)),
            }
            grant = [name, case[1].index(0), 3]
            row = [
                role,
                0,
                active["observed"][0][-1][0][1],
                "square",
                "station",
                "ok",
                [[0, 0, 0, 15, 0, 1, 0], None],
                {},
                [grant],
            ]
            with (
                patch.object(report, "guarded", return_value={}),
                patch.object(report, "load", return_value=meta),
                patch.object(report, "verify_batch", return_value=(case, [row])),
            ):
                with self.assertRaisesRegex(ValueError, "feature unavailable"):
                    report.read_job(ROOT, "example")


class Selection(Seated):
    def test_distribution_and_strategy_are_separate(self):
        from screen import margin
        from law_values import Law, parse

        def law(mean, var):
            return Law(mean, mean, 0.0, var, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0.0)

        a, b = law(5.05, 25.5475), law(4.05, 16.4475)
        self.assertIsNone(a.sampling_se)
        self.assertIsNone(a.numeric_error_bound)
        self.assertAlmostEqual(a.reference_width(256), 0.31590334, 7)
        self.assertGreater(margin(a, b, "compatibility"), 1)
        self.assertLess(margin(a, b, "large-reference"), 1)
        self.assertEqual(margin(a, b, "sampling-only"), 0.025)
        self.assertAlmostEqual(margin(0.2, b, "sampling-only"), 0.7)
        with self.assertRaises(ValueError):
            parse(b"5.05 5.05 0 0.3159")
        with self.assertRaises(TypeError):
            _ = a.observation()[3] + 0.2

    def test_admission_checks_other_inputs(self):
        from pair_plan import same_opening, same_combatant

        a, b = [q for q, r in frozen()]
        self.assertTrue(same_opening(a, b))
        for key, value in (
            ("hero", 0),
            ("seed", 42),
            ("ruler", "alternating"),
            ("new", False),
        ):
            self.assertFalse(same_opening(a, {**b, key: value}))
        other = deepcopy(b)
        other["picks"][0] = "other"
        self.assertFalse(same_opening(a, other))
        card = [None, [-1, 2, 3, 1, 10, 5]] + [None] * 10
        edited = deepcopy(card)
        edited[1][4] -= 1
        self.assertTrue(same_combatant(card, card))
        self.assertFalse(same_combatant(card, edited))


class Priority(Seated):
    def test_predeclared_and_complementary(self):
        from priority import conditions, panels, priority, SEEDS

        c = conditions()
        self.assertEqual((c["pairs"], c["samePositions"]), (286, 11))
        self.assertEqual(SEEDS, (730019, 730031, 730043, 730061))
        a = next(v for v in panels() if v["peers"] == panels()[429]["peers"])
        b = panels()[429]
        self.assertNotEqual(a["actors"], b["actors"])
        for n in SEEDS:
            one = "balanced-" + str(n)
            test = ["@candidate", "Barbarian", "Wizard"]
            seq = priority(one, a, "word", "Bard", test)
            self.assertEqual(seq, priority(one, a, "word", "Bard", test[::-1]))
            self.assertEqual(seq[1:], priority(one, a, "word", "Bard", seq[:0:-1]))
            self.assertEqual(seq[::-1], priority(one, b, "word", "Bard", test))
            self.assertEqual(
                seq, priority("independent-" + str(n), a, "word", "Bard", test)
            )
            # An extra decision in one world never consumes a ticket.
            priority(one, b, "strike", "Wizard", ["g1", "g2"])
            self.assertEqual(seq, priority(one, a, "word", "Bard", test))
        with self.assertRaises(ValueError):
            priority(one, a, "word", "Bard", ["Wizard", "Wizard"])

    def test_no_double_pairing(self):
        from collections import Counter
        from order_report import group_count
        from priority import panels

        first = next(
            i for i, v in enumerate(panels()) if v["peers"] == panels()[429]["peers"]
        )
        hit = ("word", "Bard", ("@candidate", "Wizard"))
        other = ("word", "Bard", ("@candidate", "Barbarian"))
        r = group_count({first: Counter({hit: 5}), 429: Counter({hit: 1, other: 2})})
        self.assertEqual(r, {"openings": 2, "pairs": 1, "events": 8, "matched": 2})

    def test_rough_search_keeps_second_place(self):
        from representatives import representatives

        scores = {k: v for k, v in zip("abcde", [5, 8, 5, 2, 5])}
        for stage in ("assistance", "equipment"):
            plain, _ = representatives(list(scores), scores.get, "old", stage)
            self.assertEqual(plain, ["b", "a"])
            for seq in ("abced", "edcba", "bedca"):
                keep, tied = representatives(list(seq), scores.get, "both", stage)
                self.assertTrue(tied)
                self.assertEqual(set(keep), set("abce"))
            self.assertEqual(
                representatives(["c", "b", "d"], scores.get, "both", stage),
                (["b", "c"], False),
            )

    def test_confirmed_score_is_not_a_seed_interval(self):
        from order_report import effective

        self.assertEqual(effective("gate", dict(figures=[1, 2]))["gate"], (6, 12))
        v = dict(road=0, delivered=1, confirmed=1, lost=2)
        w = effective("station", v)
        self.assertEqual(w["party"], (3, 9))
        self.assertEqual(w["trial25"], (9, None))
        self.assertEqual(effective("station", {**v, "road": 3})["trial25"], (12, None))

    def test_archive_pairing(self):
        from totals import load

        for trial, amount in (("pairing", 1144), ("holdout", 88)):
            record = load(PROOFS / (trial + ".json"))
            i, j = record["independent"], record["shared"]
            self.assertEqual(i["source"], j["source"])
            self.assertEqual(record["count"], amount * 2)
            self.assertEqual(j["pool"]["common"], amount)
            self.assertEqual(j["pool"]["retry"], 0)
            self.assertEqual(j["pool"]["declined"], 0)
            self.assertEqual(i["instrumentation"]["executions"], amount * 2)
            self.assertEqual(j["instrumentation"]["executions"], amount)
            self.assertEqual(i["packets"], j["packets"])
            self.assertEqual(j["source"][0]["saveControl"]["accepted"], [False, False])
            self.assertFalse(record["rankEligible"])


class CheckedEvidence(Seated):
    def test_actual_menu_and_cut_positions(self):
        from cut_report import verify

        d = json.loads(lzma.decompress((PROOFS / "rough.json.xz").read_bytes()))
        verify(d["trials"])
        self.assertEqual(d["sets"], {"bothOnly": 2443, "singleOnly": 2, "common": 0})
        self.assertFalse(d["rankEligible"])
        variants = d["trials"]
        self.assertEqual(len(variants["roughBoth"]["routes"]), 16)
        self.assertEqual(len(variants["roughEach"]["routes"]), 5)
        self.assertEqual(len(variants["roughSupport"]["routes"]), 1)
        self.assertEqual(variants["roughBoth"]["reused"], 18778)
        self.assertEqual(variants["roughBoth"]["removed"], 1435)
        self.assertEqual(variants["roughCold"]["executed"], 27588)
        self.assertEqual(
            variants["roughCold"]["signed"], variants["roughBoth"]["signed"]
        )

    def test_compatible_filter_and_original_prepare_order(self):
        trials = json.loads(lzma.decompress((PROOFS / "screens.json.xz").read_bytes()))
        self.assertEqual(
            [
                trials[k]["stageEdits"]["8192"][1]
                for k in ("refKeep", "refCap", "refSample", "refTimed", "refParent")
            ],
            [6777, 6794, 5097, 5238, 6794],
        )
        self.assertEqual(trials["refCap"]["raw"], trials["refParent"]["raw"])
        for entry in trials.values():
            self.assertEqual(entry["changedSelections"], 26)
            self.assertIsNone(entry["analyticSamplingSE"])
            self.assertIsNone(entry["analyticNumericErrorBound"])
            self.assertFalse(entry["rankEligible"])
        v = json.loads(lzma.decompress((PROOFS / "replacement.json.xz").read_bytes()))
        self.assertEqual(sum(len(w["changes"]) for w in v["stats"].values()), 4)
        data = [q for k, q in v["stats"].items() if k.startswith("Cleric/Life Domain/")]
        self.assertEqual(len(data), 2)
        self.assertTrue(all(d["forced8"]["actual"] == [1, 0] for d in data))
        self.assertNotEqual(
            data[0]["forced8"]["result"]["history"],
            data[1]["forced8"]["result"]["history"],
        )
        self.assertEqual(sum(q["runs"] for q in v["stats"].values()), 368)
        self.assertFalse(v["rankEligible"])


class TouchAfterMove(Seated):
    def test_existing_patient_does_not_replace_new_contact(self):
        from gate_pool import accepted
        import subprocess
        from strength.adventure.validation import encode

        q, r = json.loads(lzma.decompress((PROOFS / "arrival.json.xz").read_bytes()))
        self.assertEqual((q["index"], q["hero"], q["ruler"]), (211, 2, "alternating"))
        accepted(q, r)
        [cast] = [e for e in r["casting"]["entries"] if e[0] == 547]
        self.assertEqual(cast[1:6], ["seat1", "seat0", "Cure Wounds", "slot", 1])
        self.assertEqual([cast[7][0], cast[8][0]], [3, 2])
        text = (TOOLS / "door_commit.inc").read_text()
        operation = text[
            text.index("function curePatient") : text.index("function trackCasts")
        ]
        plan = dict(
            main="wait", patient="seat2", shoulder="seat0", choiceReason="approach"
        )
        rows = [
            plan,
            dict(plan, main="Cure Wounds"),
            dict(plan, choiceReason="withdraw"),
            dict(plan, main="Dash"),
            dict(plan, shoulder=None),
        ]
        program = (
            operation
            + ";console.log(JSON.stringify("
            + encode(rows).decode()
            + ".map(curePatient)))"
        )
        self.assertEqual(
            json.loads(subprocess.check_output(["node", "-e", program])),
            ["seat0", "seat2", None, None, None],
        )


class Archive(Seated):
    def test_real_payments_cover_every_opening(self):
        from twins import archive
        from totals import load
        from cast_ledger import BOOK_SHA
        from collections import Counter

        source = load(PROOFS / "payments.json")
        rows = json.loads(lzma.decompress((PROOFS / "charged.json.xz").read_bytes()))
        self.assertEqual(source["issued"], BOOK_SHA)
        self.assertEqual(digest(rows), source["entries"])
        self.assertEqual(source["preserved"], len(rows))
        old = archive()
        self.assertEqual(len(rows), 12584)
        seen = Counter()
        for address, history, claim, before, after, events in rows:
            self.assertEqual(len(claim), 64)
            self.assertEqual(old.pop(tuple(address)), history)
            self.assertTrue(
                all(a >= b >= 0 for a, b in zip(before, after, strict=True))
            )
            for event in events:
                if event[4] == "slot" and event[-1]:
                    self.assertEqual(sum(event[7]) - sum(event[8]), 1)
                elif event[4] != "slot":
                    self.assertEqual(event[7], event[8])
            seen[address[1]] += 1
        self.assertFalse(old)
        self.assertEqual(seen, {k: v["routes"] for k, v in source["summary"].items()})
        self.assertEqual(sum(q["difference"] for q in source["summary"].values()), 4270)
        self.assertEqual(sum(q["affected"] for q in source["summary"].values()), 2368)
        self.assertFalse(source["rankEligible"])

    def test_fixed_openings_and_switches(self):
        from order_report import analyse, unpack, witnesses
        from priority import conditions
        import csv

        for kind in ("gate", "station"):
            record = json.loads(
                lzma.decompress((PROOFS / (kind + ".json.xz")).read_bytes())
            )
            self.assertFalse(record["rankEligible"])
            self.assertEqual(digest(record["panels"]), digest(conditions()))
            proof = witnesses(kind, record["witness"]["rows"])
            self.assertEqual(len(proof), 15 if kind == "gate" else 34)
            body = record["main"]
            table = unpack(body["compact"])
            self.assertEqual([k for k, _ in table], list(range(572)))
            self.assertEqual(
                sum(len(g[-1]) for i, entries in table for g in entries), body["worlds"]
            )
            actual = analyse(kind, table)
            for label, values in actual.items():
                with (PROOFS / f"{kind}-{label}.csv").open(
                    encoding="utf8", newline=""
                ) as handle:
                    expected = list(csv.DictReader(handle))
                self.assertEqual(len(expected), len(values))
                for a, b in zip(values, expected, strict=True):
                    self.assertEqual(set(a), set(b))
                    for name, val in a.items():
                        if isinstance(val, float):
                            self.assertAlmostEqual(val, float(b[name]), 11)
                        else:
                            self.assertEqual("" if val is None else str(val), b[name])
            if kind == "gate":
                self.assertEqual(body["worlds"], 7073)
                by = {
                    (r["grid"], r["control"], r["policy"]): r["sdPP"]
                    for r in actual["variation"]
                }
                self.assertLess(
                    by["square", "Cleric", "balanced"],
                    by["square", "Cleric", "independent"],
                )
                self.assertGreater(
                    by["square", "Ref", "balanced"], by["square", "Ref", "independent"]
                )


class InstanceDice(Seated):
    def test_old_empty_fingerprint_must_be_refused(self):
        from reconcile_rolls import proof

        for invalid in (
            {},
            {"draws": 0, "initiative": 0, "stream": digest([])},
            {"draws": 15, "initiative": 2, "stream": digest([])},
            {"draws": 30, "initiative": 0, "stream": digest([1])},
            {"draws": 40, "initiative": 41, "stream": digest([1])},
        ):
            with self.assertRaises(ValueError):
                proof(invalid)

    def test_existing_formation_instance_overrides_the_prototype(self):
        from pathlib import Path
        import subprocess

        src = (TOOLS / "actual_dice.inc").read_text()
        url = (Path(ROOT) / "strength/adventure/formation.mjs").resolve().as_uri()
        programme = (
            """import assert from "node:assert/strict";
import {createHash} from "node:crypto";
const {attach,enterScene}=await import("""
            + json.dumps(url)
            + """);
const digest=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
"""
            + src
            + """
let callbacks=0;
class Die {
  uniform(){callbacks++;return .5}
  die(n){return 1+Math.floor(n*this.uniform())}
}
function run(inspect){
 const day={r:new Die(),rd:[new Die(),new Die(),new Die(),new Die()]};
 const frame=attach(day,37,'1E','post');
 const bag=[],finish=inspect&&recordFormation(day,frame,bag);
 if(inspect)assert.throws(()=>finish(),/empty formation/);
 const scene=enterScene(day,[['lead','archer']]);
 const first=scene.roll(0,{name:'A',init:1},day.r);
 scene.at('movement/1');
 const next=day.rd[2].die(6);
 if(inspect){
   const receipt=finish();
   assert.equal(receipt.draws,2);assert.equal(receipt.initiative,1);
   assert.equal(receipt.stream,digest(bag));
   assert.deepEqual(bag.map(x=>[x[0],x[1],x[2],x[3]]),[['1E','initiative',0,0],['1E','movement/1',3,0]]);
   day.r.uniform=()=>.25;
   assert.throws(()=>finish(),/dice source changed/);
 }
 return [first,next,frame.ledger];
}
assert.deepEqual(run(false),run(true));
assert.equal(callbacks,0);
"""
        )
        subprocess.run(["node", "--input-type=module", "-e", programme], check=True)

    def test_collected_tapes_and_unchanged_play(self):
        data = json.loads(lzma.decompress((PROOFS / "rolls.json.xz").read_bytes()))
        self.assertTrue(data["unchangedPlay"])
        self.assertFalse(data["rankEligible"])
        self.assertEqual(data["former"], digest([]))
        for name, count in (
            ("pairedDirect", 2288),
            ("pairedCommon", 2288),
            ("pairedCheck", 2288),
            ("reverseSeparate", 176),
            ("reverseShared", 176),
            ("gateMatching", 165),
            ("orderGate", 7073),
        ):
            r = data["summary"][name]
            self.assertEqual(r["count"], count)
            self.assertGreaterEqual(r["least"], r["first"])
            self.assertGreater(r["first"], 0)
            self.assertEqual(r["proof"], digest(data["rows"][name]))
            self.assertTrue(
                all(
                    v[2] >= v[3] > 0 and v[4] != data["former"]
                    for v in data["rows"][name]
                )
            )
        for a, b in (
            ("pairedDirect", "pairedCommon"),
            ("reverseSeparate", "reverseShared"),
        ):
            self.assertEqual(data["rows"][a], data["rows"][b])
        rows = json.loads(lzma.decompress((PROOFS / "gate.json.xz").read_bytes()))[
            "witness"
        ]["rows"]
        for index, cases in rows:
            for who, j, grid, w, variants in cases:
                if who == "Cleric/Life Domain/XPHB":
                    [reverse] = [q for q in variants if q["strategies"] == ["rev"]]
                    self.assertEqual(
                        reverse["first"]["n"], {328: 64, 336: 95, 429: 68}[index]
                    )
