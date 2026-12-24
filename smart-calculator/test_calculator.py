"""Unit tests for the Smart Calculator. Run: python3 -m unittest -v"""

import math
import unittest

from calculator import Calculator, CalculatorError, format_result


class TestBasicArithmetic(unittest.TestCase):
    def setUp(self):
        self.calc = Calculator()

    def test_addition_and_precedence(self):
        self.assertEqual(self.calc.evaluate("2 + 3 * 4"), 14)

    def test_parentheses(self):
        self.assertEqual(self.calc.evaluate("(2 + 3) * 4"), 20)

    def test_subtraction_and_division(self):
        self.assertEqual(self.calc.evaluate("10 - 4"), 6)
        self.assertAlmostEqual(self.calc.evaluate("10 / 4"), 2.5)

    def test_floor_division_and_modulo(self):
        self.assertEqual(self.calc.evaluate("17 // 5"), 3)
        self.assertEqual(self.calc.evaluate("17 % 5"), 2)

    def test_power(self):
        self.assertEqual(self.calc.evaluate("2 ** 10"), 1024)
        self.assertAlmostEqual(self.calc.evaluate("9 ** 0.5"), 3)

    def test_unary_minus(self):
        self.assertEqual(self.calc.evaluate("-5 + 3"), -2)
        self.assertEqual(self.calc.evaluate("-(2 + 3)"), -5)


class TestFunctionsAndConstants(unittest.TestCase):
    def setUp(self):
        self.calc = Calculator()

    def test_sqrt(self):
        self.assertEqual(self.calc.evaluate("sqrt(144)"), 12)

    def test_trig_with_pi(self):
        self.assertAlmostEqual(self.calc.evaluate("sin(pi / 2)"), 1)
        self.assertAlmostEqual(self.calc.evaluate("cos(0)"), 1)
        self.assertAlmostEqual(self.calc.evaluate("tan(0)"), 0)

    def test_log_and_ln(self):
        self.assertAlmostEqual(self.calc.evaluate("log(1000)"), 3)
        self.assertAlmostEqual(self.calc.evaluate("ln(e)"), 1)
        self.assertAlmostEqual(self.calc.evaluate("log(8, 2)"), 3)

    def test_abs_and_round(self):
        self.assertEqual(self.calc.evaluate("abs(-7)"), 7)
        self.assertEqual(self.calc.evaluate("round(3.567, 2)"), 3.57)

    def test_constants(self):
        self.assertAlmostEqual(self.calc.evaluate("pi"), math.pi)
        self.assertAlmostEqual(self.calc.evaluate("e"), math.e)

    def test_nested_functions(self):
        self.assertEqual(self.calc.evaluate("sqrt(abs(-16)) + 1"), 5)


class TestHistoryAndAns(unittest.TestCase):
    def test_history_and_ans(self):
        calc = Calculator()
        calc.evaluate("2 + 3")
        self.assertEqual(calc.evaluate("ans * 4"), 20)
        self.assertEqual(len(calc.history), 2)
        self.assertEqual(calc.history[0], ("2 + 3", 5.0))

    def test_clear_history(self):
        calc = Calculator()
        calc.evaluate("1 + 1")
        calc.clear_history()
        self.assertEqual(calc.history, [])
        with self.assertRaises(CalculatorError):
            calc.evaluate("ans + 1")


class TestErrorsAndSafety(unittest.TestCase):
    def setUp(self):
        self.calc = Calculator()

    def test_division_by_zero(self):
        with self.assertRaises(CalculatorError):
            self.calc.evaluate("1 / 0")
        with self.assertRaises(CalculatorError):
            self.calc.evaluate("1 % 0")

    def test_invalid_syntax(self):
        with self.assertRaises(CalculatorError):
            self.calc.evaluate("2 +")
        with self.assertRaises(CalculatorError):
            self.calc.evaluate("")

    def test_unknown_name_and_function(self):
        with self.assertRaises(CalculatorError):
            self.calc.evaluate("foo + 1")
        with self.assertRaises(CalculatorError):
            self.calc.evaluate("unknown(1)")

    def test_math_domain_error(self):
        with self.assertRaises(CalculatorError):
            self.calc.evaluate("sqrt(-1)")

    def test_no_code_execution(self):
        # None of these may run; all must be rejected.
        for expr in [
            "__import__('os').system('echo hacked')",
            "open('/etc/passwd').read()",
            "[1, 2, 3][0]",
            "().__class__",
            "lambda x: x",
        ]:
            with self.assertRaises(CalculatorError, msg=expr):
                self.calc.evaluate(expr)


class TestFormatResult(unittest.TestCase):
    def test_format(self):
        self.assertEqual(format_result(14.0), "14")
        self.assertEqual(format_result(2.5), "2.5")
        self.assertEqual(format_result(0.1 + 0.2), "0.3")


if __name__ == "__main__":
    unittest.main()
