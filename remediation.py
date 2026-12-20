"""出题验证边界：题库候选必须经过符号求解和代回验证。"""
import sympy as sp
from equation import X, equation, solutions

TEMPLATES = {
    'M17': {'problem': '3*(x-2)=12'},
    'M18': {'problem': '4*x+7=23'},
}


def remediate(label):
    template = TEMPLATES.get(label)
    if template is None:
        return None
    problem = template['problem']
    result = solutions(problem)
    unique = isinstance(result, sp.FiniteSet) and len(result) == 1
    answer = next(iter(result)) if unique else None
    left, right = equation(problem)
    substituted = unique and sp.simplify((left-right).subs(X, answer)) == 0
    checks = {}
    if label == 'M17':
        instruction = '用分配律展开括号，再求 x。'
        expanded = f'{sp.expand(left)}={sp.expand(right)}'.replace(' ', '')
        steps = [expanded]
        checks['expansion_equivalent'] = bool(solutions(expanded) == result)
    elif label == 'M18':
        # 当前支持左侧 ax+b、右侧常数 c，且 a 非零。
        poly = sp.Poly(left, X)
        if poly.degree() != 1 or right.has(X):
            raise ValueError('M18练习模板仅支持 ax+b=c（a非零，右侧为常数）。')
        b = poly.nth(0)  # 带符号的常数项，如 -7，不取绝对值。
        if b > 0:
            operation, sign, amount = '减', '-', b
        elif b < 0:
            operation, sign, amount = '加', '+', -b
        else:
            operation, sign, amount = '', '', sp.S.Zero
        instruction = (f'先写出等式两边同时{operation}{amount}后的方程，再求 x。'
                       if b != 0 else '左边常数项已经为0，无需移项，直接求 x。')
        raw_left, raw_right = problem.split('=')
        new_left, new_right = sp.expand(left-b), sp.expand(right-b)
        simplified = f'{new_left}={new_right}'.replace(' ', '')
        unsimplified = f'{raw_left}{sign}{amount}={raw_right}{sign}{amount}'
        steps = [unsimplified, simplified] if b != 0 else [simplified]
        checks['left_constant_eliminated'] = bool(sp.Poly(new_left, X).nth(0) == 0)
    else:
        return None
    steps.append(f'x={answer}')
    step_equivalent = unique and all(solutions(step) == result for step in steps)
    valid = bool(unique and answer.is_real and substituted and step_equivalent and all(checks.values()))
    if not valid:
        raise ValueError('补救题未通过验证。')
    verification = {
        'solution_set': str(result), 'unique_real_solution': bool(unique and answer.is_real),
        'substitution_passed': bool(substituted), 'steps_equivalent': bool(step_equivalent),
        **checks, 'passed': valid}
    return {'problem': problem, 'instruction': instruction,
            'worked_steps': steps, 'answer': f'x={answer}',
            'verification': verification}
