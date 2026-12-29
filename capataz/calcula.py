# -*- coding: utf-8 -*-
"""Una cuenta, sin nada mas: numeros, operaciones, math y unas pocas funciones. Para el critico y el planificador, que
hacian las cuentas de cabeza (un plan dijo «100 °F son 36,5 °C»). No ejecuta nada que no sea una cuenta.

    python3 calcula.py "(100 - 32) * 5 / 9"
"""
import ast
import math
import operator as op
import sys

OPS = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.FloorDiv: op.floordiv, ast.Mod: op.mod, ast.Pow: op.pow,
       ast.USub: op.neg, ast.UAdd: op.pos, ast.Lt: op.lt, ast.LtE: op.le, ast.Gt: op.gt, ast.GtE: op.ge, ast.Eq: op.eq, ast.NotEq: op.ne}
NOMBRES = {**{k: getattr(math, k) for k in dir(math) if not k.startswith('_')}, 'round': round, 'abs': abs, 'min': min, 'max': max, 'sum': sum, 'len': len,
           'int': int, 'float': float, 'True': True, 'False': False}


def vale(n):
    if isinstance(n, ast.Expression):
        return vale(n.body)
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
        return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in OPS:
        a, b = vale(n.left), vale(n.right)
        if isinstance(n.op, ast.Pow) and abs(b) > 1000:
            raise ValueError('potencia demasiado grande')
        return OPS[type(n.op)](a, b)
    if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
        return OPS[type(n.op)](vale(n.operand))
    if isinstance(n, ast.Compare) and all(type(o) in OPS for o in n.ops):
        a = vale(n.left)
        for o, c in zip(n.ops, n.comparators):
            b = vale(c)
            if not OPS[type(o)](a, b):
                return False
            a = b
        return True
    if isinstance(n, (ast.List, ast.Tuple)):
        return [vale(x) for x in n.elts]
    if isinstance(n, ast.Name) and n.id in NOMBRES:
        return NOMBRES[n.id]
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in NOMBRES and not n.keywords:
        return NOMBRES[n.func.id](*[vale(x) for x in n.args])
    raise ValueError('eso no es una cuenta: %s' % type(n).__name__)


if __name__ == '__main__':
    t = ' '.join(sys.argv[1:]).replace(',', '.') if ',' in ' '.join(sys.argv[1:]) and '(' not in ' '.join(sys.argv[1:]) else ' '.join(sys.argv[1:])
    try:
        print(repr(vale(ast.parse(t, mode='eval'))))
    except (SyntaxError, ValueError, TypeError, ZeroDivisionError, OverflowError) as e:
        print('no se puede: %s' % e)
        sys.exit(1)
