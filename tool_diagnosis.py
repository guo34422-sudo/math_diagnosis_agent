"""最小工具循环：模型决定是否检索，Python 执行唯一允许的本地工具。"""
import copy
import json
import os
import urllib.request
import urllib.error
from model_diagnosis import CANDIDATES, SYSTEM, validate_response

MAX_TOOL_CALLS = 2
TOOL = {'type': 'function', 'function': {
    'name': 'search_misconceptions',
    'description': '按中文错因关键词或标签检索本地错因候选库，返回标签和名称；无匹配返回空列表。',
    'parameters': {'type': 'object', 'properties': {'query': {'type': 'string'}},
                   'required': ['query'], 'additionalProperties': False}}}


def search_misconceptions(query):
    if not isinstance(query, str) or not query.strip() or len(query) > 200:
        raise ValueError('query 必须是1至200字符的非空字符串')
    query = query.strip().lower()
    # 小词库采用中文双字片段匹配；不做向量检索，也不生成新条目。
    return [dict(item) for item in CANDIDATES if item['label'].lower() in query
            or any(item['name'][i:i+2] in query for i in range(len(item['name'])-1))]


def request_completion(payload):
    base = os.environ.get('OPENAI_BASE_URL', 'https://api.openai.com/v1').rstrip('/')
    request = urllib.request.Request(base + '/chat/completions',
        data=json.dumps(payload).encode('utf-8'), headers={
            'Authorization': 'Bearer ' + os.environ['OPENAI_API_KEY'],
            'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=45) as response:
        return json.load(response)


def diagnose_tools(previous, current, logger, backend='direct'):
    if backend not in ('direct', 'mcp'):
        raise ValueError('工具后端必须为 direct 或 mcp')
    messages = [{'role': 'system', 'content': SYSTEM + '''
本次输入不直接提供候选库。你可以使用 search_misconceptions 查询标签及名称，
也可以在已有充分依据且知道标签时直接诊断；是否检索由你决定，不强制调用。
每道题最多请求2次工具。没有依据或没有匹配条目时可返回待确认。
最终回答必须为 JSON，不使用 Markdown 代码块。'''},
        {'role': 'user', 'content': json.dumps({'previous': previous, 'current': current}, ensure_ascii=False)}]
    return run_tool_loop(messages, logger, backend,
                         lambda value: validate_response(value, previous, current))


def run_tool_loop(messages, logger, backend, validator):
    """方程和文字分支共用的模型/MCP循环，最终输出由各分支校验。"""
    trace = {'attempted': False, 'response_received': False, 'status': 'not_configured',
             'model': os.environ.get('DIAGNOSIS_MODEL', ''), 'rounds': [],
             'tool_calls': [], 'tool_call_limit': MAX_TOOL_CALLS, 'backend': backend}
    result = {'label': '待确认', 'explanation': '模型未调用：需配置密钥和模型名。'}
    used = 0
    if os.environ.get('OPENAI_API_KEY') and trace['model']:
        try:
            # 最多两轮各请求一个工具，再加一轮最终诊断；防止无限循环。
            for _ in range(MAX_TOOL_CALLS + 1):
                payload = {'model': trace['model'], 'messages': copy.deepcopy(messages),
                           'tools': [TOOL], 'tool_choice': 'auto' if used < MAX_TOOL_CALLS else 'none'}
                record = {'request': payload}
                trace['rounds'].append(record)
                trace['attempted'] = True
                envelope = request_completion(payload)
                trace['response_received'] = True
                # 接收模型的调用请求；仅保留最终内容和工具请求，不记录推理过程。
                incoming = envelope['choices'][0]['message']
                assistant = {'role': 'assistant', 'content': incoming.get('content')}
                calls = incoming.get('tool_calls') or []
                if calls:
                    assistant['tool_calls'] = calls
                record['response'] = assistant
                record['response_id'] = envelope.get('id')
                messages.append(assistant)
                if not calls:
                    result = validator(json.loads(assistant['content']))
                    trace['status'] = 'accepted' if result['label'] != '待确认' else 'needs_confirmation'
                    break
                for call in calls:
                    name = call['function']['name']
                    raw_args = call['function']['arguments']
                    event = {'name': name, 'arguments': raw_args, 'executed': False}
                    if used >= MAX_TOOL_CALLS:
                        output = {'error': '工具调用已达2次上限，请直接诊断或返回待确认。'}
                    else:
                        used += 1  # 非法请求也占用预算，避免通过坏参数绕过限制。
                        try:
                            args = json.loads(raw_args)
                            if name != 'search_misconceptions' or not isinstance(args, dict) or set(args) != {'query'}:
                                raise ValueError('未知工具或参数字段不合法')
                            event['arguments'] = args
                            # 执行本地函数：显式白名单，绝不 eval 模型返回的名字。
                            if backend == 'mcp':
                                from misconception_client import search_via_mcp
                                # Agent 将模型参数交给 MCP 客户端，由独立服务器执行。
                                mcp_report = search_via_mcp(args['query'])
                                event['mcp'] = mcp_report
                                output = mcp_report['entries']
                            else:
                                output = search_misconceptions(args['query'])
                            event['executed'] = True
                        except (ValueError, TypeError) as exc:
                            output = {'error': str(exc)}
                    event['result'] = output
                    trace['tool_calls'].append(event)
                    # 将执行结果传回模型，tool_call_id 与调用请求一一对应。
                    messages.append({'role': 'tool', 'tool_call_id': call['id'],
                                     'content': json.dumps(output, ensure_ascii=False)})
            else:
                result = {'label': '待确认', 'explanation': '模型未在工具调用预算内给出最终诊断。'}
                trace['status'] = 'limit_reached'
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            trace['status'] = 'failed'
            trace['error_type'] = type(exc).__name__
            if isinstance(exc, urllib.error.HTTPError):
                trace['http_status'] = exc.code
            result = {'label': '待确认', 'explanation': '工具模式请求失败或响应格式无效。'}
    trace['tool_requests_counted'] = used
    logger.info('工具调用轨迹=%s', json.dumps(trace, ensure_ascii=False))
    return {**result, 'model_call': trace}
