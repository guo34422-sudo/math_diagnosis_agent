import unittest
from unittest.mock import patch
from remediation import remediate, TEMPLATES


class RemediationTests(unittest.TestCase):
    def test_m18(self):
        result = remediate('M18')
        self.assertEqual(result['worked_steps'], ['4*x+7-7=23-7', '4*x=16', 'x=4'])
        self.assertTrue(result['verification']['passed'])

    def test_m17(self):
        result = remediate('M17')
        self.assertEqual(result['answer'], 'x=6')
        self.assertTrue(result['verification']['substitution_passed'])

    def test_unknown(self):
        self.assertIsNone(remediate('待确认'))

    def test_changed_m17(self):
        with patch.dict(TEMPLATES, {'M17': {'problem': '3*(x+2)=12'}}):
            result = remediate('M17')
        self.assertEqual(result['worked_steps'], ['3*x+6=12', 'x=2'])
        self.assertTrue(result['verification']['expansion_equivalent'])

    def test_negative_constant(self):
        with patch.dict(TEMPLATES, {'M18': {'problem': '4*x-7=23'}}):
            result = remediate('M18')
        self.assertEqual(result['worked_steps'], ['4*x-7+7=23+7', '4*x=30', 'x=15/2'])
        self.assertIn('同时加7', result['instruction'])
        self.assertTrue(result['verification']['left_constant_eliminated'])

    def test_zero_and_fraction(self):
        for problem in ('4*x=20', '2*x-1/2=3'):
            with self.subTest(problem=problem), patch.dict(TEMPLATES, {'M18': {'problem': problem}}):
                self.assertTrue(remediate('M18')['verification']['passed'])

    def test_reject_invalid_m18_shape(self):
        with patch.dict(TEMPLATES, {'M18': {'problem': '4*x+7=x+23'}}):
            with self.assertRaisesRegex(ValueError, 'ax\\+b=c'):
                remediate('M18')
