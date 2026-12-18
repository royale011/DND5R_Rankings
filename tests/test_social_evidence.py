"""Independent counts at the two social bottlenecks, including failed and unavailable actions."""

import csv
import json
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from unittest import TestCase

from strength.adventure import social_actions as talk
from strength.adventure import social_evidence as events
from strength.adventure import social_report as report
from strength.adventure import social_roster as cards
from strength.adventure.live_pilot import sha
from strength.storage import ROOT

DICE = range(1, 21)
REF = cards.actor([2] * len(cards.COLUMNS), [])
TEAM = (REF, *cards.companions(7), REF)
DROP = events.Mine(drop="prone")
DOUBT = talk.Visit(public_duty=False)
OUT = ROOT / "docs/work-notes/social-20261218"


def hand(*trained, rogue=0, silver=False, **scores):
    return cards.actor([scores.get(k, 2) for k in cards.COLUMNS], trained, rogue, silver)


class ConversationTest(TestCase):
    def test_not_mind_reading(self):
        c = talk.Conversation(heard_assessment=False)
        self.assertEqual(c.action("regular"), "none")
        for lead in (replace(c, envy=True), replace(c, priest_hostile=True)):
            self.assertEqual(lead.action("regular"), "ask-concern")
            self.assertEqual(talk.respond(TEAM, lead), 0)
            self.assertEqual(lead.answer(heard_doubt=True).action("regular"), "encourage")
            self.assertEqual(lead.answer(heard_doubt=True, confirmed=True).action("regular"), "remind-duty")
        with self.assertRaises(ValueError):
            c.answer(heard_doubt=True, confirmed=True)
        with self.assertRaises(ValueError):
            replace(c, rescue_confirmed=True)

    def test_own_and_shared_information(self):
        listener = talk.Conversation(heard_doubt=True)
        informed = replace(listener, heard_responsibility=True)
        self.assertEqual(talk.respond(TEAM, listener), F(9, 20))
        self.assertEqual(talk.respond(TEAM, informed), 1)
        self.assertEqual(talk.respond(TEAM, informed, policy="check"), F(9, 20))
        for c in (replace(informed, present=False), replace(informed, after_library=False)):
            self.assertEqual(talk.respond(TEAM, c), 0)
        self.assertEqual(talk.first_contact(TEAM, talk.Visit()), 1)
        self.assertEqual(talk.first_contact(TEAM, DOUBT), F(9, 20))
        self.assertEqual(talk.first_contact(TEAM, talk.Visit(attends=False)), 0)

    def test_feedback_matters(self):
        prompt = replace(DOUBT, heard_assessment=False)
        self.assertEqual(talk.first_contact(TEAM, prompt), 0)
        hit = F(sum(a + 2 >= 15 or b + 2 >= 14 for a, b in product(DICE, repeat=2)), 400)
        self.assertEqual(hit, F(67, 100))
        self.assertEqual(talk.first_contact(TEAM, replace(prompt, followup="confirmed")), hit)
        self.assertEqual(talk.first_contact(TEAM, replace(prompt, followup="doubt")), hit * F(9, 20))

    def test_doubt_first_then_verified_reply(self):
        c = replace(DOUBT, followup="confirmed")
        self.assertEqual(talk.first_contact(TEAM, c), F(67, 100) + F(33, 100) * F(9, 20))

    def test_leadership_requires_result(self):
        with self.assertRaises(ValueError):
            replace(DOUBT, leadership="completed")
        expert = replace(DOUBT, policy="experienced")
        self.assertEqual(talk.first_contact(TEAM, replace(expert, leadership="declined")), F(9, 20))
        self.assertEqual(talk.first_contact(TEAM, replace(expert, leadership="completed")), 1)
        self.assertEqual(talk.first_contact(TEAM, expert), F(9, 20))

    def test_scholar_two_prompts_one_reply(self):
        early = talk.early_admission(TEAM)
        self.assertEqual((early["noticed"], early["slip"]), (F(9, 20), F(11, 20)))
        self.assertEqual(early["admitted"], 1)
        self.assertEqual(talk.early_admission(TEAM, hears=False)["admitted"], F(9, 20))
        self.assertEqual(talk.early_admission(TEAM, roleplay=False)["admitted"], F(7, 20))
        for k in ("can_press", "insist", "present"):
            self.assertEqual(talk.early_admission(TEAM, **{k: False})["admitted"], 0)


