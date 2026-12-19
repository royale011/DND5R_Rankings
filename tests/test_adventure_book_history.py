"""Read-only comparisons to the actual public career books and loadout."""
import json
import unittest

from strength.adventure.book_history import verify
from strength.adventure.book_exceptions import BIOMANCY, INVENTION, MISSILES, PRINTS
from strength.resources.sources import projects


class BookHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        projects()
        import characters  # initializes the same public card imports as the cold route
        from character_spells import loadout, db
        from recon_cards import wizard_book
        cls.loadout = staticmethod(loadout)
        cls.db = staticmethod(db)
        cls.authored = staticmethod(wizard_book)
        cls.career = staticmethod(characters.Card)

    def sheet(self, key, level, variant='标准', related=False, invest=False):
        chosen, always, _, expanded, book, _, _ = self.loadout(key, level, '', variant, '', 4, related, invest)
        return book, chosen, always, expanded

    def test_all_original_books_and_preparation_gaps(self):
        gaps = set()
        for key in PRINTS:
            for related in ((False, True) if key == MISSILES else (False,)):
                for variant in ('标准', '标准·侦察'):
                    authored = self.authored(20, self.career('Wizard', 20, variant=variant).sheet)
                    for level in range(1, 21):
                        with self.subTest(key=key, related=related, variant=variant, level=level):
                            book, chosen, _, _ = self.sheet(key, level, variant, related)
                            r = verify(key, level, variant, related, book, chosen)
                            self.assertTrue(r.get('bookVerified'), r['reason'])
                            self.assertEqual(r['verified'], set(chosen) <= book)
                            self.assertEqual(r['absentFromOriginal'], sorted(set(chosen) - book))
                            gaps.update((key, n) for n in r['absentFromOriginal'])
                            self.assertEqual([len(h['picks']) for h in r['history']], [6] + [2] * (level - 1))
                            picks = [p for h in r['history'] for p in h['picks']]
                            self.assertEqual([p['spell'] for p in picks], list(authored[:6 + 2 * (level - 1)]))
                            self.assertTrue(all((p['source'], p['rank']) ==
                                                (self.db(key, related)[p['spell']]['source'],
                                                 self.db(key, related)[p['spell']]['level']) for p in picks))
        self.assertIn((INVENTION, 'Counterspell'), gaps)
        self.assertIn((MISSILES, 'Shatter'), gaps)

    def test_paid_scout_both_shelves_and_late_mixed_payment(self):
        name = 'Flawed Reconstruction'
        for related, variant, level, payer in ((False, '标准·侦察', 3, 'Misty Step'),
                                                (True, '标准·侦察', 3, 'Misty Step'),
                                                (False, '标准', 4, 'Knock')):
            with self.subTest(related=related, variant=variant, level=level):
                book, chosen, _, _ = self.sheet(MISSILES, level, variant, related, True)
                prior = [self.sheet(MISSILES, l, variant, related, True)[0] for l in range(1, level)]
                self.assertIn(name, book & set(chosen))
                self.assertNotIn(payer, book)
                args = (MISSILES, level, variant, related, book, chosen)
                rows = [(level, payer, name)]
                r = verify(*args, paid=rows, prior_books=prior)
                self.assertTrue(r.get('bookVerified'), r['reason'])
                entry = next(p for p in r['history'][-1]['picks'] if p['spell'] == name)
                self.assertEqual((entry['forgone']['spell'], entry['source'], entry['rank'], entry['list']),
                                 (payer, 'ValdaPlayerPack2', 1, 'permitted-book-Wizard-list'))
                self.assertFalse(r['paymentAuthenticated'])
                self.assertFalse(verify(*args, paid=rows)['verified'])
                self.assertFalse(verify(*args)['verified'])
                self.assertFalse(verify(*args, paid=[(level, 'Shield', name)], prior_books=prior)['verified'])
                self.assertFalse(verify(*args, paid=[(level + 1, payer, name)], prior_books=prior)['verified'])
                self.assertFalse(verify(*args, paid=[(level, payer, 'Wish')], prior_books=prior)['verified'])
                self.assertFalse(verify(*args, paid=[(level, payer, name)] * 2, prior_books=prior)['verified'])
                self.assertFalse(verify(*args, paid=rows, prior_books=[*prior[:-1], prior[0]])['verified'])
                self.assertEqual(json.loads(json.dumps(r)), r)

    def test_no_refund_or_backdating(self):
        variant = '标准·侦察'
        prior = [self.sheet(MISSILES, l, variant, False, True)[0] for l in range(1, 4)]
        baseline, _, _, _ = self.sheet(MISSILES, 4, variant)
        paid = [(3, 'Misty Step', 'Flawed Reconstruction')]
        refund = verify(MISSILES, 4, variant, False, baseline, (), paid=paid, prior_books=prior)
        self.assertEqual(refund['mismatchLevel'], 4)
        self.assertFalse(refund['verified'])
        wrong_origin = verify(MISSILES, 4, variant, False, baseline, (), paid=paid,
                              prior_books=[*prior[:2], self.sheet(MISSILES, 3, variant)[0]])
        self.assertEqual(wrong_origin['mismatchLevel'], 3)
        self.assertFalse(wrong_origin['verified'])

    def test_true_grant_and_nonacquiring_features(self):
        name = 'Magic Missile'
        book, chosen, always, _ = self.sheet(MISSILES, 3, invest=True)
        self.assertIn(name, book & always)
        r = verify(MISSILES, 3, '标准', False, book, chosen)
        self.assertIn('Flawed Reconstruction', r['absentFromOriginal'])
        self.assertFalse(r['verified'])
        self.assertIn(name, [p['spell'] for p in r['history'][0]['picks']])
        self.assertEqual(r['features'][0]['route'], 'named-free-book-entry')
        forged = verify(MISSILES, 3, '标准', False, book - {name}, [name])
        self.assertEqual(forged['absentFromOriginal'], [name])
        self.assertTrue(forged['features'][0]['active'])
        self.assertFalse(forged['features'][0]['inOriginalBook'] or forged['verified'])

        book, chosen, always, expanded = self.sheet(INVENTION, 5)
        self.assertIn('Fireball', always)
        r = verify(INVENTION, 5, '标准', False, book, chosen)
        self.assertEqual(r['features'][0]['route'], 'random-casting-not-a-grant')
        self.assertFalse(r['features'][0]['ordinaryPick'])
        book, chosen, _, expanded = self.sheet(BIOMANCY, 5, invest=True)
        r = verify(BIOMANCY, 5, '标准', False, book, chosen)
        self.assertEqual(r['features'][0]['expanded'], sorted(n.casefold() for n in expanded))
        self.assertIn('haste', r['features'][0]['expanded'])
        self.assertNotIn('kinetic jaunt', r['features'][0]['expanded'])
        self.assertIn('Kinetic Jaunt', r['absentFromOriginal'])
        self.assertFalse(r['verified'])
        self.assertFalse(verify(BIOMANCY, 5, '标准', True, book, chosen)['verified'])


if __name__ == '__main__':
    unittest.main()
