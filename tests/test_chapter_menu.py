import json
from unittest import TestCase
from unittest.mock import patch

from strength.adventure import chapter_menu as menu
from strength.adventure.captive_report import data


class Binding(TestCase):
    def test_role(self):
        result = menu.run()
        self.assertEqual(len(result["scope"]), 53)
        self.assertEqual(sum(q["units"] for q in result["scope"]), 1134)
        a, b = [
            next(z for z in result["scope"] if z["day"] == k) for k in ("2C", "axe")
        ]
        self.assertEqual(a["anchor"], b["anchor"])
        self.assertNotEqual(a["version"], b["version"])
        self.assertNotEqual(a["opening"], b["opening"])
        for k, chapter in (("1D", "Chapter 1:"), ("2A", "Chapter 2:")):
            self.assertTrue(
                next(
                    t["name"] for t in result["chapters"] if t["day"] == k and t["main"]
                ).startswith(chapter)
            )
        with patch.object(menu, "run", return_value=result):
            self.assertNotEqual(
                menu.assignment("Bard", "", 6, "2C"),
                menu.assignment("Bard", "", 6, "axe"),
            )
            self.assertRaises(ValueError, menu.assignment, "Bard", "", 4, "axe")
            self.assertRaises(
                ValueError, menu.assignment, "Bard", "fictional", 6, "axe"
            )

    def test_changed_text_and_plans(self):
        original = menu.read

        def altered(f, p):
            body = original(f, p)
            if f.endswith("-kftgv.json") and p == "/adventureData/0/data/7":
                return dict(body, entries=[*body["entries"], "different ending"])
            return body

        with (
            patch.object(menu, "read", side_effect=altered),
            self.assertRaisesRegex(ValueError, "membership changed"),
        ):
            menu.run()
        entries = data(menu.current_openings.PUBLIC / "levels.csv")
        family = data(menu.current_openings.FAMILIES)
        days = data(menu.SHEETS / "schedule.csv")
        cards = json.loads(menu.CARDS.read_text(encoding="utf-8-sig"))["cards"]
        items = {str(q["tier"]) + q["id"]: q for q in cards}
        self.assertRaises(ValueError, menu.coverage, entries, family[1:], days, items)
        self.assertRaises(
            ValueError, menu.coverage, entries, family, [days[0], days[0]], items
        )
        self.assertRaises(ValueError, menu.coverage, entries, family, days, {})
        self.assertRaises(
            ValueError,
            menu.coverage,
            entries,
            family,
            [dict(days[0], sameOpening="0" * 64)],
            items,
        )
