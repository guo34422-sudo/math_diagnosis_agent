import logging
import unittest
from unittest.mock import patch
from main import run
from model_diagnosis import validate_response


class WorkflowTests(unittest.TestCase):
    def test_correct_skips_model(self):
        with patch('main.diagnose_model', side_effect=AssertionError('不应调用模型')):
            result = run({'original': 'x+3=10', 'steps': ['x=7']}, logging.getLogger(), 'model')
        self.assertEqual(result['model_call']['status'], 'skipped_no_error')

    def test_invalid_evidence(self):
        for value in ({'label': 'BAD'}, {'label': 'M17', 'evidence': ''}, [],
                      {'label': 'M18', 'evidence_sufficient': False}):
            self.assertEqual(validate_response(value, 'x+3=10', 'x=13')['label'], '待确认')

    def test_model_boundary(self):
        # 模拟只验证接口契约，不算真实模型效果评估。
        with patch('main.diagnose_model', return_value={'label': 'M18', 'explanation': '模拟证据'}) as model:
            result = run({'original': 'x+3+1=11', 'steps': ['x+3=10', 'x=13']}, logging.getLogger(), 'model')
        self.assertEqual(model.call_args.args[:2], ('x+3=10', 'x=13'))
        self.assertEqual(result['first_error_step'], 2)
        self.assertEqual(result['exercise_status'], '已验证')


if __name__ == '__main__':
    unittest.main()
