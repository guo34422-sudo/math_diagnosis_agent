import unittest
from unittest.mock import patch
from eval_processbench_agent import predict_agent, summarize_agent


class AgentEvalTests(unittest.TestCase):
    def test_entry_and_no_label_leak(self):
        for index in (0, 1, -1):
            actual = {'status':'no_error' if index == -1 else 'error_found', 'first_error_step':index,
                      'label':'待确认', 'explanation':'理由', 'model_call':{'status':'needs_confirmation'}, 'exercise':None}
            with patch('eval_processbench_agent.run', return_value=actual) as runner:
                result = predict_agent({'id':'t','problem':'题','steps':['a','b'],'label':1},'test','test',45)
            self.assertEqual(runner.call_args.args[0],{'problem':'题','steps':['a','b']})
            self.assertEqual(runner.call_args.kwargs,{'mode':'mcp','input_type':'text'})
            self.assertEqual(result['prediction'], index)

    def test_failure_denominator(self):
        summary = summarize_agent([{'status':'request_failed','correct':False}],400)
        self.assertEqual(summary['full_accuracy'],0)
        self.assertEqual(summary['runtime_failures'],1)
