"""真实本地 MCP 集成验证，不需要模型密钥。"""
import logging
import unittest
from unittest.mock import patch
from misconception_client import search_via_mcp
from main import run
from tool_diagnosis import search_misconceptions


class MCPTests(unittest.TestCase):
    def test_real_server(self):
        report = search_via_mcp('移项符号错误')
        self.assertEqual([t['name'] for t in report['tools']], ['search_misconceptions'])
        self.assertEqual(report['entries'], search_misconceptions('移项符号错误'))

    def test_correct_skips_mcp(self):
        with patch('misconception_client.search_via_mcp', side_effect=AssertionError('不应连接MCP')):
            result = run({'original': '3*x+5=14', 'steps': ['3*x=9', 'x=3']}, logging.getLogger(), 'mcp')
        self.assertEqual(result['model_call']['status'], 'skipped_no_error')
