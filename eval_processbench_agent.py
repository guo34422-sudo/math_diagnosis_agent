"""通过原Agent文字分支实际评测，复用批量落盘和续跑机制。"""
import hashlib
import logging
from pathlib import Path
import time
from main import run
from eval_processbench_text import main as batch_main, summarize
from evaluate_dev_mcp import verify_exercise
from text_agent import SYSTEM


def predict_agent(item, model, base, timeout):
    start = time.perf_counter()
    result = {'id': item['id'], 'prediction': None, 'reason': None, 'status': 'request_failed'}
    try:
        actual = run({'problem': item['problem'], 'steps': item['steps']},
                     logging.getLogger('processbench_agent'), mode='mcp', input_type='text')
        result['agent_output'] = actual
        trace = actual['model_call']
        result['reason'] = actual['explanation']
        result['failure_reason'] = None
        if actual['status'] == 'diagnosis_failed':
            result['failure_reason'] = trace['status'] + ':' + str(trace.get('error_type', ''))
            if trace.get('error_type') in ('ValueError', 'JSONDecodeError', 'TypeError', 'KeyError', 'IndexError'):
                result['status'] = 'invalid_output'
        else:
            index = actual['first_error_step']
            if type(index) is not int or not (index == -1 or 0 <= index < len(item['steps'])):
                result.update(status='invalid_output', failure_reason='首错下标非法')
            else:
                result.update(status='success', prediction=index)
        result['tool_errors'] = [e for e in trace.get('tool_calls', []) if isinstance(e.get('result'), dict) and 'error' in e['result']]
        result['exercise_verified'] = verify_exercise(actual['exercise'])
    except Exception as exc:
        result['failure_reason'] = type(exc).__name__
    result['elapsed_seconds'] = round(time.perf_counter()-start, 4)
    return result


def summarize_agent(rows, total):
    summary = summarize(rows, total)
    outputs = [r.get('agent_output', {}) for r in rows]
    traces = [o.get('model_call', {}) for o in outputs]
    summary.update(entry="main.run(..., mode='mcp', input_type='text')",
        model_requests=sum(len(t.get('rounds', [])) for t in traces),
        mcp_tool_executions=sum(sum(bool(e.get('executed')) for e in t.get('tool_calls', [])) for t in traces),
        records_using_mcp=sum(any(e.get('executed') for e in t.get('tool_calls', [])) for t in traces),
        tool_error_records=sum(bool(r.get('tool_errors')) for r in rows),
        uncertain_labels=sum(o.get('label') == '待确认' for o in outputs),
        returned_exercises=sum(o.get('exercise') is not None for o in outputs),
        verified_exercises=sum(r.get('exercise_verified') is True for r in rows),
        note='待确认标签不影响合法首错预测评分；MCP执行错误单列。ProcessBench没有M17/M18分类标准，不计算错因分类准确率。')
    return summary


if __name__ == '__main__':
    paths = ['main.py', 'text_agent.py', 'tool_diagnosis.py', 'misconception_client.py',
             'misconception_server.py', 'model_diagnosis.py', 'remediation.py', 'equation.py']
    batch_main(predict_fn=predict_agent, summary_fn=summarize_agent,
        default_out='evaluation/processbench_agent', default_timeout=45,
        extra_manifest={'entry': 'main.run:text:mcp', 'system_prompt': SYSTEM,
                        'response_format': 'Agent工具循环，最终JSON校验',
                        'source_hashes': {p: hashlib.sha256(Path(__file__).with_name(p).read_bytes()).hexdigest() for p in paths}})
