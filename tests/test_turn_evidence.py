"""A paid rescue, an available turn, a saved turn and delivery are distinct."""

import gzip
import json
import unittest
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import turn_view
from strength.adventure import ascent_report as climb
from strength.adventure import turn_delay as delay
from strength.adventure import turn_impact as impact
from strength.adventure import turn_ledger as diary
from strength.adventure import turn_pair as pair
from strength.adventure import turn_population_report as pop
from strength.adventure import turn_report as report
from strength.adventure.chapter_trials import save
from strength.adventure.replay_csv import compare, csv_bytes


def hp(value, slots=0, stable=False):
    return [value, 0, int(stable), 0, 0, slots]


def turn(
    actor,
    order,
    *,
    changes=(),
    start=None,
    ready=None,
    spells=(),
    actions=(),
    rd=1,
    at=2,
):
    t = {
        "phase": "turn",
        "seat": actor,
        "at": at,
        "ord": order,
        "rd": rd,
        "changes": list(changes),
        "events": [],
        "actions": list(actions),
        "spells": list(spells),
        "done": False,
    }
    if start is not None:
        t.update(start=start, ready=start if ready is None else ready)
    return t


def fall():
    first = turn(16, 0, changes=[(3, hp(4), hp(0))])
    first["events"] = [["snake", 3, 4, 5, 0]]
    return first


def word(rd=1):
    return turn(
        1,
        1,
        start=hp(10, 1),
        changes=[(1, hp(10, 1), hp(10)), (3, hp(0), hp(7))],
        spells=[("cleric", "Healing Word", 1)],
        rd=rd,
        at=2 if rd == 1 else 8,
    )


def play(*steps):
    return {"turnLedger": [{"name": "h4", "turns": list(steps)}]}


def match(left, right):
    op = delay.offer(left, "snake")
    right["deferred"] = op
    return pair.link(left, right, op, diary.episodes(left), diary.episodes(right))


