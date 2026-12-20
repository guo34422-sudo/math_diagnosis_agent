import json
import logging
import os
import unittest
from unittest.mock import patch
from main import run
from tool_diagnosis import diagnose_tools, search_misconceptions


def response(calls=None):
    message = {'content': json.dumps({'label': 'M18', 'evidence': '从x+3=10变成x=10+3时，移项未变号，应为x=10-3。',
        'evidence_sufficient': True, 'previous': 'x+3=10', 'current': 'x=10+3'})}
    if calls:
        message['tool_calls'] = calls
    return {'choices': [{'message': message}]}


def call(number, name='search_misconceptions', arguments='{"query":"移项符号"}'):
    return {'id': f'call_{number}', 'type': 'function', 'function': {'name': name, 'arguments': arguments}}


class ToolTests(unittest.TestCase):
    def invoke(self, responses):
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'test-only', 'DIAGNOSIS_MODEL': 'test-only'}):
            with patch('tool_diagnosis.request_completion', side_effect=responses) as request:
                result = diagnose_tools('x+3=10', 'x=10+3', logging.getLogger())
        return result, request

    def test_search(self):
        self.assertEqual(search_misconceptions('移项符号')[0]['label'], 'M18')
        self.assertEqual(search_misconceptions('无关内容'), [])

    def test_direct(self):
        result, request = self.invoke([response()])
        self.assertEqual(result['label'], 'M18')
        self.assertEqual(result['model_call']['tool_calls'], [])
        self.assertEqual(request.call_count, 1)

    def test_roundtrip_and_batch_limit(self):
        result, request = self.invoke([response([call(1), call(2), call(3)]), response()])
        events = result['model_call']['tool_calls']
        self.assertEqual([e['executed'] for e in events], [True, True, False])
        payload = request.call_args.args[0]
        self.assertEqual(payload['tool_choice'], 'none')
        returned = [m for m in payload['messages'] if m['role'] == 'tool']
        self.assertEqual([m['tool_call_id'] for m in returned], ['call_1', 'call_2', 'call_3'])
        self.assertEqual(json.loads(returned[0]['content'])[0]['label'], 'M18')

    def test_bad_tools(self):
        result, _ = self.invoke([response([call(1, 'evil'), call(2, arguments='invalid')]), response()])
        self.assertTrue(all(not e['executed'] for e in result['model_call']['tool_calls']))

    def test_no_error_skips(self):
        with patch('main.diagnose_tools', side_effect=AssertionError('不能调用')):
            result = run({'original': 'x+3=10', 'steps': ['x=7']}, logging.getLogger(), 'tools')
        self.assertEqual(result['model_call']['status'], 'skipped_no_error')

    def test_repeated_calls_stop(self):
        result, request = self.invoke([response([call(1)]), response([call(2)]), response([call(3)])])
        self.assertEqual(request.call_count, 3)
        self.assertEqual(result['label'], '待确认')
        self.assertEqual(result['model_call']['status'], 'limit_reached')


if __name__ == '__main__':
    unittest.main()
