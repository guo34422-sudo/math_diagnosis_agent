"""验算边界：安全读取有限的算术语法，用 SymPy 比较实数解集。"""
import ast
import sympy as sp

X = sp.Symbol('x', real=True)


class UnsupportedInput(ValueError):
    pass


def expression(text):
    # 不用 eval / sympify 直接执行用户字符串；仅允许以下 AST 节点。
    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return sp.Rational(str(node.value))
        if isinstance(node, ast.Name) and node.id == 'x':
            return X
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            return visit(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        if isinstance(node, ast.BinOp):
            a, b = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                return a + b
            if isinstance(node.op, ast.Sub):
                return a - b
            if isinstance(node.op, ast.Mult):
                return a * b
            if isinstance(node.op, ast.Div) and not b.has(X) and b != 0:
                return a / b
        raise UnsupportedInput('仅支持 x、数字、括号和 + - * /；除数必须为非零常数。')
    try:
        value = visit(ast.parse(text.strip(), mode='eval').body)
        if not value.is_polynomial(X) or sp.Poly(value, X).degree() > 1:
            raise UnsupportedInput('仅支持一元一次方程，不支持二次或更高次表达式。')
        return value
    except (SyntaxError, TypeError, ZeroDivisionError) as exc:
        raise UnsupportedInput('表达式格式有误。乘法请显式写 *。') from exc


def equation(text):
    if not isinstance(text, str) or len(text) > 500 or text.count('=') != 1:
        raise UnsupportedInput('每个方程须为不超过500字符、恰有一个等号的字符串。')
    left, right = map(expression, text.split('='))
    if not (left.has(X) or right.has(X)):
        raise UnsupportedInput('方程必须包含未知数 x。')
    return left, right


def solutions(text):
    left, right = equation(text)
    # 恒等式得到 Reals，矛盾式得到 EmptySet，也能正确比较。
    return sp.solveset(left - right, X, domain=sp.S.Reals)
