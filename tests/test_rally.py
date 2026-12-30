"""Observers get a real position and their own action budget."""

import csv
import gzip
import json
from collections import Counter
from dataclasses import replace
from fractions import Fraction
from unittest import TestCase
from unittest.mock import patch

from test_roles import INFO, card

from strength.adventure import rally_handoff as field
from strength.adventure import rally_knowledge as policy
from strength.adventure import rally_report as report
from strength.adventure import rally_response as response
from strength.adventure import rally_trials as trials
from strength.adventure.grid_policy import RangeConflict
from strength.adventure.live_pilot import sha
from strength.adventure.relay_profile import key


class Facts(TestCase):
    def setUp(self):
        self.people = (1, 2, 3)
        self.tracker = policy.Secrets(True, ("Mercy", "Kalyth"))

    def test_hollow_is_not_a_guard_count_or_activation_clock(self):
        _, h = policy.Secrets().share(self.people, hollow=True)
        self.assertTrue(h.rumor and h.hollow)
        self.assertFalse(h.defends or h.countdown or h.warning)
        self.assertFalse(any(hasattr(h, t) for t in ("initiative", "count", "hp", "hidden", "dc", "turn")))

    def test_friendship_and_consent_are_distinct(self):
        s, h = self.tracker.share(self.people, friends=True)
        self.assertEqual(s, self.tracker)
        self.assertTrue(h.warning and h.countdown)
        self.assertFalse(h.grants or h.spent)

    def test_one_secret_two_people(self):
        a, x = self.tracker.share(self.people, (1,))
        b, y = self.tracker.share(self.people, (1, 3))
        self.assertEqual(a, b)
        self.assertEqual(b.used, ("Kalyth",))
        self.assertEqual(x.grants, y.grants)
        self.assertEqual(x.grants, self.people)
        self.assertFalse(x.warning)
        self.assertTrue(y.warning)
        self.assertEqual(y.spent, 1)
        c, _ = b.share(self.people, (1, 2, 3))
        with self.assertRaises(ValueError):
            c.share(self.people, (1,))

    def test_no_imaginary_currency_or_remote_speaker(self):
        for args in [(1, 1), (1, 0)]:
            with self.assertRaises(ValueError):
                self.tracker.share(self.people, args)
        with self.assertRaises(ValueError):
            policy.Secrets().share(self.people, (2,))
        with self.assertRaises(ValueError):
            policy.Secrets(True, ("Mercy", "Mercy"))

    def test_no_free_warning_for_a_lone_survivor(self):
        a = trials.contact("twoSecrets", (0,), False)
        self.assertFalse(a.warning)
        self.assertEqual(a.spent, 1)

    def test_trust_does_not_predict_enemy_initiative(self):
        a = policy.Ally(0, 30, False, False, True, False, False, True, False, True, 90)
        b = replace(a, seat=1)
        self.assertEqual(policy.plan(policy.Brief(), (a, b), 0, b, 1, confirmed=True), "signal")
        self.assertEqual(policy.plan(policy.Brief(), (a, b), 0, b, 1, confirmed=False), "pair")
        self.assertEqual(policy.plan(policy.Brief(), (a, b), 0, b, 2, confirmed=True), "pair")
        self.assertEqual(policy.plan(policy.Brief(hollow=True), (a, b), 0, b, 1, confirmed=True), "pair")
        self.assertEqual(
            policy.plan(trials.contact("friend", (0, 1), False), (a, b), 0, b, 1, confirmed=True), "together"
        )

    def test_choose_a_partner_before_the_roll(self):
        a = policy.Ally(0, 30, False, False, False, True, False, True, False, True, 100)
        b = replace(a, seat=1, hp=90, climb=True, speed=40)
        c = replace(a, seat=2, hp=60, lay=True)
        self.assertEqual(policy.partner((a, b, c), 3, "common", {0: 0, 1: 0, 2: 0}), a)
        self.assertEqual(policy.partner((a, b, c), 3, "familiar", {0: 0, 1: 0, 2: 0}), b)
        self.assertEqual(policy.partner((a, b, c), 3, "rehearsed", {0: 0, 1: 0, 2: 0}), c)
        self.assertEqual((policy.ETA(b, 0), policy.ETA(b, 0, prone=True)), (1, 2))
        self.assertIsNone(policy.ETA(replace(b, conscious=False), 0))

    def test_cues_do_not_assume_distress(self):
        self.assertFalse(response.cue("call", 1, heard=False, requested=False))
        self.assertTrue(response.cue("call", 1, heard=False, requested=True))
        self.assertFalse(response.cue("clash", 1, heard=False, requested=True))
        self.assertTrue(response.cue("call", 2, heard=False, requested=False))