class GoldTest(TestCase):
    def test_copy_before_eviction(self):
        self.assertEqual(
            events.take_page(recognized=True, reason=True, order="take", clean=False),
            {"hasPage": True, "dismissed": True},
        )
        reader = (hand("Arcana"), *TEAM[1:])
        get = events.Library("take")
        for party, scene in (
            (TEAM, get),
            (reader, replace(get, order="press-first")),
            (reader, replace(get, rumor=False, scorpions=False, alley=False)),
        ):
            self.assertEqual(events.library(party, scene)["page"], 0)
        brief = events.library(reader, replace(get, page_minutes=14))
        self.assertEqual((brief["page"], brief["dismissed"], brief["understood"]), (1, F(8, 20), 0))
        self.assertEqual(events.library(reader, get)["understood"], F(9, 20))
        self.assertEqual(events.gold(reader, desk=replace(get, matching=False))["admission"], 0)

    def test_copy_requires_actual_event(self):
        self.assertEqual(events.paper(TEAM, events.Mine()), 0)
        with self.assertRaises(ValueError):
            events.Mine(saw_recovery=True)
        self.assertEqual(events.paper(TEAM, replace(DROP, take_from_person=True)), F(14, 20))
        self.assertEqual(events.paper(TEAM, replace(DROP, saw_recovery=True)), F(14, 20))
        self.assertEqual(
            events.paper(TEAM, replace(DROP, saw_recovery=True, take_from_person=True)), F(17, 20)
        )
        self.assertEqual(events.paper(TEAM, replace(DROP, all_observe=True)), 1 - F(9 * 10 * 6 * 9, 20**4))

    def test_noticed_but_too_far(self):
        far = replace(DROP, reachable=False)
        self.assertEqual(events.notice(TEAM, far), F(14, 20))
        self.assertEqual(events.paper(TEAM, far), 0)
        self.assertEqual(events.paper(TEAM, replace(far, saw_recovery=True, take_from_person=True)), F(1, 2))
        self.assertEqual(events.gold(TEAM, scene=far)["record"], 0)

    def test_witness_and_disposal(self):
        missed = events.gold(TEAM, scene=replace(DROP, keep_copy=False))
        self.assertEqual(missed["matched"], 0)
        self.assertEqual(missed["pointed"], F(11, 20))
        self.assertEqual(missed["found"] + missed["pointed"], 1)
        no = events.gold(TEAM, scene=replace(DROP, survivor=False))
        self.assertEqual(no["pointed"], 0)
        self.assertEqual(no["runes"], F(9, 20))
        with self.assertRaises(ValueError):
            replace(DROP, account="verified", survivor=False)

    def test_no_free_evidence(self):
        game = events.Case(
            cave=True,
            priest_page=False,
            prince_copy=False,
            admission=True,
            attack=True,
            miner_link=True,
            verified=False,
        )
        self.assertFalse(game.routes()["record"])
        self.assertTrue(replace(game, verified=True).routes()["record"])
        for k in ("attack", "miner_link", "cave", "admission"):
            self.assertFalse(replace(game, verified=True, **{k: False}).routes()["record"])
        self.assertTrue(replace(game, priest_page=True).routes()["record"])
        self.assertTrue(replace(game, prince_copy=True).routes()["record"])
        self.assertTrue(replace(game, prince_copy=True, priest_page=True, admission=False).routes()["record"])
        self.assertFalse(replace(game, prince_copy=True, admission=False).routes()["record"])
        self.assertEqual(events.gold(TEAM)["record"], 0)
        self.assertEqual(events.gold(TEAM, scene=events.Mine(account="requested"))["record"], 0)
        self.assertEqual(events.gold(TEAM, scene=events.Mine(account="verified"))["record"], F(279, 400))

    def test_end_to_end_count(self):
        # The same fixed speaker talks before the rolls. No special treatment of natural 1 or 20.
        full = events.gold(TEAM, scene=DROP)
        plain = events.gold(TEAM, DOUBT, scene=DROP)
        self.assertEqual(
            full["admission"],
            F(sum(d + 5 >= 12 and max(a, b) + 2 >= 14 for d, a, b in product(DICE, repeat=3)), 20**3),
        )
        self.assertEqual(
            plain["admission"],
            F(
                sum(
                    d + 5 >= 12 and (max(a, b) + 2 >= 14 if c + 2 >= 14 else a + 2 >= 14 and f + 2 >= 12)
                    for c, d, a, b, f in product(DICE, repeat=5)
                ),
                20**5,
            ),
        )
        self.assertLess(plain["record"], plain["believed"])
        self.assertEqual(events.gold(TEAM, scene=replace(DROP, can_press=False))["admission"], 0)
        self.assertEqual(
            events.gold(TEAM, scene=replace(DROP, prince_present=False))["admission"],
            events.gold(TEAM, talk.Visit(attends=False), scene=DROP)["admission"],
        )

    def test_directed_reversal(self):
        rogue = (hand("Perception", "Persuasion", rogue=7, Perception=7, Persuasion=3), *TEAM[1:])
        good = replace(DROP, account="verified")
        old, new = events.gold(rogue, scene=DROP), events.gold(rogue, scene=good)
        self.assertEqual(old["record"], F(3, 4))
        self.assertEqual(old["record"], new["record"])
        self.assertEqual(old["record"] - events.gold(TEAM, scene=DROP)["record"], F(1047, 4000))
        self.assertEqual(new["record"] - events.gold(TEAM, scene=good)["record"], F(21, 400))


