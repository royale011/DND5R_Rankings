import csv
import json
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from unittest import TestCase

from strength.adventure import dynasty_contact as signal
from strength.adventure import dynasty_evidence as palace
from strength.adventure import dynasty_exit as escape
from strength.adventure import goldwarren_floor as floor
from strength.adventure import goldwarren_inquiry as inquiry
from strength.adventure import goldwarren_routes as route
from strength.adventure import grid_policy, inquiry_paths, inquiry_report
from strength.adventure.inquiry_cards import Seat, other_seats
from strength.adventure.live_pilot import sha
from strength.adventure.social_roster import COLUMNS, actor
from strength.storage import ROOT

PUBLIC = ROOT / "docs/work-notes/inquiry-20261218"
REF = Seat(actor([2] * 16, ()), 30, 2, 1, 2)
NEAR = (REF, *other_seats(7), REF)
LATE = (REF, *other_seats(13), REF)
PRIVATE = inquiry.Brief(True, False, False, True, True, True)
PAPER = replace(PRIVATE, prince_copy=True)
RIDER = signal.Reader("listed", F(1))
NONE = signal.Reader("unresolved", None)


def hear(case=PRIVATE, meeting=route.OPEN, support=True, answer=None):
    return inquiry.decide(
        case, meeting.window, meeting.witness, meeting.examiner, simbon=support, refuted=answer
    )


class Verification(TestCase):
    def test_own_and_authorized_return(self):
        arms = route.timelines()
        for k, end in (("self", 32), ("delegate", 34), ("busy", 48), ("ready", 5)):
            r = hear(meeting=arms[k])
            self.assertTrue(r.held)
            self.assertEqual((r.receipt.received, r.hearing), (end, end))
        late = replace(route.OPEN, witness=replace(route.WAIT, ready=1700))
        self.assertEqual(hear(meeting=late).hearing, 1704)

    def test_no_information_from_the_future(self):
        orders = [
            hear(meeting=route.timelines()[k]) for k in ("delegate", "pending", "disagrees", "messageLost")
        ]
        self.assertEqual({o.action for o in orders}, {"confirm"})
        self.assertEqual([o.result for o in orders], ["detained", "awaiting", "awaiting", "awaiting"])
        self.assertIsNone(orders[-1].receipt.received)
        self.assertFalse(orders[2].receipt.valid)

        def run(k):
            return route.resolve(NEAR, route.timelines()[k], floor.Floor(), feet=0)

        self.assertEqual(run("delegate")["requested"], run("disagrees")["requested"])
        self.assertEqual(run("disagrees")["detained"], 0)

    def test_cutoff_and_departure_are_different(self):
        a = route.timelines()
        for k in ("delegate32", "busy34", "gone34"):
            self.assertEqual(hear(meeting=a[k]).result, "closed")
        for k in ("delegate34", "own32", "gone35"):
            self.assertTrue(hear(meeting=a[k]).held)
        self.assertTrue(hear(meeting=replace(route.OPEN, window=inquiry.Window(report=10, deadline=34))).held)
        self.assertFalse(hear(PAPER, replace(route.OPEN, window=inquiry.Window(report=11, deadline=10))).held)

    def test_authority_and_actual_testimony(self):
        for agent in (
            None,
            replace(route.AIDE, who="party"),
            replace(route.AIDE, authorized=False),
            replace(route.AIDE, trusted=False),
            replace(route.AIDE, released=33),
            replace(route.AIDE, delivered=False),
            replace(route.AIDE, available=None),
        ):
            self.assertTrue(hear(meeting=replace(route.OPEN, examiner=agent)).open_issue)
        for miner in (
            None,
            replace(route.WAIT, ready=None),
            replace(route.WAIT, saw_drawing=False),
            replace(route.WAIT, describes_suspect=False),
            replace(route.WAIT, until=31),
        ):
            self.assertFalse(hear(meeting=replace(route.OPEN, witness=miner)).held)
        for k in ("admission", "miner_link", "cave", "attack"):
            self.assertEqual(hear(replace(PRIVATE, **{k: False})).action, "lead")

    def test_no_unnecessary_wait_or_second_defense(self):
        for scene in route.timelines().values():
            self.assertEqual(hear(PAPER, scene).hearing, 0)
            self.assertEqual(hear(PAPER, scene, False, False).result, "left")
        self.assertEqual(hear(replace(PAPER, admission=False, priest_page=True)).hearing, 0)
        with self.assertRaises(ValueError):
            hear(PAPER, support=False)

    def test_direct_branch_and_wait(self):
        ordinary = route.resolve(NEAR, route.OPEN, route.PANEL, feet=10)
        checks = range(1, 21)
        verified = F(
            sum(
                not (d + 1 < 16 and e + 5 >= 12) and max(a, b) + 2 >= 14
                for a, b, d, e in product(checks, repeat=4)
            ),
            20**4,
        )
        self.assertEqual(ordinary["verified"], verified)
        self.assertEqual(ordinary["detained"], F(279, 400))
        self.assertEqual(ordinary["delay"], verified * 34)
        self.assertEqual(ordinary["delay"] / ordinary["detained"], F(1734, 100))
        self.assertEqual(
            ordinary["detained"], route.resolve(NEAR, route.OPEN, floor.Floor(), feet=10)["detained"]
        )
        self.assertEqual(route.resolve(NEAR, route.PRIVATE, route.PANEL, feet=10)["detained"], F("0.341775"))

    def test_no_attitude_stacking(self):
        result = route.survey(NEAR, 10, 30, 35)
        self.assertEqual(result["friendly"], result["supported"])
        self.assertEqual(result["hostile"], F(9, 20))
        self.assertEqual(result["doubt"], F("0.561375"))
        self.assertLess(result["plainDoubt"], result["doubt"])

    def test_invalid_clock(self):
        for k in (-1, 1.0, True):
            with self.assertRaises(ValueError):
                inquiry.Window(deadline=k)
            with self.assertRaises(ValueError):
                replace(route.WAIT, ready=k)
        with self.assertRaises(ValueError):
            replace(route.AIDE, interview=0)


