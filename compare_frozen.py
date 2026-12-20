"""同一冻结输入对比 rule/model/mcp；标签仅用于运行后的评分。"""
import argparse
import hashlib
import json
import logging
import os
from pathlib import Path
import time
from datetime import datetime, timezone
from main import run
from evaluate_dev_mcp import verify_exercise

MODES = ('rule', 'model', 'mcp')


def ratio(numerator, denominator):
    return {'correct_or_passed': numerator, 'denominator': denominator,
            'rate': numerator / denominator if denominator else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, default=Path('examples/dev_eval_inputs.json'))
    parser.add_argument('--gold', type=Path, default=Path('examples/dev_eval_gold.json'))
    parser.add_argument('--out', type=Path, default=Path('evaluation/frozen_comparison'))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    def save(name, value):
        (args.out/name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    input_bytes, gold_bytes = args.inputs.read_bytes(), args.gold.read_bytes()
    inputs = json.loads(input_bytes.decode('utf-8-sig'))
    if len({r['id'] for r in inputs}) != len(inputs):
        raise ValueError('输入存在重复id')
    (args.out/'inputs.snapshot.json').write_bytes(input_bytes)
    (args.out/'gold.snapshot.json').write_bytes(gold_bytes)
    save('manifest.json', {'started_utc': datetime.now(timezone.utc).isoformat(),
        'inputs_path': str(args.inputs.resolve()), 'gold_path': str(args.gold.resolve()),
        'inputs_sha256': hashlib.sha256(input_bytes).hexdigest(),
        'gold_sha256': hashlib.sha256(gold_bytes).hexdigest(),
        'model': os.getenv('DIAGNOSIS_MODEL'), 'base_url': os.getenv('OPENAI_BASE_URL'),
        'modes': MODES, 'retries': 0,
        'settings': '两个模型组使用现有适配器默认采样参数和45秒请求超时；固定版提供候选，MCP版允许检索。',
        'source_hashes': {p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in
            ['main.py', 'diagnosis.py', 'model_diagnosis.py', 'tool_diagnosis.py', 'equation.py', 'remediation.py']}})
    logging.basicConfig(filename=args.out/'run.log', filemode='w', encoding='utf-8', level=logging.INFO)
    rows = []
    for item in inputs:
        row = {'id': item['id'], 'input': {'original': item['original'], 'steps': item['steps']}, 'versions': {}}
        for mode in MODES:
            start = time.perf_counter()
            entry = {'actual': None, 'failure_reason': None}
            try:
                actual = run(json.loads(json.dumps(row['input'])), logging.getLogger('compare'), mode)
                entry['actual'] = actual
                trace = actual['model_call']
                if trace['status'] in ('failed', 'not_configured', 'limit_reached'):
                    entry['failure_reason'] = trace['status'] + ':' + str(trace.get('http_status', trace.get('error_type', '')))
                if any(isinstance(e.get('result'), dict) and 'error' in e['result'] for e in trace.get('tool_calls', [])):
                    entry['failure_reason'] = 'tool_execution_error'
                entry['exercise_verified'] = verify_exercise(actual['exercise'])
            except Exception as exc:
                entry['failure_reason'] = type(exc).__name__
            entry['elapsed_seconds'] = round(time.perf_counter()-start, 4)
            row['versions'][mode] = entry
            print(item['id'], mode, (entry['actual'] or {}).get('label'), entry['failure_reason'], flush=True)
        rows.append(row)
        save('predictions.json', rows)
    gold = json.loads(gold_bytes.decode('utf-8-sig'))  # 此处才解析标准答案。
    if set(gold) != {r['id'] for r in rows}:
        raise ValueError('评分标准与输入id不一致')
    for row in rows:
        row['expected'] = gold[row['id']]
        for entry in row['versions'].values():
            actual = entry['actual'] or {}
            # 有运行失败的记录按未完成判错，但仍保留实际输出供检查。
            ok = entry['failure_reason'] is None
            entry['first_error_correct'] = bool(ok and 'first_error_step' in actual and actual['first_error_step'] == row['expected']['first_error_step'])
            entry['diagnosis_correct'] = bool(ok and 'label' in actual and actual['label'] == row['expected']['label'])
            entry['joint_correct'] = entry['first_error_correct'] and entry['diagnosis_correct']
    summary = {'total': len(rows), 'versions': {}, 'mcp_comparisons': {},
        'definitions': '首错分母=全部题；错因分母=有标签错题；补救覆盖分母=有标签错题；验算通过率分母=返回补救题数。失败和待确认不剔除。MCP增退按首错与标签同时正确判定。'}
    errors = [r for r in rows if r['expected']['label'] is not None]
    for mode in MODES:
        entries = [r['versions'][mode] for r in rows]
        returned = [e for e in entries if (e['actual'] or {}).get('exercise') is not None]
        summary['versions'][mode] = {
            'first_error_accuracy': ratio(sum(e['first_error_correct'] for e in entries), len(rows)),
            'diagnosis_accuracy': ratio(sum(r['versions'][mode]['diagnosis_correct'] for r in errors), len(errors)),
            'exercise_coverage': ratio(sum((r['versions'][mode]['actual'] or {}).get('exercise') is not None for r in errors), len(errors)),
            'verification_pass_rate': ratio(sum(e.get('exercise_verified') is True for e in returned), len(returned)),
            'uncertain_ids': [r['id'] for r in rows if (r['versions'][mode]['actual'] or {}).get('label') == '待确认'],
            'failures': [{'id': r['id'], 'reason': r['versions'][mode]['failure_reason']} for r in rows if r['versions'][mode]['failure_reason']],
            'no_exercise_ids': [r['id'] for r in rows if (r['versions'][mode]['actual'] or {}).get('exercise') is None],
            'total_seconds': round(sum(e['elapsed_seconds'] for e in entries), 4)}
    for baseline in ('rule', 'model'):
        summary['mcp_comparisons'][baseline] = {
            'improved_ids': [r['id'] for r in rows if r['versions']['mcp']['joint_correct'] and not r['versions'][baseline]['joint_correct']],
            'regressed_ids': [r['id'] for r in rows if not r['versions']['mcp']['joint_correct'] and r['versions'][baseline]['joint_correct']]}
    save('results.json', rows)
    save('summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
