import unittest
from storage import Store


class Tests(unittest.TestCase):
    def setUp(self):
        self.s = Store(':memory:')
        self.addCleanup(self.s.db.close)

    def test_cooldown(self):
        for t in [0, 59, 60]:
            self.s.award(1, 3, t)
        self.s.award(1, 4, 1)
        self.assertEqual(self.s.leaders(1), [(3,20),(4,10)])
        self.assertEqual(self.s.score(2,3), 0)

    def test_warnings(self):
        case = self.s.warn(1,2,3,"don't spam")
        self.assertEqual(self.s.history(1,2), [(case,3,"don't spam")])
        self.assertFalse(self.s.history(2,2))

    def test_settings(self):
        self.s.set(1,'prefix','?')
        self.assertEqual(self.s.get(1,'prefix'), '?')
        self.assertEqual(self.s.get(2,'prefix','!'), '!')
