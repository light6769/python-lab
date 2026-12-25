"""Tests for password_generator. Run: python3 -m unittest -v"""

import io
import string
import unittest
from contextlib import redirect_stderr, redirect_stdout

from password_generator import (
    AMBIGUOUS,
    DIGITS,
    LOWERCASE,
    SYMBOLS,
    UPPERCASE,
    WORDS,
    PasswordError,
    PasswordOptions,
    character_classes,
    estimate_entropy_bits,
    generate_passphrase,
    generate_password,
    main,
    passphrase_entropy_bits,
    password_strength,
    strength_label,
)


class GeneratePasswordTests(unittest.TestCase):
    def test_default_length(self):
        self.assertEqual(len(generate_password()), 16)

    def test_custom_length(self):
        for length in (4, 8, 32, 64):
            self.assertEqual(
                len(generate_password(PasswordOptions(length=length))), length
            )

    def test_every_selected_class_is_present(self):
        options = PasswordOptions(length=12)
        for _ in range(50):
            password = generate_password(options)
            self.assertTrue(any(c in LOWERCASE for c in password))
            self.assertTrue(any(c in UPPERCASE for c in password))
            self.assertTrue(any(c in DIGITS for c in password))
            self.assertTrue(any(c in SYMBOLS for c in password))

    def test_excluded_classes_never_appear(self):
        options = PasswordOptions(length=40, uppercase=False, symbols=False)
        password = generate_password(options)
        self.assertTrue(all(c in LOWERCASE + DIGITS for c in password))

    def test_digits_only(self):
        password = generate_password(
            PasswordOptions(
                length=10, lowercase=False, uppercase=False, symbols=False
            )
        )
        self.assertTrue(password.isdigit())

    def test_exclude_ambiguous(self):
        options = PasswordOptions(length=64, exclude_ambiguous=True)
        for _ in range(20):
            password = generate_password(options)
            self.assertFalse(any(c in AMBIGUOUS for c in password))

    def test_passwords_are_not_all_identical(self):
        results = {generate_password() for _ in range(20)}
        self.assertGreater(len(results), 1)

    def test_length_too_short(self):
        with self.assertRaises(PasswordError):
            generate_password(PasswordOptions(length=3))

    def test_length_too_long(self):
        with self.assertRaises(PasswordError):
            generate_password(PasswordOptions(length=257))

    def test_no_classes_selected(self):
        with self.assertRaises(PasswordError):
            generate_password(
                PasswordOptions(
                    lowercase=False, uppercase=False,
                    digits=False, symbols=False,
                )
            )

    def test_length_shorter_than_class_count(self):
        # 4 classes cannot each appear in a password validated below the
        # minimum length; a 4-char password with all classes must work.
        password = generate_password(PasswordOptions(length=4))
        self.assertEqual(len(password), 4)

    def test_character_classes_respect_options(self):
        classes = character_classes(
            PasswordOptions(symbols=False, exclude_ambiguous=True)
        )
        self.assertEqual(len(classes), 3)
        joined = "".join(classes)
        self.assertFalse(any(c in AMBIGUOUS for c in joined))
        self.assertTrue(all(c in string.ascii_letters + DIGITS for c in joined))


class PassphraseTests(unittest.TestCase):
    def test_word_count_and_separator(self):
        phrase = generate_passphrase(words=5)
        parts = phrase.split("-")
        self.assertEqual(len(parts), 5)
        self.assertTrue(all(part in WORDS for part in parts))

    def test_custom_separator_and_capitalize(self):
        phrase = generate_passphrase(words=4, separator=".", capitalize=True)
        parts = phrase.split(".")
        self.assertEqual(len(parts), 4)
        self.assertTrue(all(part[:1].isupper() for part in parts))

    def test_include_digit(self):
        phrase = generate_passphrase(words=3, include_digit=True)
        self.assertTrue(phrase.rsplit("-", 1)[-1].isdigit())

    def test_invalid_word_count(self):
        with self.assertRaises(PasswordError):
            generate_passphrase(words=2)
        with self.assertRaises(PasswordError):
            generate_passphrase(words=21)

    def test_word_list_has_no_duplicates(self):
        self.assertEqual(len(WORDS), len(set(WORDS)))


class StrengthTests(unittest.TestCase):
    def test_entropy_grows_with_length_and_pool(self):
        self.assertLess(
            estimate_entropy_bits("abcd", 26),
            estimate_entropy_bits("abcdefgh", 26),
        )
        self.assertLess(
            estimate_entropy_bits("abcdefgh", 26),
            estimate_entropy_bits("abcdefgh", 94),
        )

    def test_entropy_of_empty_or_tiny_pool_is_zero(self):
        self.assertEqual(estimate_entropy_bits("", 94), 0.0)
        self.assertEqual(estimate_entropy_bits("abcd", 1), 0.0)

    def test_strength_labels(self):
        self.assertEqual(strength_label(20), (0, "very weak"))
        self.assertEqual(strength_label(50), (1, "weak"))
        self.assertEqual(strength_label(70), (2, "reasonable"))
        self.assertEqual(strength_label(100), (3, "strong"))
        self.assertEqual(strength_label(128), (4, "excellent"))

    def test_default_password_is_strong(self):
        options = PasswordOptions()
        report = password_strength(generate_password(options), options)
        self.assertGreaterEqual(report.score, 3)
        self.assertGreater(report.entropy_bits, 80)

    def test_passphrase_entropy(self):
        self.assertGreater(
            passphrase_entropy_bits(6), passphrase_entropy_bits(4)
        )
        self.assertGreater(
            passphrase_entropy_bits(5, include_digit=True),
            passphrase_entropy_bits(5),
        )


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_cli_default(self):
        code, out, _ = self.run_cli([])
        self.assertEqual(code, 0)
        self.assertEqual(len(out.strip()), 16)

    def test_cli_count_and_length(self):
        code, out, _ = self.run_cli(["--length", "20", "--count", "3"])
        self.assertEqual(code, 0)
        lines = out.strip().splitlines()
        self.assertEqual(len(lines), 3)
        self.assertTrue(all(len(line) == 20 for line in lines))

    def test_cli_no_symbols(self):
        code, out, _ = self.run_cli(["--length", "30", "--no-symbols"])
        self.assertEqual(code, 0)
        self.assertFalse(any(c in SYMBOLS for c in out.strip()))

    def test_cli_passphrase_with_strength(self):
        code, out, _ = self.run_cli(
            ["--passphrase", "--words", "4", "--strength"]
        )
        self.assertEqual(code, 0)
        self.assertIn("strength:", out)
        self.assertEqual(len(out.splitlines()[0].split("-")), 4)

    def test_cli_invalid_length_reports_error(self):
        code, _, err = self.run_cli(["--length", "2"])
        self.assertEqual(code, 2)
        self.assertIn("Error:", err)

    def test_cli_invalid_count_reports_error(self):
        code, _, err = self.run_cli(["--count", "0"])
        self.assertEqual(code, 2)
        self.assertIn("Error:", err)


if __name__ == "__main__":
    unittest.main()
