"""Tests for expense_tracker. Run with: python3 -m unittest -v"""

import csv
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

import expense_tracker as et


class TempStoreTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "expenses.json"
        self.store = et.ExpenseStore(self.path)

    def reload(self):
        return et.ExpenseStore(self.path)


class TestValidation(unittest.TestCase):
    def test_parse_amount_accepts_plain_and_decimal(self):
        self.assertEqual(et.parse_amount("12"), Decimal("12.00"))
        self.assertEqual(et.parse_amount("12.5"), Decimal("12.50"))
        self.assertEqual(et.parse_amount(" 0.01 "), Decimal("0.01"))

    def test_parse_amount_rejects_bad_input(self):
        for raw in ("", "abc", "0", "-5", "1.234", "NaN", "Infinity"):
            with self.assertRaises(et.ExpenseError, msg=raw):
                et.parse_amount(raw)

    def test_parse_date(self):
        self.assertEqual(et.parse_date("2026-12-27"), "2026-12-27")
        for raw in ("27-12-2026", "2026-02-30", "today", ""):
            with self.assertRaises(et.ExpenseError, msg=raw):
                et.parse_date(raw)

    def test_parse_month(self):
        self.assertEqual(et.parse_month("2026-12"), "2026-12")
        for raw in ("2026-13", "2026-00", "2026/12", "26-12", "2026-1"):
            with self.assertRaises(et.ExpenseError, msg=raw):
                et.parse_month(raw)

    def test_normalise_category(self):
        self.assertEqual(et.normalise_category("  Food   Court "), "food court")
        with self.assertRaises(et.ExpenseError):
            et.normalise_category("   ")


class TestStore(TempStoreTestCase):
    def test_add_and_persist(self):
        expense = self.store.add("12.50", "Food", "2026-12-01", "Lunch")
        self.assertEqual(expense.id, 1)
        self.assertEqual(expense.amount, "12.50")
        self.assertEqual(expense.category, "food")
        reloaded = self.reload()
        self.assertEqual(len(reloaded.expenses), 1)
        self.assertEqual(reloaded.expenses[0].note, "Lunch")

    def test_money_is_exact_not_float(self):
        for _ in range(3):
            self.store.add("0.10", "snacks", "2026-12-01")
        self.assertEqual(self.store.summary()["total"], Decimal("0.30"))

    def test_ids_are_never_reused_after_delete(self):
        self.store.add("1", "a", "2026-12-01")
        second = self.store.add("2", "b", "2026-12-02")
        self.store.delete(second.id)
        third = self.reload().add("3", "c", "2026-12-03")
        self.assertEqual(third.id, 3)

    def test_delete_missing_id_raises(self):
        with self.assertRaises(et.ExpenseError):
            self.store.delete(99)

    def test_invalid_add_does_not_write(self):
        with self.assertRaises(et.ExpenseError):
            self.store.add("-1", "food", "2026-12-01")
        self.assertFalse(self.path.exists())

    def test_corrupt_file_is_not_overwritten(self):
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(et.ExpenseError):
            et.ExpenseStore(self.path)
        self.assertEqual(self.path.read_text(encoding="utf-8"), "{not json")

    def test_unexpected_format_is_rejected(self):
        self.path.write_text(json.dumps([1, 2, 3]), encoding="utf-8")
        with self.assertRaises(et.ExpenseError):
            et.ExpenseStore(self.path)


class TestFilteringAndSummary(TempStoreTestCase):
    def setUp(self):
        super().setUp()
        self.store.add("10.00", "food", "2026-11-15", "Groceries")
        self.store.add("5.50", "food", "2026-12-02", "Coffee")
        self.store.add("20.00", "transport", "2026-12-03", "Bus pass")
        self.store.add("7.25", "transport", "2026-12-20", "Taxi")

    def test_filter_by_month(self):
        december = self.store.filtered(month="2026-12")
        self.assertEqual([e.id for e in december], [2, 3, 4])

    def test_filter_by_category_and_search(self):
        self.assertEqual(len(self.store.filtered(category="FOOD")), 2)
        self.assertEqual(
            [e.id for e in self.store.filtered(search="bus")], [3]
        )

    def test_list_is_sorted_by_date(self):
        self.store.add("1.00", "food", "2026-10-01", "Earlier")
        dates = [e.date for e in self.store.filtered()]
        self.assertEqual(dates, sorted(dates))

    def test_monthly_summary(self):
        result = self.store.summary(month="2026-12")
        self.assertEqual(result["count"], 3)
        self.assertEqual(result["total"], Decimal("32.75"))
        self.assertEqual(result["by_category"]["transport"], Decimal("27.25"))
        self.assertEqual(result["by_category"]["food"], Decimal("5.50"))
        # Largest category first.
        self.assertEqual(list(result["by_category"])[0], "transport")

    def test_summary_empty_month(self):
        result = self.store.summary(month="2027-01")
        self.assertEqual(result["count"], 0)
        self.assertEqual(result["total"], Decimal("0.00"))
        self.assertEqual(result["by_category"], {})


class TestCsvExport(TempStoreTestCase):
    def test_export_all_and_one_month(self):
        self.store.add("10.00", "food", "2026-11-15", "Groceries, weekly")
        self.store.add("5.50", "food", "2026-12-02", "Coffee")

        destination = Path(self.tmp.name) / "out" / "expenses.csv"
        self.assertEqual(self.store.export_csv(destination), 2)
        with destination.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.reader(handle))
        self.assertEqual(rows[0], ["id", "date", "category", "amount", "note"])
        self.assertEqual(rows[1][4], "Groceries, weekly")
        self.assertEqual(rows[2][3], "5.50")

        december = Path(self.tmp.name) / "december.csv"
        self.assertEqual(self.store.export_csv(december, month="2026-12"), 1)


class TestCli(TempStoreTestCase):
    def run_cli(self, *args):
        return et.main(["--file", str(self.path), *args])

    def test_add_list_summary_delete_flow(self):
        self.assertEqual(
            self.run_cli("add", "12.50", "food", "-d", "2026-12-01", "-n", "Lunch"), 0
        )
        self.assertEqual(self.run_cli("add", "3", "transport", "-d", "2026-12-02"), 0)
        self.assertEqual(self.run_cli("list", "--month", "2026-12"), 0)
        self.assertEqual(self.run_cli("summary", "--month", "2026-12"), 0)
        self.assertEqual(self.run_cli("delete", "1"), 0)
        self.assertEqual(len(self.reload().expenses), 1)

    def test_cli_reports_errors_with_exit_code_1(self):
        self.assertEqual(self.run_cli("add", "not-money", "food"), 1)
        self.assertEqual(self.run_cli("delete", "42"), 1)
        self.assertEqual(self.run_cli("summary", "--month", "2026-13"), 1)

    def test_cli_export(self):
        self.run_cli("add", "9.99", "books", "-d", "2026-12-05")
        destination = Path(self.tmp.name) / "export.csv"
        self.assertEqual(self.run_cli("export", str(destination)), 0)
        self.assertIn("9.99", destination.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
