"""模型适配器：HTTP 调用与输出校验，不负责首错定位或出题。"""
import json
import os
import urllib.request
import urllib.error

CANDIDATES = [
    {'label': 'M17', 'name': '分配律漏乘'},
    {'label': 'M18', 'name': '移项符号错误'},
]
SYSTEM = '''你是初中方程错因诊断助手。输入是已确认不等价的相邻方程和候选错因。
只判断这一次变形。返回 JSON 对象，字段 label、evidence、evidence_sufficient、previous、current。
label 只能从候选中选择或为“待确认”；evidence 是一句中文，指出具体项如何错误变化及正确做法。
previous、current 必须原样引用输入方程，且 evidence 中也须包含这两个完整方程。
只有能从这两行方程明确支持错因时 evidence_sufficient 才为 true，否则返回待确认和 false。
不要出题，不要推测未提供的学生思路。'''


def build_messages(previous, current):
    return [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': json.dumps(
        {'previous': previous, 'current': current, 'candidates': CANDIDATES}, ensure_ascii=False)}]


def validate_response(value, previous, current):
    if not isinstance(value, dict):
        return {'label': '待确认', 'explanation': '模型输出不是 JSON 对象。'}
    evidence = value.get('evidence')
    valid = (value.get('label') in {c['label'] for c in CANDIDATES}
             and value.get('evidence_sufficient') is True
             and isinstance(evidence, str) and len(evidence.strip()) >= 15
             and previous in evidence and current in evidence
             and value.get('previous') == previous and value.get('current') == current)
    if not valid:
        return {'label': '待确认', 'explanation': '标签不在候选中、证据不足或方程引用不匹配。'}
    return {'label': value['label'], 'explanation': evidence}


def diagnose_model(previous, current, logger):
    messages = build_messages(previous, current)
    model = os.environ.get('DIAGNOSIS_MODEL', '')
    trace = {'attempted': False, 'response_received': False, 'status': 'not_configured',
             'model': model, 'messages': messages}
    logger.info('模型请求内容（缺配置时仅为准备内容）=%s', json.dumps(messages, ensure_ascii=False))
    key = os.environ.get('OPENAI_API_KEY', '')
    if not key or not model:
        return {'label': '待确认', 'explanation': '模型未调用：需配置 OPENAI_API_KEY 和 DIAGNOSIS_MODEL。',
                'model_call': trace}
    base = os.environ.get('OPENAI_BASE_URL', 'https://api.openai.com/v1').rstrip('/')
    payload = {'model': model, 'messages': messages, 'response_format': {'type': 'json_object'}}
    trace['request'] = payload
    request = urllib.request.Request(base + '/chat/completions',
        data=json.dumps(payload).encode('utf-8'), headers={
            'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    trace['attempted'] = True
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            envelope = json.load(response)
        trace['response_received'] = True
        trace['response_id'] = envelope.get('id')
        raw = envelope['choices'][0]['message']['content']
        trace['raw_response'] = raw
        result = validate_response(json.loads(raw), previous, current)
        trace['status'] = 'accepted' if result['label'] != '待确认' else 'needs_confirmation'
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        # 不输出异常正文，避免供应商错误消息包含认证信息。
        trace['status'] = 'failed'
        trace['error_type'] = type(exc).__name__
        if isinstance(exc, urllib.error.HTTPError):
            trace['http_status'] = exc.code
        result = {'label': '待确认', 'explanation': '模型请求失败或响应格式无效，请检查配置与服务状态。'}
    logger.info('模型调用结果=%s', json.dumps(trace, ensure_ascii=False))
    return {**result, 'model_call': trace}