class Retrieve(TestCase):
    def test_prone_is_not_grappled(self):
        self.assertEqual(floor.dropped(route.PANEL), F(7, 10))
        for scene in (
            floor.Floor("none"),
            floor.Floor("grapple"),
            replace(route.PANEL, operator=True),
            replace(route.PANEL, on_table=False),
        ):
            self.assertEqual(floor.dropped(scene), 0)
        self.assertEqual(floor.shake(1, legs=8), F(49, 100))

    def test_interaction_payments(self):
        self.assertEqual(floor.move(route.PANEL, 35, 30), "miss")
        self.assertEqual(floor.move(replace(route.PANEL, spare_action=True), 35, 30), "dash")
        self.assertEqual(
            floor.move(replace(route.PANEL, interaction=False, spare_action=True), 35, 30), "miss"
        )
        self.assertEqual(
            floor.move(replace(route.PANEL, interaction=False, spare_action=True), 35, 30, swift=True),
            "bonus-utilize",
        )
        self.assertEqual(floor.move(route.PANEL, 30, 30, down=True), "miss")
        self.assertEqual(floor.move(route.PANEL, 30, 30, down=True, swift=True), "bonus")
        self.assertEqual(
            floor.move(replace(route.PANEL, bonus_free=False), 30, 30, down=True, swift=True), "miss"
        )
        for field in ("before", "free_hand"):
            self.assertEqual(floor.move(replace(route.PANEL, **{field: False}), 0, 30), "miss")

    def test_observe_recover_and_keep(self):
        def run(**kwargs):
            return floor.acquisition(NEAR, replace(route.PANEL, **kwargs), 10)

        self.assertEqual(run(light="dark")["noticed"], 0)
        self.assertEqual(run(light="dim")["noticed"], F(343, 1000))
        self.assertEqual(run(before=False, steal_later=True)["kept"], 0)
        self.assertEqual(run(before=False, steal_later=True, saw_recovery=True)["kept"], F(35, 100))
        self.assertEqual(run(still_holds=False)["kept"], 0)
        self.assertEqual(run(still_holds=False)["immediate"], F(49, 100))

    def test_actual_routes_and_whole_batch_fallback(self):
        data, decision = inquiry_paths.routes()
        self.assertEqual(decision["primary"], "square")
        self.assertEqual([data[k]["reach"]["travel"] for k in grid_policy.MODES], [30, 35])
        bad = deepcopy(data)
        bad["square"]["gate"]["touch"] = 10
        self.assertEqual(grid_policy.choose(bad, inquiry_paths.audit)["primary"], "alternating")
        bad["alternating"]["reach"]["travel"] = 30
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(bad, inquiry_paths.audit)
        data["square"].pop("gate")
        with self.assertRaises(ValueError):
            grid_policy.choose(data, inquiry_paths.audit)


