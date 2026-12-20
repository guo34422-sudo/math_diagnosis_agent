"""同一批开发样例运行两种模式；完整请求和输出保存到报告。"""
import json
import logging
from pathlib import Path
from main import run


def main():
    Path('logs').mkdir(exist_ok=True)
    logging.basicConfig(filename='logs/comparison.log', filemode='w', encoding='utf-8', level=logging.INFO)
    reports = []
    for name in ('distribution_error', 'distribution_error_step2', 'transposition_error', 'all_correct'):
        data = json.loads(Path(f'examples/{name}.json').read_text(encoding='utf-8-sig'))
        for mode in ('rule', 'model'):
            result = run(data, logging.getLogger(), mode)
            reports.append({'example': name, 'result': result})
            print(name, mode, '首错=', result['first_error_step'], '标签=', result['label'],
                  '模型状态=', result['model_call']['status'], '变式题=', result['exercise_status'])
    Path('logs/comparison.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
