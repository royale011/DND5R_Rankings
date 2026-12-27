"""Real triggers and counterexamples for the additional trials. No random opening is counted here."""

import unittest
from fractions import Fraction as F
from itertools import product

from strength.adventure import chapter_endings as case
from strength.adventure.mission_registry import Span, current


class Endings(unittest.TestCase):
    def score(self, key, values):
        self.assertEqual(set(values), {name for name, _ in case.CASES[key][3]})
        return current(case.CASES[key][0], key).value(values)

    def test_same_mission(self):
        for key, (level, _, _, parts) in case.CASES.items():
            t = current(level, key)
            self.assertEqual(
                (t.kind, t.parts, t.proof), ("pilot", parts, "chapter_endings.py")
            )
            self.assertEqual(t.value(dict.fromkeys(dict(parts), None)), Span(0, 1))
        for n, k in [(5, "spa"), (16, "spire")]:
            self.assertEqual(current(n, k).kind, "pilot")
            self.assertRaises(ValueError, current(n, k).value, {"arrival": True})

    def test_kirina(self):
        m = case.mine
        people = m.Brief(True, False, False, True, True, True)
        helper = m.Verifier("aide", 5, 1, 3, 2, True, True)

        def hearing(t):
            return m.decide(
                people,
                m.Window(leaves=30),
                m.Witness("miner", t),
                helper,
                simbon=True,
                refuted=None,
            )

        ready, late = hearing(24), hearing(25)
        self.assertTrue(ready.held)
        self.assertFalse(late.held)

        def after(q, held=False, opened=False):
            return self.score(
                "gold", case.inquiry(q, in_custody=held, launched=opened, closed=False)
            )

        self.assertEqual(after(ready), Span(0, 1))
        self.assertEqual(after(ready, True), Span(0, 1))
        self.assertEqual(after(ready, True, True), Span.point(1))
        self.assertEqual(after(late), Span.point(0))
        self.assertRaises(ValueError, after, late, True, True)
        self.assertRaises(ValueError, after, ready, False, True)

    def test_listening_and_asking(self):
        for heard, asked, crossed, post, tower in product((False, True), repeat=5):
            v = case.memories(
                outside=crossed,
                heard=heard,
                asked=asked,
                found_post=post,
                found_tower=tower,
                closed=True,
            )
            self.assertEqual(
                self.score("memories", v),
                Span.point(
                    F(2 * crossed + (heard or post) + (tower or (heard and asked)), 4)
                ),
            )
        self.assertRaises(
            ValueError,
            case.memories,
            outside=None,
            heard=False,
            asked=False,
            found_post=False,
            found_tower=False,
            closed=False,
        )

    def test_physical_objects(self):
        self.assertEqual(
            case.blisters(
                (
                    (0, 100, "fire"),
                    (1, 16, "slashing"),
                    (2, 30, "poison"),
                    (3, 30, "acid"),
                )
            ),
            (0, 14, 30, 30),
        )
        self.assertEqual(
            case.blisters(
                ((0, 14, "radiant"), (0, 200, "necrotic"), (0, 90, "psychic"))
            )[0],
            2,
        )
        self.assertRaises(ValueError, case.blisters, [(4, 25, "fire")])
        self.assertRaises(ValueError, case.blisters, [(0, -1, "force")])
        self.assertRaises(ValueError, case.blisters, [(0, 15, "unknown")])
        for n, a, b in product(range(6), (False, True), (False, True)):
            self.assertEqual(
                case.hunters(arrived=a, stood_down=b, unable=frozenset(range(n))),
                (50 - 10 * n) * a * (not b),
            )

    def test_cover_and_report(self):
        hits = [(i, 15, "radiant") for i in range(4)]
        for live, submitted in product((True, False), repeat=2):
            x = case.pangil(
                hits if live else (),
                alive=live,
                cleared_alive=live,
                secured=live,
                accepted=submitted,
                accounted=submitted,
                closed=True,
            )
            self.assertEqual(
                self.score("pangil", x), Span.point(F(live + submitted, 2))
            )
        self.assertRaises(
            ValueError,
            case.pangil,
            hits[:3],
            alive=True,
            cleared_alive=False,
            secured=False,
            accepted=True,
            accounted=True,
            closed=True,
        )
        self.assertEqual(
            self.score(
                "pangil",
                case.pangil(
                    hits[:3],
                    alive=True,
                    cleared_alive=False,
                    secured=False,
                    accepted=False,
                    accounted=False,
                    closed=False,
                ),
            ),
            Span(0, 1),
        )

    def test_rescue_order(self):
        strikes = [(i, 15, "fire") for i in range(4)]

        def read(*, alive=True, cleared=True, safe=False, sent=False, closed=False):
            return self.score(
                "pangil",
                case.pangil(
                    strikes,
                    alive=alive,
                    cleared_alive=cleared,
                    secured=safe,
                    accepted=sent,
                    accounted=sent,
                    closed=closed,
                ),
            )

        self.assertEqual(read(), Span(F(1, 8), 1))
        self.assertEqual(read(alive=False), Span(F(1, 8), F(5, 8)))
        self.assertEqual(read(alive=False, sent=True), Span.point(F(5, 8)))
        self.assertEqual(
            read(alive=False, cleared=False, sent=True), Span.point(F(1, 2))
        )
        self.assertEqual(read(alive=False, safe=True, sent=True), Span.point(1))
        self.assertRaises(ValueError, read, alive=False, safe=True, cleared=False)
        self.assertRaises(ValueError, read, cleared=False)
        self.assertRaises(
            ValueError,
            case.pangil,
            strikes[:3],
            alive=True,
            cleared_alive=True,
            secured=True,
            accepted=False,
            accounted=False,
            closed=False,
        )

    def test_allegiance(self):
        for assignment, report, escaped, ashes in product(
            ("Laleh", "Artavazda"),
            ("Laleh", "Artavazda", None),
            (False, True),
            (False, True),
        ):
            v = case.festival(
                side=assignment,
                neutralized=ashes,
                escaped=escaped,
                reunited=escaped,
                held=not escaped,
                reported=report,
                closed=True,
            )
            paid = assignment == report and (assignment == "Laleh") == escaped
            self.assertEqual(self.score("festival", v), Span.point(F(paid + ashes, 2)))
        self.assertRaises(
            ValueError,
            case.festival,
            side="Laleh",
            neutralized=True,
            escaped=True,
            reunited=True,
            held=True,
            reported="Laleh",
            closed=True,
        )

    def test_return_books(self):
        pair = case.TOMES
        for whom, to in product(sorted(case.CLIENTS), repeat=2):
            q = case.Return(pair, 10, 100, 100, to, pair)
            self.assertEqual(
                self.score("nightsea", q.verdict(whom, closed=True)),
                Span.point(int(whom == to)),
            )
        single = frozenset(("Aegis",))
        self.assertRaises(
            ValueError,
            case.Return(single, 10, 100, 101, "Djeneba", pair).verdict,
            "Djeneba",
            closed=True,
        )
        self.assertRaises(
            ValueError,
            case.Return(pair, 10, 100, 99, "Djeneba", pair).verdict,
            "Djeneba",
            closed=True,
        )
        self.assertEqual(
            case.Return(pair, 10, 100, 111, "Djeneba", single).verdict(
                "Djeneba", closed=False
            )["books"],
            None,
        )
        for yes, elapsed in product((True, False), (604799, 604800)):
            self.assertEqual(
                case.copied(
                    consent=yes,
                    available=7,
                    complete=7 + elapsed,
                    departed=7 + elapsed,
                    in_hand=pair,
                ),
                yes and elapsed == 604800,
            )
        self.assertRaises(
            ValueError,
            case.copied,
            consent=True,
            available=7,
            complete=604807,
            departed=604806,
            in_hand=pair,
        )

    def test_mark_dawns(self):
        self.assertEqual(case.mark_level(2, ()), 1)
        self.assertEqual(case.mark_level(3, (20,)), 1)
        self.assertEqual(case.mark_level(8, (18, 11)), 3)
        self.assertEqual(case.mark_level(12, (19, 17, 15, 3)), 5)
        self.assertEqual(case.mark_level(18, (19, 17, 15, 3)), 5)
        self.assertRaises(ValueError, case.mark_level, 12, (1, 2, 3))
        self.assertRaises(ValueError, case.mark_level, 12, (1, 2, 3, 4, 5))

    def test_candles(self):
        for gap, marked in product((0, 3599, 3600, 3610), (True, False)):
            d = case.mark(
                wish_ended=False,
                dropped=10,
                candles_out=10 + gap,
                marked=marked,
                closed=False,
            )
            self.assertEqual(
                self.score("mark", d),
                Span.point(1) if gap < 3600 and marked else Span(0, 1),
            )
        self.assertRaises(
            ValueError,
            case.mark,
            wish_ended=False,
            dropped=None,
            candles_out=10,
            marked=True,
            closed=True,
        )
        self.assertEqual(
            self.score(
                "mark",
                case.mark(
                    wish_ended=True,
                    dropped=None,
                    candles_out=None,
                    marked=False,
                    closed=True,
                ),
            ),
            Span.point(1),
        )

    def test_scroll(self):
        for holder, sealed, wish in (
            ("solars", True, False),
            ("prince", False, True),
            ("party", False, False),
            ("dracolich", False, False),
        ):
            for crossed in (True, False):
                d = case.scroll(
                    reached=crossed,
                    holder=holder,
                    sealed=sealed,
                    wish_saved=wish,
                    closed=True,
                )
                self.assertEqual(
                    self.score("scroll", d),
                    Span.point(int(crossed and (sealed or wish))),
                )
        self.assertRaises(
            ValueError,
            case.scroll,
            reached=True,
            holder="prince",
            sealed=True,
            wish_saved=True,
            closed=True,
        )

    def test_ascension_and_lab(self):
        d = case.airship(dock_safe=False, boarded=False, upper=True, closed=True)
        self.assertEqual(d, {"dock": False, "commission": False, "ascent": True})
        d = case.airship(dock_safe=True, boarded=True, upper=False, closed=False)
        self.assertTrue(d["commission"])
        self.assertIsNone(d["ascent"])
        for boss, apparatus in product((True, False), repeat=2):
            d = case.plague(defeated=boss, destroyed=apparatus, closed=True)
            self.assertEqual(
                self.score("apparatus", d), Span.point(int(boss and apparatus))
            )

    def test_crossings(self):
        door = case.gates.Transit(18, ((6, "C10", "C13"),), True)
        self.assertEqual(
            self.score("trapdoor", case.passage("trapdoor", door)), Span(0, 1)
        )
        actual = case.gates.Transit(18, ((6, "C13", "tunnels"),))
        self.assertEqual(
            self.score("trapdoor", case.passage("trapdoor", actual)), Span.point(1)
        )
        self.assertRaises(ValueError, case.passage, "guardians", actual)
        paid = case.gates.Transit(19, ((60, "Z13", "Z14-threshold"),))
        self.assertEqual(
            self.score("guardians", case.passage("guardians", paid)), Span.point(1)
        )
        self.assertRaises(ValueError, case.passage, "trapdoor", paid)

    def test_bolvar(self):
        for king in ("Tirion", "Bolvar", "adventurer", None):
            end = case.throne(
                arthas_dead=True,
                bolvar_safe=True,
                successor_sworn=True,
                crowned=king,
                closed=True,
            )
            self.assertEqual(
                self.score("throne", end), Span.point(int(king is not None))
            )
        self.assertRaises(
            ValueError,
            case.throne,
            arthas_dead=True,
            bolvar_safe=False,
            successor_sworn=True,
            crowned="Bolvar",
            closed=True,
        )
        self.assertEqual(
            self.score(
                "throne",
                case.throne(
                    arthas_dead=True,
                    bolvar_safe=True,
                    successor_sworn=False,
                    crowned=None,
                    closed=False,
                ),
            ),
            Span(0, 1),
        )
