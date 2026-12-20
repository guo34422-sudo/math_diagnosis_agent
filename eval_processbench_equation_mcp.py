"""原方程Agent MCP入口的原始ProcessBench适配检查，不做语义转换。"""
import argparse
import json
import logging
from pathlib import Path
import time
from main import run
from equation import UnsupportedInput


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=Path(r'D:\Desktop\数据-基础\数据\processbench\gsm8k.jsonl'))
    args = parser.parse_args()
    if not args.data.is_file():
        parser.error(f'数据文件不存在：{args.data.resolve()}')
    rows = [json.loads(line) for line in args.data.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    out = Path('evaluation/processbench_equation_mcp')
    out.mkdir(parents=True, exist_ok=True)
    results = []
    for item in rows:
        start = time.perf_counter()
        record = {'id': item['id'], 'prediction': None, 'status': None}
        data = {'original': item['problem'], 'steps': item['steps']}
        try:
            actual = run(data, logging.getLogger('equation_mcp_eval'), mode='mcp')
            record['actual'] = actual
            first = actual['first_error_step']
            # 一对一保留原始steps；Agent学生步号1对应源下标0。
            mapping = {i+1: i for i in range(len(item['steps']))}
            record['prediction'] = -1 if first is None else mapping[first]
            record['status'] = 'success'
        except UnsupportedInput as exc:
            record.update(status='unsupported_input', failure_reason=str(exc))
        except Exception as exc:
            record.update(status='runtime_failure', failure_reason=type(exc).__name__)
        record['elapsed_seconds'] = round(time.perf_counter()-start, 6)
        record['label'] = item['label']
        record['correct'] = record['status'] == 'success' and record['prediction'] == item['label']
        results.append(record)
    valid = [r for r in results if r['status'] == 'success']
    correct = sum(r['correct'] for r in results)
    summary = {'entry': "main.run(data, logger, mode='mcp')", 'source': str(args.data.resolve()),
        'total': len(rows), 'agent_invocations': len(results), 'valid_predictions': len(valid),
        'unsupported_input': sum(r['status']=='unsupported_input' for r in results),
        'runtime_failures': sum(r['status']=='runtime_failure' for r in results),
        'correct': correct, 'full_accuracy_counting_rejections_as_wrong': correct/len(rows) if rows else None,
        'valid_accuracy': correct/len(valid) if valid else None,
        'model_attempts': sum(bool(r.get('actual',{}).get('model_call',{}).get('attempted')) for r in results),
        'mcp_tool_executions': sum(sum(bool(e.get('executed')) for e in r.get('actual',{}).get('model_call',{}).get('tool_calls',[])) for r in results),
        'note': '原始文字题面无法解析为方程时在模型/MCP调用之前退出；拒绝计错所得比例不代表支持范围内的推理准确率。'}
    for name, value in [('results.json',results),('summary.json',summary)]:
        (out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    if results:
        print(json.dumps(results[0],ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
