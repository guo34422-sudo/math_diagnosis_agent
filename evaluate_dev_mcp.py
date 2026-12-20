"""运行现有 MCP Agent 后才加载评分标准；无模拟、无重试挑结果。"""
import json
import logging
from pathlib import Path
import sympy as sp
from main import run
from equation import X, equation, solutions


def verify_exercise(exercise):
    if exercise is None:
        return None
    try:
        problem = exercise['problem']
        solved = solutions(problem)
        left, right = equation(problem)
        answer_set = solutions(exercise['answer'])
        unique = isinstance(solved, sp.FiniteSet) and len(solved) == 1
        substituted = unique and sp.simplify((left-right).subs(X, next(iter(solved)))) == 0
        return bool(unique and solved == answer_set and substituted
                    and all(solutions(step) == solved for step in exercise['worked_steps'])
                    and exercise['verification'].get('passed') is True)
    except (ValueError, KeyError, TypeError):
        return False


def main():
    root = Path(__file__).resolve().parent
    out = root / 'evaluation' / 'dev_mcp'
    out.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=out/'run.log', filemode='w', encoding='utf-8', level=logging.INFO)
    inputs = json.loads((root/'examples/dev_eval_inputs.json').read_text(encoding='utf-8'))
    results = []
    for item in inputs:
        # 显式白名单：输入不包含 id、标签、标准首错步。
        data = {'original': item['original'], 'steps': item['steps']}
        row = {'id': item['id'], 'agent_input': data, 'failure': None}
        try:
            result = run(data, logging.getLogger('dev_eval'), mode='mcp')
            row['actual'] = result
            trace = result['model_call']
            if trace['status'] in ('failed', 'not_configured', 'limit_reached'):
                row['failure'] = trace['status']
            if any('error' in event.get('result', {}) for event in trace.get('tool_calls', [])):
                row['failure'] = 'tool_execution_error'
            row['exercise_verified_independently'] = verify_exercise(result['exercise'])
        except Exception as exc:
            row.update(actual=None, failure=type(exc).__name__, exercise_verified_independently=None)
        results.append(row)
        (out/'predictions.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
        print(item['id'], '运行完成', row['failure'] or '正常', flush=True)
    # 只有全部预测完成后，评分器才打开 gold 文件。
    gold = json.loads((root/'examples/dev_eval_gold.json').read_text(encoding='utf-8'))
    for row in results:
        expected = gold[row['id']]
        actual = row['actual'] or {}
        row['expected'] = expected
        row['first_error_correct'] = 'first_error_step' in actual and actual['first_error_step'] == expected['first_error_step']
        row['label_correct'] = 'label' in actual and actual['label'] == expected['label']
        row['passed'] = bool(not row['failure'] and row['first_error_correct'] and row['label_correct']
                             and (expected['label'] is None or row['exercise_verified_independently'] is True))
    errors = [r for r in results if r['expected']['label'] is not None]
    summary = {'total': len(results), 'first_error_correct': sum(r['first_error_correct'] for r in results),
        'diagnosis_correct': sum(r['label_correct'] for r in errors), 'diagnosis_denominator': len(errors),
        'returned_exercises': sum(bool((r['actual'] or {}).get('exercise')) for r in results),
        'sympy_verified_exercises': sum(r['exercise_verified_independently'] is True for r in results),
        'no_exercise': [r['id'] for r in results if r['actual'] and r['actual']['exercise'] is None],
        'runtime_failures': [{'id': r['id'], 'reason': r['failure']} for r in results if r['failure']],
        'note': '开发样例，非ProcessBench成绩；未返回输出的运行失败不归入无补救题列表。'}
    for name, value in [('results.json', results), ('summary.json', summary)]:
        (out/name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
