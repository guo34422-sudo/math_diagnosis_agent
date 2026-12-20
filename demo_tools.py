"""真实工具调用演示；不注入模拟响应。"""
import json
import logging
from pathlib import Path
from main import run


def main():
    Path('logs').mkdir(exist_ok=True)
    logging.basicConfig(filename='logs/tools_demo.log', filemode='w', encoding='utf-8', level=logging.INFO)
    reports = []
    for name in ('transposition_error', 'distribution_error', 'all_correct'):
        data = json.loads(Path(f'examples/{name}.json').read_text(encoding='utf-8-sig'))
        result = run(data, logging.getLogger(), 'tools')
        reports.append({'example': name, 'result': result})
        Path('logs/tools_demo.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(reports[-1], ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    main()
