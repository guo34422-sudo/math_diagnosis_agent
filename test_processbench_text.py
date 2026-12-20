import json
import unittest
from eval_processbench_text import validate_output, is_correct, build_messages


class TextScoringTests(unittest.TestCase):
    def test_handwritten(self):
        cases = [('1+1是多少？', ['1+1=3', '答案是3'], 0),
                 ('计算2+3再乘2。', ['2+3=5', '5*2=12', '答案12'], 1),
                 ('计算2+3。', ['2+3=5', '答案5'], -1)]
        for problem, steps, gold in cases:
            prediction, _ = validate_output(json.dumps({'first_error_step':gold,'reason':'手写评分契约测试'}),len(steps))
            self.assertTrue(is_correct(gold,prediction,'success'))
            self.assertFalse(is_correct(gold,prediction,'request_failed'))
            user = json.loads(build_messages(problem,steps)[1]['content'])
            self.assertEqual(user['steps'],[{'index':i,'text':s} for i,s in enumerate(steps)])
            self.assertEqual(set(user),{'problem','steps'})

    def test_invalid_formats(self):
        for raw in ['not json','[]','{"first_error_step":true,"reason":"a"}',
                    '{"first_error_step":"0","reason":"a"}', '{"first_error_step":3,"reason":"a"}',
                    '{"first_error_step":-2,"reason":"a"}', '{"first_error_step":0,"reason":""}']:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate_output(raw,3)