class DynastyTest(TestCase):
    def test_countermeasure_not_just_recognition(self):
        report = events.open_cabinet(identified=True, disarmed=False, save=17)
        self.assertEqual(report["incapacitated_rounds"], 10)
        with self.assertRaises(ValueError):
            events.open_cabinet(identified=True, disarmed=False, save=None)
        self.assertEqual(
            events.open_cabinet(identified=False, disarmed=False, save=18)["incapacitated_rounds"], 0
        )
        self.assertEqual(events.Custody(potions=report["potions"]).items(False), ("potion",) * 3)

    def test_dragon_is_not_alchemist(self):
        self.assertTrue(events.release_dragon(key=True, tools=False, check=None))
        self.assertFalse(events.release_dragon(key=False, tools=False, check=None))
        self.assertFalse(events.release_dragon(key=False, tools=True, check=17))
        self.assertTrue(events.release_dragon(key=False, tools=True, check=18))
        empty = events.dynasty(TEAM, events.Custody(shelves=False))
        self.assertEqual(empty["accepted"], 0)
        with self.assertRaises(ValueError):
            events.Custody(shelves=False).items(True)

    def test_insist_is_not_a_full_confession(self):
        handover = events.Custody(3, 4, shelves=False)
        r = events.dynasty(TEAM, handover)
        self.assertEqual((r["admitted"], r["full"], r["appeal"]), (1, F(1, 4), F(3, 4)))
        self.assertEqual(r["accepted"], F(29, 80))
        self.assertEqual(r["accepted"], events.dynasty(TEAM, handover, roleplay=False)["accepted"])
        self.assertEqual(events.dynasty(TEAM, replace(handover, spy=False))["accepted"], F(3, 20))
        self.assertEqual(events.dynasty(TEAM, replace(handover, alchemist=True))["full"], 0)
        self.assertEqual(events.dynasty(TEAM, replace(handover, alchemist=True))["accepted"], 1)

    def test_shelves_to_audience(self):
        base = events.Custody(1, 1)
        trial = events.dynasty(TEAM, base)
        self.assertEqual(
            trial["accepted"],
            F(sum(i + 2 >= 12 or s + 2 >= 18 or a + 2 >= 20 for i, s, a in product(DICE, repeat=3)), 20**3),
        )
        self.assertEqual(trial["accepted"] + trial["other_appeal_open"], 1)
        lost = events.dynasty(TEAM, replace(base, papers_retained=False))
        self.assertEqual(lost["documents"], F(11, 20))
        self.assertEqual(lost["accepted"], F(29, 80))
        self.assertEqual(lost["kept"], 0)
        self.assertEqual(events.dynasty(TEAM, replace(base, local=True))["accepted"], trial["accepted"])
        with self.assertRaises(ValueError):
            events.Custody(4)

    def test_help_requires_second_proficiency(self):
        investigator = hand("Investigation", Investigation=5)
        help_ok = events.Custody(1, 1, help_search=True)
        single = events.dynasty((investigator, REF), help_ok)
        duo = events.dynasty((investigator, hand("Investigation")), help_ok)
        self.assertEqual(single["documents"], F(14, 20))
        self.assertEqual(duo["documents"], 1 - F(6, 20) ** 2)