class Clock(unittest.TestCase):
    def test_recovered_later_same_second_different_order(self):
        current = play(
            fall(), word(), turn(3, 2, start=hp(7), actions=[("rogue", "Shortbow")])
        )
        late = play(
            fall(), turn(1, 1, start=hp(10, 1)), turn(3, 2, start=hp(0)), word(2)
        )
        self.assertIsNone(delay.offer(late, "snake"))
        result = match(current, late)
        self.assertEqual(
            [result[k] for k in ("saved", "tied", "eventual", "attack")], [1] * 4
        )
        self.assertEqual(result["lateCast"], 8)
        late["turnLedger"][0]["turns"][0]["rd"] = 0
        with self.assertRaises(ValueError):
            match(current, late)

    def test_natural_twenty_is_not_an_extra_turn(self):
        current = play(fall(), word(), turn(3, 2, start=hp(7)))
        late = play(
            fall(),
            turn(1, 1, start=hp(10, 1)),
            turn(3, 2, start=hp(0), ready=hp(1), changes=[(3, hp(0), hp(1))]),
        )
        result = match(current, late)
        self.assertEqual(
            (result["timely"], result["natural"], result["saved"]), (1, 1, 0)
        )

    def test_stabilized_ally_does_not_act_and_multiple_empty_turns_count_once(self):
        stable = hp(0, stable=True)
        case = play(
            fall(),
            turn(2, 1, start=hp(8), changes=[(3, hp(0), stable)]),
            turn(3, 2, start=stable),
            turn(3, 2, rd=2, at=8, start=stable),
        )
        a = pair.effects(case, diary.episodes(case))
        self.assertEqual(
            (a["stable"], a["falls"], a["miss"], a["before"]), (1, 1, 1, 0)
        )
        case["turnLedger"][0]["turns"][-1]["actions"] = [("rogue", "Dash")]
        with self.assertRaises(ValueError):
            diary.episodes(case)

    def test_end_of_combat_and_falling_again(self):
        short = play(fall(), word())
        self.assertEqual(diary.episodes(short)[0]["status"], "closed")
        hit = turn(17, 2, changes=[(3, hp(7), hp(0))])
        x = play(fall(), word(), hit, turn(3, 3, start=hp(0)))
        self.assertEqual([t["status"] for t in diary.episodes(x)], ["redrop", "miss"])
        same = turn(3, 2, start=hp(0), ready=hp(1))
        same["events"] = [["rubble", 3, 1, 1, 0]]
        self.assertEqual(
            [t["status"] for t in diary.episodes(play(fall(), same))],
            ["natural", "closed"],
        )

    def test_no_free_spell_or_permuted_turn(self):
        call = word()
        call["changes"].pop(0)
        with self.assertRaises(ValueError):
            diary.episodes(play(fall(), call))
        with self.assertRaises(ValueError):
            diary.episodes(play(fall(), word(), turn(3, 1, start=hp(7))))

    def test_saved_turn_can_be_a_rescue_or_movement(self):
        for claims, expected in (
            (["Disengage", "Shortbow"], "attack"),
            (["grapple-rescue"], "rescue"),
            (["Dash"], "dash"),
            (["douse"], "douse"),
            ([], "none"),
        ):
            self.assertEqual(
                diary.action(turn(3, 1, actions=[("rogue", a) for a in claims])),
                expected,
            )


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = report.verified()
        cls.data = {
            k: report.rows(k)
            for k in report.SHEETS
            if k.endswith(("-paired", "-records", "-falls"))
        }

    def test_reproduce_every_summary_from_published_evidence(self):
        with TemporaryDirectory() as cache:
            items = report.rebuild(self.data)
            self.assertEqual(items.keys() | self.data.keys(), report.SHEETS)
            for key, rows in items.items():
                file = save(Path(cache), key, rows, compress=key in report.LARGE)[0]
                self.assertEqual(
                    csv_bytes(Path(cache) / file),
                    csv_bytes(report.PUBLIC / file),
                    file,
                )

    def test_fallback_requires_consistent_comparison(self):
        meta = deepcopy(self.meta)
        self.assertFalse(meta["rankEligible"] or meta["scoresWritten"])
        prior = report.parent.verified()
        self.assertEqual(report.grid(meta, prior), "square")
        meta["2A"]["geometry"] = {
            "primary": "alternating",
            "quarantined": {"square": ["conflict"]},
        }
        self.assertEqual(report.grid(meta, prior), "alternating")
        meta["2A"]["geometry"]["quarantined"]["alternating"] = ["conflict"]
        with self.assertRaises(ValueError):
            report.grid(meta, prior)

    def test_no_duplicate_record_or_missing_sibling(self):
        day = self.data["1A-records"]
        with self.assertRaises(ValueError):
            report.tables.reduce_group([*day, day[0]])
        drop = next(t for t in day if int(t["face"]) > 0)
        with self.assertRaises(ValueError):
            report.tables.reduce_group([t for t in day if t is not drop])
        ev = self.data["1A-falls"]
        with self.assertRaises(ValueError):
            report.events(day, [ev[0], ev[0]])

    def test_weighted_first_offers(self):
        items = report.rows("1A-effects")

        def site(key):
            return next(
                x
                for x in items
                if x["part"] == x["subset"] == "all" and x["site"] == "square/" + key
            )

        x = site("snake")
        self.assertEqual(
            [F(x[k]) for k in ("n", "saved", "eventual", "attack")], [71, 71, 71, 27]
        )
        z = site("h6")
        self.assertEqual(F(z["delta_hostage"]), 8)
        self.assertLess(F(z["eventual"]), F(z["saved"]))
        changed = next(
            x
            for x in self.data["1A-paired"]
            if x["seed"] == "213122035" and x["arm"] == "h2"
        )
        group = [
            x
            for x in self.data["1A-paired"]
            if all(x[t] == changed[t] for t in ("grid", "seed", "arm"))
        ]
        self.assertEqual(sum(report.tables.dose(x["face"]) for x in group), 1)
        self.assertEqual(
            sorted([len({x[k] for x in group}) for k in ("regularKey", "laterKey")]),
            [1, 4],
        )

    def test_ordinary_team_has_its_own_choices(self):
        self.assertTrue(all(x["config"] == "party" for x in self.data["2A-paired"]))
        self.assertEqual(sum(bool(x["redirect"]) for x in self.data["2A-paired"]), 6)
        z = next(
            x
            for x in report.rows("1B-delta")
            if x["part"] == "all"
            and x["role"] == "regular1"
            and x["site"] == "near/rush"
        )
        self.assertGreater(F(z["scoreSub"]), F(z["scoreTeam"]))
        self.assertGreater(F(z["scoreTeam"]), 0)
        self.assertLess(F(z["scoreChange"]), 0)

    def test_offline_page(self):
        self.assertEqual(turn_view.render(), turn_view.PAGE.read_bytes())