class Handoff(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps, cls.primary = field.checked()

    def setUp(self):
        cards = tuple(
            card(name, spells=("Cure Wounds",) if i == 1 else (), slots=(1,) if i == 1 else ())
            for i, name in enumerate(("Fighter", "Cleric", "Wizard", "Rogue"))
        )
        g = response.Signal(
            cards, {key(h): INFO for h in cards}, "square", 407, self.maps["square"], 0, "ordinary"
        )
        g.shaft = list(g.shaft)
        g.lead = 0
        g.observer = 1
        g.ready_below = True
        g.track = Counter()
        g.events = []
        self.g = g
        self.h = g.party[1]
        self.lead = g.party[0]
        for q in g.party[2:]:
            q.active = False
        self.h.pos = [5, 5, 70]
        g.tick = g.turn = g.rng.round = 1
        g.holding = 0
        g.loose = False
        g.line = 1
        g.knot = g.holding_line = True
        g.owner = 1

    def test_not_visible_through_floor(self):
        self.assertFalse(self.g.sight(self.h, self.lead, 60))
        self.h.pos = [5, 5, 85]
        self.assertTrue(self.g.sight(self.h, self.lead, 5))

    def test_may_cross_ally(self):
        self.lead.pos = [5, 0, 85]
        self.assertEqual(self.g.landing(self.h), [5, 5, 85])
        self.assertEqual(self.g.track["passedAlly"], 1)

    def test_cannot_stop_on_ally(self):
        g = self.g
        g.lead = 2
        self.lead.active = False
        q = g.party[2]
        q.active = True
        q.pos = [5, 5, 85]
        self.assertEqual(g.landing(self.h), [0, 5, 85])
        self.assertEqual(g.shaft[1]["start"], [0, 5, 85])
        self.assertEqual(g.track["steppedAside"], 1)
        self.assertEqual(g.shaft[2]["start"], [-5, 10, 85])

    def test_touch_requires_an_unspent_action(self):
        g = self.g
        self.lead.life.harm(self.lead.hp)
        self.h.speed = 30
        g.attend(self.h)
        self.assertFalse(self.h.main or self.h.used)
        self.assertEqual(g.track["sawDown"], 1)
        self.assertEqual(g.track["couldAct"], 0)
        self.assertTrue(self.lead.life.dying)

    def test_quick_climber_pays_to_restore(self):
        self.lead.life.harm(self.lead.hp)
        self.h.h = self.h.h._replace(climbing=True)
        self.h.speed = 40
        self.g.attend(self.h)
        self.assertEqual(self.h.used, [("Cure Wounds", 1)])
        self.assertTrue(self.lead.hp and self.lead.life.prone)
        self.assertEqual(self.g.track["firstLift"], 1)

    def test_no_spare_turn_when_late(self):
        self.g.alarm = 2
        self.g.attend(self.h)
        self.assertFalse(self.h.main)
        self.assertEqual(self.h.pos, [5, 5, 70])
        self.assertEqual(self.g.track["arrived"], 0)

    def test_failed_budget_not_an_extra_turn(self):
        self.h.speed = 20
        self.h.life.prone = True
        self.assertFalse(field.pay_ascent(self.h))
        self.assertFalse(self.h.life.prone)

    def test_fallback_must_cover_the_entire_grid(self):
        self.assertEqual(self.primary["primary"], "square")
        original = field.verify

        def broken(mode, k, r):
            if mode == "square":
                raise RangeConflict("price")
            original(mode, k, r)

        with patch.object(field, "verify", broken):
            maps, check = field.checked()
            self.assertEqual((list(maps), check["primary"]), (["alternating"], "alternating"))
        with (
            patch.object(field, "verify", side_effect=RangeConflict("both")),
            self.assertRaises(RangeConflict),
        ):
            field.checked()


DATA = report.ROOT / "docs/work-notes/rally-20261219"


def read(name):
    plain = DATA / (name + ".csv")
    with (
        plain.open(encoding="utf-8-sig")
        if plain.exists()
        else gzip.open(str(plain) + ".gz", "rt", encoding="utf-8-sig")
    ) as fp:
        return list(csv.DictReader(fp))


class Receipts(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = json.loads((DATA / "audit.json").read_bytes())
        cls.paths = read("paths")
        cls.key = {(r["sample"], r["mode"], r["plan"], r["policy"], r["path"]): r for r in cls.paths}

    def test_signed_sources(self):
        self.assertFalse(self.audit["formal"] or self.audit["weightsChanged"])
        self.assertEqual(self.audit["sources"], sha(report.PINS.read_bytes()))
        self.assertEqual(len(report.verify()["objects"]), 40)
        self.assertEqual(
            self.audit["code"], {p.name: sha(p.read_bytes()) for p in report.HERE.glob("rally_*.py")}
        )
        self.assertEqual(self.audit["maps"], {"primary": "square", "quarantined": {}})
        self.assertTrue(all(not v["priorDifferences"] for v in self.audit["series"].values()))

    def test_complete_tables(self):
        for f, n, h in self.audit["files"]:
            self.assertEqual(sha((DATA / f).read_bytes()), h)
            self.assertEqual(len(read(f.split(".")[0])), n)
        self.assertEqual(len(trials.FIELDS), len(set(trials.FIELDS)))
        self.assertEqual(len(self.key), len(self.paths))
        self.assertEqual(len(self.key), 2 * 2 * 3 * 12 * len(report.TREATMENTS))
        for r in self.paths:
            self.assertEqual(int(r["n"]), self.audit["series"][r["sample"]]["count"])
            self.assertEqual(sum(int(r[k]) for k in ("dead", "outside", "unresolved")), 4 * int(r["n"]))
            self.assertEqual(int(r["outside"]), int(r["selfSafe"]) + int(r["otherSafe"]))
            self.assertLessEqual(int(r["returned"]), int(r["delivered"]))
            self.assertEqual(int(r["present"]), sum(int(r["chose_" + k]) for k in trials.TAGS))

    def test_life_history_is_not_an_extra_person(self):
        for r in self.paths:
            v = [int(r[k]) for k in ("firstLift", "couldAct", "sawDown", "checked", "activated", "posted")]
            self.assertEqual(v, sorted(v))
            self.assertLessEqual(int(r["everHelped"]), int(r["rescued"]))
            self.assertLessEqual(int(r["postSafe"]) + int(r["postDeath"]), int(r["everHelped"]))
            self.assertLessEqual(int(r["actedAfter"]), int(r["everHelped"]))
            self.assertLessEqual(int(r["shared"]), int(r["present"]))
            if r["policy"] in ("friend", "twoSecrets"):
                self.assertEqual(int(r["posted"]), 0)

    def test_fully_matched_posts(self):
        sizes = {}
        for v in read("posted"):
            key = tuple(v[k] for k in ("sample", "mode", "plan", "path"))
            self.assertEqual(sizes.setdefault(key, int(v["n"])), int(v["n"]))
            for k in ("lead", "buddy"):
                self.assertLessEqual(int(v[k + "Death"]) + int(v[k + "Outside"]), int(v["n"]))
        self.assertEqual(sum(sizes.values()), self.audit["effective"])

    def test_bounded_decisions_do_not_promote_a_tier_to_perfect_play(self):
        levels = read("levels")
        self.assertEqual(len(levels), 60)
        for r in levels:
            self.assertTrue(0 <= float(r["prone"]) <= float(r["normal"]) <= float(r["able"]) <= 100)
        fixed = {int(r["level"]): r for r in levels if r["habit"] == "familiar"}
        self.assertAlmostEqual(float(fixed[5]["normal"]), 20200 / 286)
        self.assertAlmostEqual(float(fixed[6]["normal"]), 23000 / 286)
        # Of 286 triples, 202 contain a bonus-action response.
        # The otherwise fast Ranger displaces a Paladin in half of
        # the 8 tied teams containing both and no healing-word user.
        self.assertAlmostEqual(float(fixed[6]["prone"]), 19800 / 286)
        planned = next(r for r in levels if r["habit"] == "rehearsed" and r["level"] == "6")
        self.assertAlmostEqual(float(planned["prone"]), 20200 / 286)
        for r in read("limits"):
            self.assertAlmostEqual(
                float(Fraction(int(r["numerator"]), int(r["denominator"])) * 100), float(r["rate"])
            )

    def test_predeclared_path_weights(self):
        weights = {r["path"]: Fraction(r["share"]) for r in read("weights")}
        for r in read("net"):
            k = tuple(r[x] for x in ("sample", "mode", "plan", "policy"))
            self.assertLessEqual(float(r["low"]), float(r["net"]))
            self.assertLessEqual(float(r["net"]), float(r["high"]))
            if r["metric"] != "delivered":
                continue
            ref = int(self.key[(*k, "Ref")]["delivered"])
            total = sum(
                (int(self.key[(*k, name)]["delivered"]) - ref) * w
                for name, w in weights.items()
                if name.startswith(r["identity"] + "/")
            )
            self.assertEqual(total * 100 / int(r["n"]), Fraction(int(r["numerator"]), int(r["denominator"])))

    def test_reversals_are_actual_paired_sign_changes(self):
        reverse = read("opposite")
        self.assertEqual(self.audit["opposite"], len(reverse))
        self.assertEqual(self.audit["both"], sum(int(r["both"]) for r in reverse))
        self.assertEqual(
            sum(int(r["n"]) for r in read("history") if r["scope"].startswith("secure-rally-")),
            self.audit["reversalChecks"],
        )
        for r in reverse:
            self.assertLess((int(r["first"]) + int(r["second"])) * int(r["net"]), 0)

    def test_export_has_every_offered_policy(self):
        import re

        from strength.rally_view import dataset

        markup = (report.ROOT / "strength/weight-preview/page.html").read_text()
        cases = dataset()

        def options(field):
            section = markup.split(f'id="rally-{field}">', 1)[1].split("</select>", 1)[0]
            return set(re.findall('<option value="([^"]+)"', section))

        self.assertEqual(len(cases), 12)
        for label, block in cases.items():
            for selector, option in zip(("sample", "mode", "plan"), label.split("/"), strict=True):
                self.assertIn(option, options(selector))
            self.assertEqual(set(block), options("policy") | {"together"})
            self.assertEqual(len({r["team"]["n"] for r in block.values()}), 1)
            for r in block.values():
                self.assertEqual(set(r["point"]), options("metric"))

    def test_own_turn_and_info_constraints_on_appeal(self):
        base = {
            "awake": True,
            "silenced": False,
            "above": True,
            "injured": False,
            "checked": False,
            "displaced": True,
            "policy": "distress",
        }
        self.assertFalse(response.ask_for_help(**base))
        for used in ({"checked": True}, {"injured": True}, {"displaced": False}):
            self.assertTrue(response.ask_for_help(**(base | used)))
        for missing in ({"awake": False}, {"above": False}, {"silenced": True}):
            self.assertFalse(response.ask_for_help(**(base | {"injured": True} | missing)))
        self.assertTrue(response.cue("distress", 1, heard=True, requested=False))
        self.assertFalse(response.cue("quietCall", 1, heard=True, requested=False))
        self.assertTrue(response.cue("quietCall", 1, heard=False, requested=True))

    def test_fallback_does_not_look_at_the_result(self):
        from strength.adventure.rally_condition import choice

        self.assertEqual(choice(True, False, 2, 2), "quietCall")
        self.assertEqual(choice(False, True, 3, 2), "fitGroup")
        self.assertEqual(choice(False, True, 2, 1), "solo")
        self.assertEqual(choice(False, False, 2, 1), "together")
        with self.assertRaises(ValueError):
            choice(False, False, 1, 1)

    def test_health_comparison_keeps_all_previously_ineligible_openings(self):
        changes = Counter()
        population = 0
        for r in read("condition"):
            k = r["sample"], r["mode"], r["plan"], r["path"]
            if r["policy"] in ("check", "quietCall"):
                sign = 1 if r["policy"] == "check" else -1
                if sign == 1:
                    population += int(r["n"])
                for metric in ("dead", "outside", "delivered", "returned"):
                    changes[k, metric] += sign * int(r[metric])
                if r["choice"] == "quietCall":
                    self.assertEqual(int(r["hurt"]), 0)
        self.assertEqual(population, self.audit["effective"])
        for r in read("conditionPaths"):
            k = r["sample"], r["mode"], r["plan"], r["path"]
            earlier = self.key[(*k[:3], "quietCall", k[3])]
            self.assertEqual(r["n"], earlier["n"])
            for metric in ("dead", "outside", "delivered", "returned"):
                self.assertEqual(int(r[metric]) - int(earlier[metric]), changes[k, metric])