class RosterTest(TestCase):
    def test_class_level_and_skill_eligibility(self):
        for level, minimum in ((6, 1), (7, 10)):
            c = hand("Tools", "Persuasion", rogue=level)
            self.assertEqual(c["Persuasion"].floor, minimum)
            self.assertFalse(c["Sleight"].trained)
            self.assertEqual(c["Sleight"].floor, 1)
        silver = hand("Intimidation", silver=True)
        self.assertEqual((silver["Intimidation"].floor, silver["Persuasion"].floor), (1, 10))
        self.assertFalse(cards.companions(7)[1]["Sleight"].trained)
        self.assertEqual(cards.companions(13)[1]["Perception"].modifier, 7)

    def test_exchange_pays_for_the_proficiency(self):
        before = hand("Persuasion", Persuasion=3, Religion=1)
        after = report.exchange(before, "Cleric", "Persuasion", "Religion")
        self.assertFalse(after["Persuasion"].trained)
        self.assertTrue(after["Religion"].trained)
        self.assertEqual(after["Persuasion"].modifier, 0)
        self.assertEqual(after["Religion"].modifier, 4)
        bard = report.exchange(hand("Deception", Deception=7, Arcana=1), "Bard", "Deception", "Arcana")
        self.assertEqual((bard["Deception"].modifier, bard["Arcana"].modifier), (5, 3))
        with self.assertRaises(ValueError):
            report.exchange(after, "Cleric", "Persuasion", "Religion")

    def test_refuse_mixed_input(self):
        with self.assertRaises(ValueError):
            report.verify([])
        with self.assertRaises(ValueError):
            cards.families([])
        with self.assertRaises(ValueError):
            cards.actor([0] * 13, [])
        with self.assertRaises(ValueError):
            cards.original([(1, ({}, {}))])
        with self.assertRaises(ValueError):
            events.Mine(survivor=None)


class ArchiveTest(TestCase):
    def test_source_and_output(self):
        audit = json.loads((OUT / "audit.json").read_bytes())
        report.sources(json.loads(report.PINS.read_bytes()))
        self.assertEqual(sha(report.PINS.read_bytes()), audit["source"])
        for name, h in audit["code"].items():
            self.assertEqual(sha((report.HERE / name).read_bytes()), h)
        for name, (n, h) in audit["files"].items():
            self.assertEqual(sha((OUT / name).read_bytes()), h)
            with (OUT / name).open(encoding="utf8") as f:
                self.assertEqual(sum(1 for _ in csv.DictReader(f)), n)

    def test_archive_probabilities(self):
        for name, n in [("gold", 1136), ("dynasty", 1096)]:
            with (OUT / (name + ".csv")).open(encoding="utf8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), n)
            self.assertEqual(len({(r["anchor"], r["identity"], r["variant"]) for r in rows}), n)
            refs = {r["anchor"]: r for r in rows if r["role"] == "replacement"}
            self.assertEqual(set(refs), set(report.FOURTH))
            self.assertEqual(sum(r["role"] == "build" for r in rows), 20)
            for r in rows:
                for col in [k for k in r if k.endswith("Net")]:
                    field = col[:-3]
                    self.assertAlmostEqual(
                        float(r[col]), float(r[field]) - float(refs[r["anchor"]][field]), delta=0.0000016
                    )
                if name == "gold":
                    self.assertEqual(r["private"], r["requested"])
                    self.assertEqual(r["private"], r["paperAndAdmission"])
                    self.assertEqual(r["diceOnly"], r["doubtful"])
                    self.assertEqual(r["doubtful"], r["declinedLead"])
                    self.assertEqual(r["paperAndAdmission"], r["completedLead"])
                    self.assertGreaterEqual(float(r["verified"]), float(r["private"]))
                    self.assertGreaterEqual(float(r["bothPrivate"]), float(r["both"]))
                    self.assertGreaterEqual(float(r["bothVerified"]), float(r["bothPrivate"]))
                else:
                    self.assertEqual(r["admitted"], "100")
                    self.assertEqual(r["alchemist"], "100")
                    self.assertEqual(r["noticeWithoutSlip"], r["noticed"])
                    self.assertAlmostEqual(
                        float(r["twoPlusSearch"]) + float(r["afterDenialOpen"]), 100, places=5
                    )
