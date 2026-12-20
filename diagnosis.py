"""诊断边界：仅实现可解释的 M17 规则；未来可替换为模型适配器。"""
import ast
import sympy as sp
from equation import expression, equation


def diagnose(previous, current):
    before = previous.split('=')
    after = equation(current)
    for side in (0, 1):
        tree = ast.parse(before[side].strip(), mode='eval').body
        if not isinstance(tree, ast.BinOp) or not isinstance(tree.op, ast.Mult):
            continue
        for factor, bracket in ((tree.left, tree.right), (tree.right, tree.left)):
            if not isinstance(bracket, ast.BinOp) or not isinstance(bracket.op, (ast.Add, ast.Sub)):
                continue
            k = expression(ast.unparse(factor))
            a = expression(ast.unparse(bracket.left))
            b = expression(ast.unparse(bracket.right))
            if k.free_symbols or not a.free_symbols or b.free_symbols:
                continue
            b *= -1 if isinstance(bracket.op, ast.Sub) else 1
            if (sp.simplify(after[side] - (k*a+b)) == 0
                    and sp.simplify(after[1-side] - expression(before[1-side])) == 0):
                return {'label': 'M17', 'explanation': f'分配律漏乘：括号里的 {b} 也要乘 {k}，应得到 {sp.expand(k*(a+b))}。'}
    return {'label': '待确认', 'explanation': '相邻方程解集改变，但现有规则无法确定具体错因。'}
