import unittest
from dataclasses import replace

from tools.adventure_assignment.flash import Window, options, pay, settle


class Book:
    def __init__(self):
        self.i = 1
        self.stock = {"flash": 1}
        self.react = True

    def debit(self, tag):
        self.stock[tag] -= 1


class Flash(unittest.TestCase):
    def setUp(self):
        self.h = Window(1, 7, True, True, 1, 4, 30, True)

    def test_unknown_or_already_passed(self):
        self.assertFalse(options(0, [self.h], failed=False))
        with self.assertRaises(ValueError):
            options(0, [self.h], failed=None)
        with self.assertRaises(ValueError):
            options(0, [self.h, self.h], failed=True)

    def test_range_awareness_and_reaction(self):
        tests = [
            dict(distance=31),
            dict(visible=False),
            dict(awake=False),
            dict(reaction=False),
            dict(level=6),
            dict(charges=0),
        ]
        for change in tests:
            self.assertFalse(options(0, [replace(self.h, **change)], failed=True))
        self.assertEqual(options(0, [self.h], failed=True), (self.h,))

    def test_self_does_not_have_to_see_self(self):
        own = replace(self.h, visible=False, distance=0)
        self.assertEqual(options(1, [own], failed=True), (own,))
        self.assertFalse(options(0, [own], failed=True))

    def test_no_double_reaction_or_refund(self):
        before, after = pay(0, options(0, [self.h], failed=True))
        self.assertEqual(after.charges, 0)
        self.assertFalse(options(0, [after], failed=True))
        book = Book()
        settle(book, before, after)
        self.assertEqual(book.stock["flash"], 0)
        self.assertFalse(book.react)
        with self.assertRaises(ValueError):
            settle(book, before, after)
        with self.assertRaises(ValueError):
            settle(Book(), before, before)

    def test_two_contributors_do_not_stack(self):
        backup = replace(self.h, actor=3, charges=2)
        for group in ([self.h, backup], [backup, self.h]):
            choice, paid = pay(2, options(2, group, failed=True))
            self.assertEqual(choice.actor, 3)
            self.assertEqual(paid.charges, 1)
            self.assertFalse(options(2, [paid], failed=True))
            self.assertEqual(
                options(2, [replace(paid, reaction=True)], failed=True)[0].charges, 1
            )
