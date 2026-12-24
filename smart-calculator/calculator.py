#!/usr/bin/env python3
"""Smart Calculator — a safe expression evaluator for the command line.

Expressions are parsed with Python's ``ast`` module and evaluated node by
node against an explicit allow-list. ``eval`` is never used, so arbitrary
code, attribute access, imports, and unknown names are rejected.

Examples:
    python3 calculator.py "2 + 3 * 4"
    python3 calculator.py "sqrt(144) + pi"
    python3 calculator.py            # interactive REPL
"""

from __future__ import annotations

import ast
import math
import operator
import sys
from typing import Callable

# Binary operators: symbol -> function
BINARY_OPERATORS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

UNARY_OPERATORS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

CONSTANTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
}

def _log(x: float, base: float = 10.0) -> float:
    """log(x) is base 10; log(x, base) uses the given base."""
    return math.log(x, base)


def _round(x: float, digits: float = 0) -> float:
    return float(round(x, int(digits)))


FUNCTIONS: dict[str, Callable[..., float]] = {
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    "log": _log,
    "ln": math.log,      # natural log
    "abs": abs,
    "round": _round,
    "floor": math.floor,
    "ceil": math.ceil,
    "exp": math.exp,
}


class CalculatorError(ValueError):
    """Raised for any invalid or unsafe expression."""


class Calculator:
    """Safe arithmetic expression evaluator with history."""

    def __init__(self) -> None:
        self.history: list[tuple[str, float]] = []
        self.ans: float | None = None

    # -- public API -----------------------------------------------------
    def evaluate(self, expression: str) -> float:
        """Evaluate *expression*, record it in history, return the result."""
        expression = expression.strip()
        if not expression:
            raise CalculatorError("Empty expression.")
        try:
            tree = ast.parse(expression, mode="eval")
        except SyntaxError as exc:
            raise CalculatorError(f"Invalid syntax: {exc.msg}") from exc
        result = self._eval_node(tree.body)
        if isinstance(result, bool) or not isinstance(result, (int, float)):
            raise CalculatorError("Expression did not produce a number.")
        result = float(result)
        if math.isnan(result) or math.isinf(result):
            raise CalculatorError("Result is not a finite number.")
        self.history.append((expression, result))
        self.ans = result
        return result

    def clear_history(self) -> None:
        self.history.clear()
        self.ans = None

    # -- internals ------------------------------------------------------
    def _eval_node(self, node: ast.AST) -> float:
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise CalculatorError(f"Unsupported value: {node.value!r}")
            return float(node.value)

        if isinstance(node, ast.BinOp):
            func = BINARY_OPERATORS.get(type(node.op))
            if func is None:
                raise CalculatorError(f"Unsupported operator: {type(node.op).__name__}")
            left = self._eval_node(node.left)
            right = self._eval_node(node.right)
            try:
                return float(func(left, right))
            except ZeroDivisionError as exc:
                raise CalculatorError("Division by zero.") from exc
            except OverflowError as exc:
                raise CalculatorError("Result is too large.") from exc

        if isinstance(node, ast.UnaryOp):
            func = UNARY_OPERATORS.get(type(node.op))
            if func is None:
                raise CalculatorError(f"Unsupported operator: {type(node.op).__name__}")
            return float(func(self._eval_node(node.operand)))

        if isinstance(node, ast.Name):
            name = node.id.lower()
            if name in CONSTANTS:
                return CONSTANTS[name]
            if name == "ans":
                if self.ans is None:
                    raise CalculatorError("'ans' is not set yet — calculate something first.")
                return self.ans
            raise CalculatorError(f"Unknown name: {node.id}")

        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                raise CalculatorError("Only simple function calls are allowed.")
            name = node.func.id.lower()
            func = FUNCTIONS.get(name)
            if func is None:
                raise CalculatorError(f"Unknown function: {node.func.id}")
            if node.keywords:
                raise CalculatorError("Keyword arguments are not supported.")
            args = [self._eval_node(arg) for arg in node.args]
            try:
                return float(func(*args))
            except ZeroDivisionError as exc:
                raise CalculatorError("Division by zero.") from exc
            except ValueError as exc:
                raise CalculatorError(f"Math error in {name}(): {exc}") from exc
            except TypeError as exc:
                raise CalculatorError(f"Wrong arguments for {name}(): {exc}") from exc
            except OverflowError as exc:
                raise CalculatorError("Result is too large.") from exc

        raise CalculatorError(f"Unsupported expression: {type(node).__name__}")


def format_result(value: float) -> str:
    """Format a result without trailing noise: 14.0 -> '14', 0.1+0.2 -> '0.3'."""
    if value == int(value) and abs(value) < 1e15:
        return str(int(value))
    return f"{value:.10g}"


HELP_TEXT = """\
Smart Calculator
----------------
Operators : +  -  *  /  //  %  **  and parentheses
Functions : sqrt sin cos tan asin acos atan log ln abs round floor ceil exp
Constants : pi  e  tau        (ans = last result)
Commands  : history | clear | help | quit

Examples:
  2 + 3 * 4
  (10 + 5) / 3
  sqrt(144) + 2**3
  sin(pi / 2)
  log(1000)
"""


def repl(calc: Calculator) -> int:
    print(HELP_TEXT)
    while True:
        try:
            line = input("calc> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line:
            continue
        command = line.lower()
        if command in {"quit", "exit", "q"}:
            return 0
        if command == "help":
            print(HELP_TEXT)
            continue
        if command == "history":
            if not calc.history:
                print("(no history yet)")
            for i, (expr, result) in enumerate(calc.history, 1):
                print(f"{i}. {expr} = {format_result(result)}")
            continue
        if command == "clear":
            calc.clear_history()
            print("History cleared.")
            continue
        try:
            result = calc.evaluate(line)
        except CalculatorError as exc:
            print(f"Error: {exc}")
        else:
            print(format_result(result))


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    calc = Calculator()
    if args:
        expression = " ".join(args)
        try:
            result = calc.evaluate(expression)
        except CalculatorError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(format_result(result))
        return 0
    return repl(calc)


if __name__ == "__main__":
    raise SystemExit(main())