class CompressedTables(unittest.TestCase):
    def test_unchanged_data_across_compressors(self):
        with TemporaryDirectory() as scratch:
            reference = Path(scratch) / "first"
            candidate = Path(scratch) / "second"
            for path in (reference, candidate):
                path.mkdir()

            def emit(where, body, stamp):
                value = gzip.compress(body, mtime=stamp)
                (where / "table.csv.gz").write_bytes(value)
                (where / "evidence.json").write_text(
                    json.dumps(
                        {
                            "tables": [["table.csv.gz", 1, report.sha(value)]],
                            "rankEligible": False,
                        }
                    )
                )

            plain = b"sample,amount\n1,7\n"
            emit(reference, plain, 0)
            emit(candidate, plain, 10)
            compare(reference, candidate)
            emit(candidate, plain.replace(b"7", b"9"), 10)
            with self.assertRaisesRegex(ValueError, "different CSV"):
                compare(reference, candidate)
            (candidate / "table.csv.gz").write_bytes(gzip.compress(plain, mtime=0))
            with self.assertRaisesRegex(ValueError, "stale archive"):
                compare(reference, candidate)


class CompleteDay(unittest.TestCase):
    def test_ascent_preserves_the_existing_casualties(self):
        meta = climb.verified()
        self.assertEqual(meta["primary"], "square")
        load = report.captive_report.data
        before = load(climb.PUBLIC / "records.csv.gz")
        same = climb.summarize(before)
        with TemporaryDirectory() as t:
            path = Path(t)
            save(path, "summary", same)
            self.assertEqual(
                (path / "summary.csv").read_bytes(),
                (climb.PUBLIC / "summary.csv").read_bytes(),
            )
        self.assertTrue(any(int(t["extra"]) and int(t["diedBoth"]) for t in before))
        for t in before:
            self.assertEqual(
                int(t["newDeath"]) - int(t["oldOnlyDeath"]), int(t["extraDeath"])
            )
            if not int(t["extra"]):
                self.assertEqual(t["receipt"], t["revision"])

    def test_all_paired_starts_and_unchanged_prior_handover(self):
        pop.verified()
        inputs = pop.rows("origins")
        records = pop.rows("receipts")
        self.assertEqual(len(records), 4 * len(inputs))
        originals = {t["receipt"]: t for t in records if t["mode"] == "first"}
        new = set()
        for v in records:
            prior = originals[v["receipt"]]
            if not prior["denAt"]:
                continue
            if prior["signed"] and int(prior["signed"]) <= int(prior["denAt"]):
                self.assertEqual(v["signed"], prior["signed"])
            if prior["cargo"] != v["cargo"]:
                new.add(int(v["cargo"]))
                self.assertGreater(
                    int(prior["signed"] or v["signed"]), int(prior["denAt"])
                )
        self.assertEqual(new, {0, 1})
        with TemporaryDirectory() as t:
            path = Path(t)
            for key, rows in zip(
                pop.CODE[2:], pop.summarize(inputs, records), strict=True
            ):
                name = save(path, key, rows, compress=key == "pairs")[0]
                self.assertEqual(
                    csv_bytes(path / name), csv_bytes(pop.PUBLIC / name), name
                )

    def test_turn_does_not_award_a_delivered_hostage(self):
        y = next(
            t
            for t in pop.rows("totals")
            if t["level"] == "2"
            and t["side"] == "full"
            and t["part"] == "all"
            and t["grid"] == "square"
            and t["mode"] == "first"
        )
        self.assertEqual(
            (F(y["n"]), F(y["saved"]), F(y["eventual"])), (512, 117, F(69, 2))
        )
        self.assertEqual(
            F(y["average"]), (F(y["cargo"]) * 75 + F(y["hostage"]) * 25) / 512
        )

    def test_direction_and_influence(self):
        impact.verified()
        report_data = impact.evaluate()
        with TemporaryDirectory() as t:
            for key, rows in report_data.items():
                file = save(Path(t), key, rows)[0]
                self.assertEqual(
                    (Path(t) / file).read_bytes(), (impact.PUBLIC / file).read_bytes()
                )
        effect = next(
            k
            for k in report_data["influence"]
            if k["level"] == "2"
            and k["test"] == "first-wait"
            and k["part"] == "all"
            and k["grid"] == "square"
        )
        self.assertEqual(effect["different"], 37)
        self.assertLess(effect["low"], 0)
        self.assertGreater(effect["high"], 0)
        self.assertEqual(F(effect["change"]), -F(125, 1024))
        self.assertTrue(
            all(
                t["deathNoEntry"] == 0
                for t in report_data["return"]
                if t["test"] == "more" and t["grid"] == "square" and t["part"] == "all"
            )
        )


if __name__ == "__main__":
    unittest.main()
