import unittest
from copy import deepcopy

from strength.adventure import cove_routes as trace


class CorrectedRoutes(unittest.TestCase):
    def test_old_and_new_must_not_be_promoted(self):
        m = trace.verify()
        self.assertFalse(m["rankEligible"])
        self.assertIsNone(m["legacy"]["primary"])
        self.assertEqual(m["legacy"]["quarantined"], list(trace.grid.MODES))
        self.assertEqual(m["candidates"], {"primary": "square", "quarantined": {}})

    def test_first_wall_and_later_bends_in_both_replays(self):
        for mode in trace.grid.MODES:
            for kind in ("eye", "floor"):
                hits = trace.obstruction(trace.previous(mode, kind))
                self.assertEqual(hits[0][1], "kitchen-wall")
                self.assertIn((62, 63), [p for _, _, p in hits])
                self.assertEqual((46, 17) in [p for _, _, p in hits], kind == "eye")

    def test_a_diagonal_cannot_skip_the_wall(self):
        for step in ([[225, 85, 0], [230, 90, 0]], [[230, 90, 0], [225, 85, 0]]):
            self.assertEqual(trace.obstruction(step), [(1, "corner", (46, 17))])

    def test_entrances_pay_for_different_doors(self):
        for name, costs in (("west", (405, 480)), ("kitchen", (485, 565))):
            cells = trace.trace(["shore", name, "vault"])
            self.assertFalse(trace.obstruction(cells))
            self.assertEqual([290, 330, 0] in cells, name == "kitchen")
            self.assertIn([305, 230, 0], cells)
            self.assertEqual(
                tuple(trace.measure(cells, m)[-1] for m in trace.grid.MODES), costs
            )

    def test_sentry_elevation_does_not_prove_detection(self):
        for mode in trace.grid.MODES:
            for height in range(5, 40, 5):
                point = [250, 100, height]
                self.assertTrue(
                    all(
                        trace.gap(point, p, mode) <= 60
                        for p in trace.MAP["watchers"].values()
                    )
                )
        self.assertNotEqual(
            trace.cells(trace.MAP["watchers"]["west"]), trace.cells((43, 10))
        )

    def test_dash_does_not_reset_the_diagonal_count(self):
        cells = trace.trace(["north"])
        part = cells[cells.index([250, 100, 0]) :]
        self.assertEqual(trace.measure(part, "square")[-1], 115)
        self.assertEqual(trace.measure(part, "alternating")[-1], 145)
        self.assertEqual(trace.measure(part, "alternating")[19:21], [120, 125])

    def test_range_is_not_knowledge_or_a_clear_arrival(self):
        for mode in trace.grid.MODES:
            results = trace.maps(mode)
            self.assertEqual(len(results), 6)
            self.assertTrue(
                all(
                    row["within"]
                    and row["hasMap"] is None
                    and row["usableLanding"] is None
                    for row in results
                )
            )

    def test_cannot_ignore_occupancy_or_change_the_trace(self):
        cells = trace.trace(["shore", "kitchen", "vault"])
        v = {
            "path": cells,
            "costs": trace.measure(cells, "square"),
            "clearOfListedRocks": True,
            "pirateCells": [],
        }
        with self.assertRaises(ValueError):
            trace.fold("square", "shore-kitchen-vault", (v, None))
        altered = deepcopy(v)
        altered["costs"][-1] -= 5
        with self.assertRaises(trace.grid.RangeConflict):
            trace.fold("square", "shore-kitchen-vault", (altered, None))
