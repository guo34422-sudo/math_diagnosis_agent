"""保守的完整过程评测：标签仅在 score() 内使用，不传给转换器或 Agent。

仅接收题面独立给出一个方程、每个原始步骤完整表达为同一变量方程的记录。
不从学生推导建立基准，不截断文字建模/算术步骤，不填充虚构步骤。
这是可审计的语法适配器，不是通用应用题语义转换器。
"""
import argparse
from collections import Counter
import hashlib
import json
import logging
from pathlib import Path
import re
from equation import equation
from main import run


def normalize(text):
    text = text.strip().replace('\\(', '').replace('\\)', '').replace('$', '')
    text = text.replace('×', '*').replace('−', '-')
    return re.sub(r'(?<=\d)x', '*x', text).strip()


def convert(problem, steps):
    """只接收题面和原始步骤；无 label 或预测参数。"""
    reasons = []
    try:
        original = normalize(problem)
        equation(original)
    except (ValueError, TypeError, RecursionError):
        original = None
        reasons.append('no_independent_equation_baseline')
    converted = []
    mapping = []
    for index, step in enumerate(steps):
        try:
            value = normalize(step)
            equation(value)
        except (ValueError, TypeError, RecursionError):
            value = None
        mapping.append({'source_step_index': index, 'original_step': step,
                        'agent_step': index + 1 if value is not None else None,
                        'equation': value})
        converted.append(value)
    if not steps or any(value is None for value in converted):
        reasons.append('steps_require_semantic_conversion_or_dropping')
    if reasons:
        # 不把局部可解析步骤伪称为已接受的映射。
        for item in mapping:
            item['agent_step'] = None
        return None, mapping, reasons
    return {'original': original, 'steps': converted}, mapping, []


def score(label, output, mapping):
    """Agent步号通过显式映射转回原始steps下标，绝不统一加1。"""
    first = output['first_error_step']
    prediction = -1 if first is None else next(
        item['source_step_index'] for item in mapping if item['agent_step'] == first)
    return {'gold_label': label, 'predicted_label': prediction, 'correct': prediction == label}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=Path(r'D:\Desktop\数据-基础\数据\processbench\gsm8k.jsonl'))
    parser.add_argument('--out', type=Path, default=Path('evaluation/processbench'))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    records = [json.loads(line) for line in args.data.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    # 建立无标签视图，过滤阶段永远不接触 label/final_answer_correct。
    public = [{k: r[k] for k in ('id', 'problem', 'steps')} for r in records]
    screened = []
    for row in public:
        data, mapping, reasons = convert(row['problem'], row['steps'])
        group = hashlib.sha256(row['problem'].encode('utf-8')).hexdigest()[:16]
        screened.append({**row, 'group_id': group, 'supported': data is not None,
                         'agent_input': data, 'mapping': mapping, 'skip_reasons': reasons})
    def save(name, value):
        (args.out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    save('screening.json', screened)
    groups = {}
    for row in screened:
        groups.setdefault(row['group_id'], []).append(row['id'])
    save('groups.json', groups)
    eligible = [i for i, row in enumerate(screened) if row['supported']]
    results = []
    # 同一题面同一组；最多5条试跑后，用相同执行/评分路径跑其余记录。
    eligible.sort(key=lambda i: (screened[i]['group_id'], i))
    for position, index in enumerate(eligible):
        row = screened[index]
        result = {**row, 'phase': 'pilot' if position < 5 else 'remaining'}
        try:
            output = run(row['agent_input'], logging.getLogger('evaluation'), 'rule')
            result.update(agent_output=output, **score(records[index]['label'], output, row['mapping']))
        except Exception as exc:
            result.update(failure=type(exc).__name__ + ': ' + str(exc), correct=False)
        results.append(result)
        if position < 5:
            print(json.dumps(result, ensure_ascii=False, indent=2))
    save('results.json', results)
    save('pilot.json', results[:5])
    summary = {'total_records': len(records), 'problem_groups': len(groups),
        'evaluable_records': len(eligible), 'skipped_records': len(records)-len(eligible),
        'coverage': len(eligible)/len(records) if records else None,
        'first_error_accuracy': sum(r['correct'] for r in results)/len(results) if results else None,
        'runtime_failures': sum('failure' in r for r in results),
        'agent_calls': len(results), 'pilot_records': min(5, len(results)),
        'primary_skip_reasons': dict(Counter(r['skip_reasons'][0] for r in screened if not r['supported'])),
        'all_skip_reasons_nonexclusive': dict(Counter(reason for r in screened for reason in r['skip_reasons'])),
        'scope': '保守完整方程序列转换；0覆盖不等于数据中没有可用一元方程求解的题。',
        'mode': 'rule；首错定位与其他模式共用SymPy，不调用外部模型',
        'source_sha256': hashlib.sha256(args.data.read_bytes()).hexdigest()}
    save('summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