class Palace(TestCase):
    def test_scroll_not_a_free_contact(self):
        for state in ("lost", "destroyed", "intact", "spent"):
            result = signal.request(
                scroll=state, readable=False, cast=None, asked=True, spy=True, relay=signal.Relay()
            )
            self.assertEqual(result.contacted, state == "spent")
        with self.assertRaises(ValueError):
            signal.request(
                scroll="intact", readable=False, cast=True, asked=True, spy=True, relay=signal.Relay()
            )
        intact = signal.request(
            scroll="intact",
            readable=True,
            cast=None,
            asked=True,
            spy=True,
            interrupted=True,
            relay=signal.Relay(),
        )
        self.assertEqual(intact.scroll, "intact")
        bad = signal.connection(signal.Reader("thief", F(11, 20)), signal.Relay())
        self.assertEqual(bad["intact"], 0)
        self.assertEqual(bad["destroyed"], F(9, 20))
        self.assertEqual(bad["unresolved"], F(9, 20))
        self.assertEqual(signal.connection(RIDER, signal.Relay(), spy=False, asked=False)["intact"], 1)

    def test_no_leakage_between_two_parties(self):
        blank = signal.contacts(NONE, "Ref")
        self.assertEqual((blank["unmapped"], blank["viaScroll"], blank["openWithoutRelay"]), (1, 0, 1))
        self.assertEqual(signal.contacts(NONE, "Bard")["viaScroll"], 1)
        self.assertEqual(signal.contacts(RIDER, "Ref")["viaScroll"], 1)
        self.assertEqual((blank["newCast"], blank["familiar"]), (F(7, 10), F(19, 20)))
        self.assertEqual(signal.permits([("a", "x", "list", 5, "")]), {"a": "expanded"})
        with self.assertRaises(ValueError):
            signal.permits([("a", "x", "class_list", 5, "only on Tuesdays")])

    def test_sensor_limited_in_time_and_visibility(self):
        now = signal.Sensor(0)
        self.assertTrue(now.present(9))
        self.assertFalse(now.present(10))
        self.assertFalse(replace(now, dispelled=3).present(3))
        self.assertFalse(replace(now, lost_concentration=4).present(5))
        relay = now.line(2, close=True, visible=True, arranged=True)
        self.assertEqual(signal.connection(NONE, relay)["relay"], 1)
        for k in ("live", "within_30", "visible", "arranged"):
            self.assertEqual(signal.connection(NONE, replace(relay, **{k: False}))["relay"], 0)
        self.assertEqual(signal.connection(NONE, replace(relay, arranged=False, monitors=True))["relay"], 1)

    def test_no_free_second_scry(self):
        args = {"start": 5, "at": 15, "save": 2, "knowledge": "firsthand"}
        self.assertEqual(signal.recast(**args), F(7, 10))
        self.assertEqual(signal.recast(**(args | {"at": 14})), 0)
        self.assertEqual(signal.recast(**args, blocked_until=1440), 0)
        self.assertEqual(signal.recast(**args, uninterrupted=False), 0)
        with self.assertRaises(ValueError):
            signal.recast(**args, agreed_failure=True)
        self.assertEqual(signal.recast(**args, agreed_failure=True, target_expects=True), 1)

    def test_portal_and_exit_grate(self):
        answer = signal.request(
            scroll="intact", readable=True, cast=True, spy=True, asked=False, relay=signal.Relay()
        )
        self.assertFalse(signal.transit(answer, portal_formed=True, entered=False, same_city=True))
        self.assertFalse(signal.transit(answer, portal_formed=True, entered=True, same_city=False))
        self.assertTrue(signal.transit(answer, portal_formed=True, entered=True, same_city=True))
        self.assertEqual(palace.exit_checks(3, 3), (F(936, 1000), F(156, 100)))
        self.assertEqual(palace.exit_checks(-10, 3), (0, 3))
        self.assertEqual(palace.address(out=True, spy=True, party=False, attacked=False), "spy")
        self.assertEqual(palace.address(out=True, spy=True, party=False, attacked=True), "arrest")

    def test_gate_exposure_and_later_turn(self):
        p = palace.Gate("bright", 40, 1)
        first = palace.open_gate(LATE, p)
        self.assertEqual((first["found"], first["opened"]), (F(1, 2), 0))
        self.assertEqual(palace.open_gate(LATE, replace(p, turns=2))["opened"], F(1, 2))
        self.assertEqual(palace.open_gate(LATE, replace(p, illumination="dim", turns=2))["opened"], 0)
        signal = replace(p, signal=True, receiver_later=True, receiver_feet=40)
        self.assertEqual(palace.open_gate(LATE, signal)["handoff"], F(1, 2))
        self.assertEqual(palace.open_gate(LATE, replace(signal, receiver_later=False))["opened"], 0)
        self.assertEqual(palace.open_gate(LATE, replace(signal, blocked=True))["opened"], 0)

    def test_tool_floor_and_bonus_movement(self):
        skilled = actor(
            [10 if k == "Tools" else 12 if k == "Perception" else 2 for k in COLUMNS],
            ["Perception"],
            rogue=13,
        )
        rogue = Seat(skilled, 30, 2, 1, 10, swift=True, tools=True, reliable=True)
        self.assertEqual(rogue.lock().floor, 10)
        self.assertEqual(rogue.lock().modifier, 10)
        self.assertEqual(rogue._replace(reliable=False).lock().floor, 1)
        self.assertIsNone(rogue._replace(tools=False).lock())
        team = (rogue, *LATE[1:])
        self.assertEqual(palace.after_gate(team, 40)["freedWithTools"], 1)
        for distance in (40, 50):
            gate = palace.Gate("bright", distance, 1)
            self.assertEqual(palace.open_gate(team, gate)["bonus"], 1)
            self.assertEqual(palace.open_gate(team, replace(gate, bonus_free=False))["opened"], 0)
            self.assertEqual(palace.open_gate(team, replace(gate, free_interaction=False))["opened"], 0)

    def test_custody_not_a_capture(self):
        a = palace.Exhibits(3, consumed=2, scales=7, captive=True)
        self.assertEqual(a.at_court().items(False), ("potion", "scale"))
        self.assertTrue(replace(a, questioned=True, delivered=True).at_court().alchemist)
        with self.assertRaises(ValueError):
            replace(a, consumed=4)
        with self.assertRaises(ValueError):
            replace(a, delivered=True)


