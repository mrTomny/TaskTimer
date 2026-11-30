"""Pure, local arithmetic for visual demo only. No TaskTimer data or persistence."""
from __future__ import annotations
import ast
from decimal import Decimal, DivisionByZero, InvalidOperation, localcontext

MAX_LENGTH = 80
MAX_ABS = Decimal('1000000000000')


class DemoExpressionError(ValueError):
    """Unsupported expression or unsafe numeric range."""


def _number(node: ast.AST, depth: int = 0) -> Decimal:
    if depth > 18:
        raise DemoExpressionError('Слишком сложное выражение')
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        v = Decimal(str(node.value))
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        v = _number(node.operand, depth + 1)
        if isinstance(node.op, ast.USub):
            v = -v
    elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
        left, right = _number(node.left, depth + 1), _number(node.right, depth + 1)
        if isinstance(node.op, ast.Add):
            v = left + right
        elif isinstance(node.op, ast.Sub):
            v = left - right
        elif isinstance(node.op, ast.Mult):
            v = left * right
        else:
            if right == 0:
                raise DemoExpressionError('Деление на ноль')
            v = left / right
    else:
        raise DemoExpressionError('Допустимы только +, −, ×, ÷ и скобки')
    if not v.is_finite() or abs(v) > MAX_ABS:
        raise DemoExpressionError('Число слишком большое')
    return v


def calculate(expression: str) -> Decimal:
    text = expression.strip().replace('×', '*').replace('÷', '/').replace('−', '-')
    text = text.replace(',', '.')
    if not text or len(text) > MAX_LENGTH:
        raise DemoExpressionError('Проверь выражение')
    try:
        with localcontext() as ctx:
            ctx.prec = 24
            tree = ast.parse(text, mode='eval')
            return _number(tree.body)
    except (SyntaxError, InvalidOperation, DivisionByZero, ZeroDivisionError, OverflowError) as exc:
        raise DemoExpressionError('Проверь выражение') from exc


def format_result(value: Decimal) -> str:
    plain = format(value.normalize(), 'f')
    if '.' in plain:
        plain = plain.rstrip('0').rstrip('.')
    if plain == '-0':
        plain = '0'
    left, sep, right = plain.partition('.')
    sign = '-' if left.startswith('-') else ''
    left = left.lstrip('-')
    groups = []
    while len(left) > 3:
        groups.append(left[-3:]); left = left[:-3]
    groups.append(left)
    out = sign + ' '.join(reversed(groups))
    return out + (',' + right if sep else '')


DEMO_HISTORY = (
    ('1250 + 480', '1 730'),
    ('60 × 2', '120'),
)
