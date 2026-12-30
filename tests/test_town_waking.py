import unittest

from strength.adventure import town_waking as ruled


class Knockout(unittest.TestCase):
    def test_receipts(self):
        self.assertEqual(ruled.audit(), (1702, 158))

    def test_successor_only(self):
        key = ruled.town_loss.BOOK
        source = (ruled.HERE / "town_robbery.js.inc").read_bytes()
        files = {key: source}
        ruled.adapt(files)
        self.assertIn(b"finishKO(h.party.rests,id,from,", files[key])
        self.assertNotIn(b"actor(id).hd>0", files[key])
        self.assertIn(b"after[2]<before[2]", source)
        self.assertEqual(source, (ruled.HERE / "town_robbery.js.inc").read_bytes())
        self.assertRaises(ValueError, ruled.adapt, files)
