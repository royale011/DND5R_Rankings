import unittest

from dpr.resource_matrix.subclasses.crossbook import crossbook_routes


class CrossBookGroupAccounting(unittest.TestCase):
    def test_cme_rays_do_not_give_group_damage(self):
        for cls in ("Wizard", "Bard", "EldritchKnight", "ValorTurret"):
            with self.subTest(cls=cls):
                self.assertEqual(crossbook_routes(cls,20,"close_aoe"), [])

    def test_rain_counts_only_the_cylinder_against_the_group(self):
        routes=crossbook_routes("Warlock",17,"ranged_aoe")
        self.assertTrue(routes)
        for route in routes:
            self.assertEqual(len(route.turns),3)
            for row in route.turns:
                self.assertEqual(len(row),1)
                self.assertEqual((row[0]["kind"],row[0]["targets"]),("save",3))