class Depart(TestCase):
    def test_four_waves_alchemist(self):
        inventory = (("Gaseous Form",), (4, 3, 3, 1, 0), False)
        route = escape.Route("gap", 20, handover=True)
        plan = escape.evacuate(route, inventory)
        self.assertEqual((plan.slots, plan.loads, plan.rounds), ((3, 3, 3, 4), (1, 1, 1, 2), 15))
        after = escape.consume(inventory, plan)
        self.assertEqual(after[1], (4, 3, 0, 0, 0))
        with self.assertRaises(ValueError):
            escape.consume(after, plan)
        for k in (
            "willing",
            "observed",
            "stable",
            "equipped",
            "handover",
            "concentration",
            "dry",
            "clear_exit",
        ):
            self.assertIsNone(escape.evacuate(replace(route, **{k: False}), inventory))
        self.assertIsNone(escape.evacuate(route, (inventory[0], (4, 3, 3), False)))
        self.assertIsNone(escape.evacuate(replace(route, depth=6000), inventory))

    def test_reserve_and_intervention(self):
        baseline = (("Gaseous Form",), (4, 3, 3, 3, 2, 1, 1), False)
        self.assertEqual(escape.evacuate(escape.Route("gap", 20), baseline).slots, (7,))
        self.assertEqual(escape.batch_plan((0, 0, 0, 0, 3), split=True), ((5, 5), (3, 2)))
        item = ((), (), True)
        plan = escape.evacuate(escape.Route("section", 5, equipped=False), item)
        self.assertTrue(plan.intervention)
        self.assertEqual(escape.consume(item, plan), ((), (), False))
        self.assertIsNone(escape.evacuate(escape.Route("section", 6), item))

    def test_no_generic_rock_tunnel(self):
        mage = (("Passwall", "Disintegrate"), (0, 0, 0, 0, 1, 1), False)
        self.assertIsNone(escape.evacuate(escape.Route("unknown", 5), mage))
        self.assertIsNone(escape.evacuate(escape.Route("single-object", 11), mage))
        self.assertEqual(escape.evacuate(escape.Route("stone", 20), mage).method, "Passwall")
        self.assertEqual(escape.evacuate(escape.Route("single-object", 10), mage).method, "Disintegrate")

    def test_escort_is_not_a_confession(self):
        safe = {
            "scholar_out": True,
            "party_out": True,
            "investigation_complete": True,
            "received_payment": False,
            "emperor_convinced": False,
        }
        r = escape.deliver(**safe)
        self.assertTrue(r["all"] and r["contract"])
        self.assertFalse(r["audience"] or r["paid"])
        self.assertFalse(escape.deliver(**(safe | {"investigation_complete": False}))["contract"])
        with self.assertRaises(ValueError):
            escape.deliver(**(safe | {"scholar_out": False, "received_payment": True}))


