"""真实调用 SymPy 验证三个模板；仅临时切换内存模板，不改默认题库。"""
import json
from pathlib import Path
from remediation import TEMPLATES, remediate


def main():
    reports = []
    for label, problem in [('M17', '3*(x+2)=12'), ('M18', '4*x-7=23'), ('M18', '4*x+7=23')]:
        original = TEMPLATES[label]
        try:
            TEMPLATES[label] = {'problem': problem}
            reports.append({'label': label, 'exercise': remediate(label)})
        finally:
            TEMPLATES[label] = original
    output = json.dumps(reports, ensure_ascii=False, indent=2)
    Path('logs').mkdir(exist_ok=True)
    Path('logs/remediation_templates.json').write_text(output, encoding='utf-8')
    print(output)


if __name__ == '__main__':
    main()
