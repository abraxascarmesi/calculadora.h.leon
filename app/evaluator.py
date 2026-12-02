"""
Evaluador seguro de expresiones matemáticas.

No usa eval(): analiza la expresión con el módulo `ast` y sólo permite
números, operadores aritméticos, constantes y funciones de una lista blanca.
"""
from __future__ import annotations

import ast
import math
import operator
import re
from typing import Callable, Dict

MAX_EXPRESSION_LENGTH = 500
MAX_EXPONENT = 10_000
MAX_FACTORIAL = 170  # 171! desborda float


class CalculationError(ValueError):
    """Error controlado durante el cálculo (se devuelve al cliente como 400)."""


# --------------------------------------------------------------------------- #
# Funciones disponibles
# --------------------------------------------------------------------------- #
def _factorial(x: float) -> float:
    if x < 0 or x != int(x):
        raise CalculationError("El factorial sólo está definido para enteros no negativos")
    if x > MAX_FACTORIAL:
        raise CalculationError(f"Factorial demasiado grande (máximo {MAX_FACTORIAL}!)")
    return float(math.factorial(int(x)))


def _nroot(x: float, n: float) -> float:
    if n == 0:
        raise CalculationError("El índice de la raíz no puede ser 0")
    if x < 0 and int(n) == n and int(n) % 2 == 1:
        return -((-x) ** (1 / n))
    if x < 0:
        raise CalculationError("Raíz par de un número negativo")
    return x ** (1 / n)


def _log(x: float, base: float = 10) -> float:
    if x <= 0:
        raise CalculationError("El logaritmo sólo está definido para x > 0")
    return math.log(x, base)


def _ln(x: float) -> float:
    if x <= 0:
        raise CalculationError("El logaritmo natural sólo está definido para x > 0")
    return math.log(x)


def _sqrt(x: float) -> float:
    if x < 0:
        raise CalculationError("Raíz cuadrada de un número negativo")
    return math.sqrt(x)


def build_functions(angle_mode: str) -> Dict[str, Callable[..., float]]:
    """Construye la tabla de funciones según el modo angular (deg/rad)."""
    deg = angle_mode == "deg"
    to_rad = math.radians if deg else (lambda v: v)
    from_rad = math.degrees if deg else (lambda v: v)

    def _tan(x: float) -> float:
        r = to_rad(x)
        if math.isclose(math.cos(r), 0.0, abs_tol=1e-12):
            raise CalculationError("Tangente indefinida para ese ángulo")
        return math.tan(r)

    def _asin(x: float) -> float:
        if not -1 <= x <= 1:
            raise CalculationError("asin sólo acepta valores entre -1 y 1")
        return from_rad(math.asin(x))

    def _acos(x: float) -> float:
        if not -1 <= x <= 1:
            raise CalculationError("acos sólo acepta valores entre -1 y 1")
        return from_rad(math.acos(x))

    return {
        # Trigonométricas
        "sin": lambda x: math.sin(to_rad(x)),
        "cos": lambda x: math.cos(to_rad(x)),
        "tan": _tan,
        "asin": _asin,
        "acos": _acos,
        "atan": lambda x: from_rad(math.atan(x)),
        # Hiperbólicas
        "sinh": math.sinh,
        "cosh": math.cosh,
        "tanh": math.tanh,
        # Exponenciales y logaritmos
        "log": _log,
        "ln": _ln,
        "log2": lambda x: _log(x, 2),
        "exp": math.exp,
        # Potencias y raíces
        "sqrt": _sqrt,
        "cbrt": lambda x: _nroot(x, 3),
        "root": _nroot,
        "pow": lambda x, y: _power(x, y),
        # Varias
        "abs": abs,
        "fact": _factorial,
        "floor": math.floor,
        "ceil": math.ceil,
        "round": lambda x, n=0: round(x, int(n)),
        "mod": lambda a, b: _mod(a, b),
        "min": min,
        "max": max,
    }


CONSTANTS: Dict[str, float] = {
    "pi": math.pi,
    "π": math.pi,
    "e": math.e,
    "tau": math.tau,
    "phi": (1 + 5 ** 0.5) / 2,
}

FUNCTION_DOCS = {
    "sin": "Seno", "cos": "Coseno", "tan": "Tangente",
    "asin": "Arcoseno", "acos": "Arcocoseno", "atan": "Arcotangente",
    "sinh": "Seno hiperbólico", "cosh": "Coseno hiperbólico", "tanh": "Tangente hiperbólica",
    "log": "Logaritmo base 10 (o log(x, base))", "ln": "Logaritmo natural",
    "log2": "Logaritmo base 2", "exp": "e elevado a x",
    "sqrt": "Raíz cuadrada", "cbrt": "Raíz cúbica", "root": "Raíz n-ésima: root(x, n)",
    "pow": "Potencia: pow(x, y)", "abs": "Valor absoluto", "fact": "Factorial (también n!)",
    "floor": "Redondeo hacia abajo", "ceil": "Redondeo hacia arriba",
    "round": "Redondeo: round(x, decimales)", "mod": "Resto: mod(a, b)",
    "min": "Mínimo", "max": "Máximo",
}