class Saved(TestCase):
    def data(self, key):
        with (PUBLIC / (key + ".csv")).open(encoding="utf8") as f:
            return list(csv.DictReader(f))

    def test_consistent_audit(self):
        proof = json.loads((PUBLIC / "audit.json").read_bytes())
        inquiry_report.sources()
        self.assertEqual(sha(inquiry_report.PINS.read_bytes()), proof["inputs"])
        for f, h in proof["code"].items():
            self.assertEqual(sha((inquiry_report.HERE / f).read_bytes()), h)
        for f, (n, h) in proof["files"].items():
            self.assertEqual(sha((PUBLIC / f).read_bytes()), h)
            self.assertEqual(len(self.data(f[:-4])), n)
        self.assertEqual(proof["selection"]["primary"], "square")
        self.assertEqual(proof["hands"], 1114)

    def test_all_contacts(self):
        a = self.data("contact")
        self.assertTrue(all(r["viaScroll"] == "100" for r in a if r["anchor"] == "Bard"))
        mixed = [r for r in a if r["anchor"] == "Ref" and r["role"] != "replacement"]
        self.assertEqual(len(mixed), 547)
        self.assertEqual(sum(not r["personal"] for r in mixed), 366)
        self.assertEqual(sum(float(r["active"]) > 0 for r in mixed), 13)
        self.assertTrue(all(r["openWithoutRelay"] == "100" for r in mixed if not r["personal"]))
        self.assertEqual([r["personal"] for r in mixed if r["identity"] == "Rogue/Thief/XPHB"], ["55"])

    def test_all_timing(self):
        rows = self.data("mine")
        self.assertEqual(len(rows), 1132)
        for row in rows:
            for name in ("noDrop", "self"):
                self.assertEqual(row[name], row["supported"])
            for name in ("untrusted", "noReport"):
                self.assertEqual(row[name], row["paper"])
            self.assertEqual(row["dark"], "0")
            self.assertAlmostEqual(
                float(row["heldWait"]) * float(row["supported"]) / 100, float(row["wait"]), delta=0.000002
            )
        palace = self.data("palace")
        self.assertEqual(len(palace), 1096)
        self.assertTrue(all(float(r["touch"]) <= float(r["relay"]) <= float(r["found"]) for r in palace))
        self.assertTrue(all(r["noScale"] == r["allSpent"] for r in palace))
