import json
import logging
import unittest
from unittest.mock import patch
from text_agent import validate_text
from main import run


class TextTests(unittest.TestCase):
    def test_indices(self):
        for index in (0, 1, -1):
            value = {'first_error_step':index, 'reason':'检查依据', 'label': None if index == -1 else 'M18',
                     'evidence_step': ['a','b'][index] if index >= 0 else ''}
            self.assertEqual(validate_text(value,['a','b'])['first_error_step'], index)
        for index in (True, '0', 2, -2):
            with self.assertRaises(ValueError):
                validate_text({'first_error_step':index},['a','b'])

    def test_no_gold_leak_and_failure_not_no_error(self):
        with patch('text_agent.run_tool_loop', return_value={'label':'待确认','explanation':'失败','model_call':{'status':'failed'}}) as loop:
            result = run({'problem':'题面','steps':['原文'], 'label':0,'final_answer_correct':False},logging.getLogger(),'mcp','text')
        content = json.loads(loop.call_args.args[0][1]['content'])
        self.assertEqual(set(content),{'problem','steps'})
        self.assertEqual(result['status'],'diagnosis_failed')
