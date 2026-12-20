"""固定 Workflow：验算 → 首错诊断 → 补救题验证 → JSON。"""
import argparse
import json
import logging
from pathlib import Path
from equation import UnsupportedInput, solutions
from diagnosis import diagnose
from remediation import remediate
from model_diagnosis import diagnose_model
from tool_diagnosis import diagnose_tools


def run(data, logger, mode='rule', input_type='equation'):
    if input_type == 'text':
        from text_agent import run_text
        return run_text(data, logger, mode)
    if input_type != 'equation':
        raise UnsupportedInput('input_type必须为equation或text')
    if mode not in ('rule', 'model', 'tools', 'mcp'):
        raise ValueError('诊断模式必须为 rule、model、tools 或 mcp。')
    if not isinstance(data, dict) or not isinstance(data.get('steps'), list) or 'original' not in data:
        raise UnsupportedInput('输入需要 original 字符串和 steps 字符串数组。')
    equations = [data['original'], *data['steps']]
    # 先校验所有步骤，避免遗漏首错之后的超范围输入。
    sets = []
    for i, text in enumerate(equations):
        try:
            result = solutions(text)
        except UnsupportedInput as exc:
            raise UnsupportedInput(f'第{i}步：{exc}') from exc
        sets.append(result)
        logger.info('第%s步 %s；实数解集=%s', i, text, result)
    first = None
    comparisons = []
    for i in range(1, len(sets)):
        equal = sets[i-1] == sets[i]
        comparisons.append({'step': i, 'equivalent': equal})
        logger.info('第%s→%s步：解集%s', i-1, i, '相同' if equal else '改变')
        if not equal and first is None:
            first = i
    if first is None:
        diagnosis = {'label': None, 'explanation': '未发现错误：每一步与前一步的实数解集相同。'}
    elif mode == 'mcp':
        diagnosis = diagnose_tools(equations[first-1], equations[first], logger, backend='mcp')
    elif mode == 'tools':
        diagnosis = diagnose_tools(equations[first-1], equations[first], logger)
    elif mode == 'model':
        diagnosis = diagnose_model(equations[first-1], equations[first], logger)
    else:
        diagnosis = diagnose(equations[first-1], equations[first])
    diagnosis.setdefault('model_call', {'attempted': False, 'response_received': False,
                                       'status': 'skipped_no_error' if first is None else 'rule_mode'})
    logger.info('首错步=%s；诊断=%s', first, diagnosis)
    exercise = remediate(diagnosis['label'])
    logger.info('补救与验证=%s', exercise if exercise else '无需生成或暂无对应规则')
    return {'status': 'error_found' if first is not None else 'no_error',
            'first_error_step': first, 'diagnosis_mode': mode, **diagnosis, 'exercise': exercise,
            'exercise_status': '已验证' if exercise else ('无需补救' if first is None else '暂无对应变式题'),
            'verification': {'solution_sets': list(map(str, sets)), 'comparisons': comparisons}}


def main():
    parser = argparse.ArgumentParser(description='一元一次方程错因诊断原型')
    parser.add_argument('input', type=Path)
    parser.add_argument('--diagnosis', choices=['rule', 'model', 'tools', 'mcp'], default='rule')
    parser.add_argument('--input-type', choices=['equation', 'text'], default='equation')
    args = parser.parse_args()
    Path('logs').mkdir(exist_ok=True)
    logging.basicConfig(filename=Path('logs') / (args.input.stem + '.' + args.diagnosis + '.log'),
                        filemode='w', encoding='utf-8', level=logging.INFO,
                        format='%(levelname)s %(message)s')
    try:
        result = run(json.loads(args.input.read_text(encoding='utf-8-sig')), logging.getLogger(), args.diagnosis, args.input_type)
    except (UnsupportedInput, OSError, ValueError, RecursionError) as exc:
        result = {'status': 'unsupported_or_invalid_input', 'message': str(exc)}
        logging.error('输入未处理：%s', exc)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2 if result['status'] in ('unsupported_or_invalid_input', 'diagnosis_failed') else 0


if __name__ == '__main__':
    raise SystemExit(main())