# --------------------------------------------------------------------------- #
# Operadores
# --------------------------------------------------------------------------- #
def _power(a: float, b: float) -> float:
    if abs(b) > MAX_EXPONENT:
        raise CalculationError("Exponente demasiado grande")
    try:
        result = a ** b
    except OverflowError as exc:
        raise CalculationError("Resultado demasiado grande") from exc
    if isinstance(result, complex):
        raise CalculationError("El resultado es un número complejo")
    return result


def _div(a: float, b: float) -> float:
    if b == 0:
        raise CalculationError("División por cero")
    return a / b


def _mod(a: float, b: float) -> float:
    if b == 0:
        raise CalculationError("Módulo por cero")
    return a % b


BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: _div,
    ast.Mod: _mod,
    ast.Pow: _power,
}

UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}


# --------------------------------------------------------------------------- #
# Pre-procesado de la expresión
# --------------------------------------------------------------------------- #
_FACTORIAL_RE = re.compile(r"(\d+(?:\.\d+)?|(?<!\w)\([^()]*\)|[a-zA-Zπ_]\w*)!")


def _preprocess(expression: str) -> str:
    expr = expression.strip()
    replacements = {
        "×": "*", "÷": "/", "−": "-", "^": "**", "√": "sqrt",
    }
    for old, new in replacements.items():
        expr = expr.replace(old, new)
    # n! -> fact(n)  (se aplica repetidamente para casos como 3!!)
    prev = None
    while prev != expr:
        prev = expr
        expr = _FACTORIAL_RE.sub(r"fact(\1)", expr)
    # Porcentaje: 50% -> (50/100)
    expr = re.sub(r"(\d+(?:\.\d+)?)%", r"(\1/100)", expr)
    # Multiplicación implícita: 2pi, 2(3), )( , )2
    # (no se aplica a nombres como log2( ni a notación científica 1e5)
    expr = re.sub(r"(?<![\w.])(\d+(?:\.\d+)?)(?!e[+-]?\d)\s*([a-zA-Zπ(])", r"\1*\2", expr)
    expr = re.sub(r"\)\s*([\d(a-zA-Zπ])", r")*\1", expr)
    return expr


# --------------------------------------------------------------------------- #
# Evaluación
# --------------------------------------------------------------------------- #
def evaluate(expression: str, angle_mode: str = "deg", ans: float | None = None) -> float:
    """Evalúa una expresión matemática de forma segura y devuelve un float."""
    if not expression or not expression.strip():
        raise CalculationError("La expresión está vacía")
    if len(expression) > MAX_EXPRESSION_LENGTH:
        raise CalculationError(f"Expresión demasiado larga (máx. {MAX_EXPRESSION_LENGTH} caracteres)")
    if angle_mode not in ("deg", "rad"):
        raise CalculationError("angle_mode debe ser 'deg' o 'rad'")

    functions = build_functions(angle_mode)
    names = dict(CONSTANTS)
    names["ans"] = ans if ans is not None else 0.0

    try:
        tree = ast.parse(_preprocess(expression), mode="eval")
    except SyntaxError as exc:
        raise CalculationError("Expresión mal formada") from exc

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise CalculationError("Sólo se permiten números")
            return node.value
        if isinstance(node, ast.Name):
            if node.id in names:
                return names[node.id]
            raise CalculationError(f"Nombre desconocido: '{node.id}'")
        if isinstance(node, ast.BinOp) and type(node.op) in BIN_OPS:
            return BIN_OPS[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in UNARY_OPS:
            return UNARY_OPS[type(node.op)](_eval(node.operand))
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in functions:
                name = getattr(node.func, "id", "?")
                raise CalculationError(f"Función no permitida: '{name}'")
            if node.keywords:
                raise CalculationError("No se permiten argumentos con nombre")
            args = [_eval(a) for a in node.args]
            try:
                return functions[node.func.id](*args)
            except TypeError as exc:
                raise CalculationError(f"Número de argumentos incorrecto para '{node.func.id}'") from exc
        raise CalculationError("Operación no permitida")

    try:
        result = _eval(tree)
    except CalculationError:
        raise
    except OverflowError as exc:
        raise CalculationError("Resultado demasiado grande") from exc
    except (ValueError, ArithmeticError) as exc:
        raise CalculationError(f"Error matemático: {exc}") from exc

    result = float(result)
    if math.isnan(result) or math.isinf(result):
        raise CalculationError("Resultado no definido o infinito")
    # Limpiar ruido de coma flotante (p. ej. sin(180°) = 1.2e-16)
    if abs(result) < 1e-12:
        result = 0.0
    return result


def format_result(value: float) -> str:
    """Representación legible del resultado."""
    if value == int(value) and abs(value) < 1e15:
        return str(int(value))
    text = f"{value:.12g}"
    return text
