# Smart Calculator

**Day 1 of 30 — Python Lab**

A safe command-line calculator that evaluates full expressions like
`sqrt(144) + 2**3` or `sin(pi / 2)` — without ever using `eval()`.

Expressions are parsed with Python's `ast` module and checked node by node
against an explicit allow-list of operators, functions, and constants.
Anything else (imports, attribute access, unknown names, strings) is rejected.

## Features

- Operators: `+` `-` `*` `/` `//` `%` `**` and parentheses, with correct precedence
- Functions: `sqrt`, `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `log` (base 10), `ln`, `abs`, `round`, `floor`, `ceil`, `exp`
- Constants: `pi`, `e`, `tau`, plus `ans` for the last result
- Interactive REPL with `history`, `clear`, `help`, and `quit` commands
- One-shot CLI mode for scripts and quick answers
- Clear error messages (division by zero, invalid syntax, unknown function, math domain errors)
- No dependencies — Python 3 standard library only
- Unit tests covering arithmetic, functions, history, errors, and safety

## Usage

One-shot mode:

```bash
python3 calculator.py "2 + 3 * 4"
# 14

python3 calculator.py "sqrt(144) + 2**3"
# 20

python3 calculator.py "sin(pi / 2)"
# 1
```

Interactive mode:

```bash
python3 calculator.py
```

```text
calc> (10 + 5) / 3
5
calc> ans * 4
20
calc> log(1000)
3
calc> history
1. (10 + 5) / 3 = 5
2. ans * 4 = 20
3. log(1000) = 3
calc> 1 / 0
Error: Division by zero.
calc> quit
```

## Run the tests

```bash
python3 -m unittest -v
```

## How it works

1. `ast.parse(expression, mode="eval")` turns the text into a syntax tree.
2. Each node is checked: numbers, allowed binary/unary operators, known
   constants, and known function calls pass; everything else raises
   `CalculatorError`.
3. The result is stored in history and exposed as `ans`.

Because evaluation walks an allow-list instead of calling `eval()`, input
like `__import__('os').system(...)` is rejected safely — see
`test_no_code_execution` in the test suite.

## Requirements

- Python 3.10+
- No external packages

## Author

**light6769** — GitHub: [@light6769](https://github.com/light6769)

## License

This project is licensed under the MIT License. See the [LICENSE](../LICENSE) file for details.
