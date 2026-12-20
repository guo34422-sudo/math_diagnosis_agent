import unittest
from evaluate_processbench import convert, score


class MappingTests(unittest.TestCase):
    def test_first_source_step_can_be_wrong(self):
        data, mapping, reasons = convert('2*(x+3)=10', ['2*x+3=10', 'x=3.5'])
        self.assertFalse(reasons)
        self.assertTrue(score(0, {'first_error_step': 1}, mapping)['correct'])
        self.assertTrue(score(1, {'first_error_step': 2}, mapping)['correct'])
        self.assertTrue(score(-1, {'first_error_step': None}, mapping)['correct'])

    def test_never_drop_prose(self):
        data, mapping, reasons = convert('x+3=10', ['Let x be the number.', 'x=7'])
        self.assertIsNone(data)
        self.assertTrue(all(m['agent_step'] is None for m in mapping))
