#!/usr/bin/env python3
"""Expense Tracker - track personal spending from the command line.

Expenses are stored in a plain JSON file. Amounts are handled with
``decimal.Decimal`` and stored as strings, so money is never rounded by
binary floating point. Writes are atomic: new content goes to a temporary
file in the same directory and is moved into place with ``os.replace``.

No external dependencies - Python 3.10+ standard library only.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

DEFAULT_FILE = "expenses.json"
ENV_VAR = "EXPENSE_FILE"
CENT = Decimal("0.01")


class ExpenseError(Exception):
    """Raised for invalid input or a corrupt/unreadable expense file."""


@dataclass
class Expense:
    id: int
    amount: str  # Decimal serialised as a string, e.g. "12.50"
    category: str
    date: str  # ISO date, YYYY-MM-DD
    note: str = ""

    @property
    def value(self) -> Decimal:
        return Decimal(self.amount)


# --------------------------------------------------------------------------
# Validation helpers
# --------------------------------------------------------------------------

def parse_amount(raw: str) -> Decimal:
    """Parse a positive money amount with at most two decimal places."""
    try:
        amount = Decimal(str(raw).strip())
    except (InvalidOperation, ValueError):
        raise ExpenseError(f"invalid amount: {raw!r}") from None
    if not amount.is_finite():
        raise ExpenseError(f"invalid amount: {raw!r}")
    if amount <= 0:
        raise ExpenseError("amount must be greater than zero")
    if amount != amount.quantize(CENT):
        raise ExpenseError("amount must have at most two decimal places")
    return amount.quantize(CENT)


def parse_date(raw: str) -> str:
    """Validate an ISO date string and return it normalised."""
    try:
        return date.fromisoformat(str(raw).strip()).isoformat()
    except ValueError:
        raise ExpenseError(f"invalid date (expected YYYY-MM-DD): {raw!r}") from None


def parse_month(raw: str) -> str:
    """Validate a YYYY-MM month string."""
    text = str(raw).strip()
    parts = text.split("-")
    if len(parts) != 2 or len(parts[0]) != 4 or len(parts[1]) != 2:
        raise ExpenseError(f"invalid month (expected YYYY-MM): {raw!r}")
    try:
        year, month = int(parts[0]), int(parts[1])
        date(year, month, 1)
    except ValueError:
        raise ExpenseError(f"invalid month (expected YYYY-MM): {raw!r}") from None
    return f"{year:04d}-{month:02d}"


def normalise_category(raw: str) -> str:
    category = " ".join(str(raw).strip().lower().split())
    if not category:
        raise ExpenseError("category must not be empty")
    if len(category) > 40:
        raise ExpenseError("category must be 40 characters or fewer")
    return category


def money(amount: Decimal) -> str:
    return f"{amount.quantize(CENT):.2f}"


# --------------------------------------------------------------------------
# Storage
# --------------------------------------------------------------------------

class ExpenseStore:
    """JSON-backed expense storage with stable, never-reused IDs."""

    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser()
        self.expenses: list[Expense] = []
        self.next_id = 1
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = self.path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ExpenseError(f"cannot read {self.path}: {exc}") from None
        if not raw.strip():
            return
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            raise ExpenseError(
                f"{self.path} is not valid JSON; refusing to overwrite it"
            ) from None
        if not isinstance(data, dict) or not isinstance(data.get("expenses"), list):
            raise ExpenseError(
                f"{self.path} has an unexpected format; refusing to overwrite it"
            )
        expenses: list[Expense] = []
        for entry in data["expenses"]:
            try:
                expense = Expense(
                    id=int(entry["id"]),
                    amount=money(parse_amount(entry["amount"])),
                    category=normalise_category(entry["category"]),
                    date=parse_date(entry["date"]),
                    note=str(entry.get("note", "")),
                )
            except (KeyError, TypeError, ValueError, ExpenseError):
                raise ExpenseError(
                    f"{self.path} contains an invalid expense entry; "
                    "refusing to overwrite it"
                ) from None
            expenses.append(expense)
        ids = [e.id for e in expenses]
        if len(ids) != len(set(ids)):
            raise ExpenseError(f"{self.path} contains duplicate expense IDs")
        self.expenses = sorted(expenses, key=lambda e: e.id)
        stored_next = data.get("next_id")
        highest = max(ids, default=0)
        if isinstance(stored_next, int) and stored_next > highest:
            self.next_id = stored_next
        else:
            self.next_id = highest + 1

    def save(self) -> None:
        payload = {
            "next_id": self.next_id,
            "expenses": [asdict(e) for e in self.expenses],
        }
        text = json.dumps(payload, indent=2) + "\n"
        parent = self.path.parent if str(self.path.parent) else Path(".")
        parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(parent), prefix=".expenses-", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
            os.replace(tmp_name, self.path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    # -- operations -------------------------------------------------------

    def add(
        self,
        amount: str,
        category: str,
        when: str | None = None,
        note: str = "",
    ) -> Expense:
        expense = Expense(
            id=self.next_id,
            amount=money(parse_amount(amount)),
            category=normalise_category(category),
            date=parse_date(when) if when else date.today().isoformat(),
            note=" ".join(str(note).strip().split()),
        )
        self.next_id += 1
        self.expenses.append(expense)
        self.save()
        return expense

    def delete(self, expense_id: int) -> Expense:
        for index, expense in enumerate(self.expenses):
            if expense.id == expense_id:
                removed = self.expenses.pop(index)
                self.save()
                return removed
        raise ExpenseError(f"no expense with ID {expense_id}")

    def filtered(
        self,
        month: str | None = None,
        category: str | None = None,
        search: str | None = None,
    ) -> list[Expense]:
        result = list(self.expenses)
        if month:
            wanted = parse_month(month)
            result = [e for e in result if e.date[:7] == wanted]
        if category:
            wanted_cat = normalise_category(category)
            result = [e for e in result if e.category == wanted_cat]
        if search:
            needle = search.strip().lower()
            result = [
                e
                for e in result
                if needle in e.note.lower() or needle in e.category
            ]
        return sorted(result, key=lambda e: (e.date, e.id))

    def summary(self, month: str | None = None) -> dict:
        """Totals overall (or for one month), broken down by category."""
        selected = self.filtered(month=month)
        by_category: dict[str, Decimal] = defaultdict(Decimal)
        for expense in selected:
            by_category[expense.category] += expense.value
        total = sum((e.value for e in selected), Decimal("0"))
        return {
            "month": parse_month(month) if month else None,
            "count": len(selected),
            "total": total.quantize(CENT),
            "by_category": dict(
                sorted(by_category.items(), key=lambda item: (-item[1], item[0]))
            ),
        }

    def export_csv(self, destination: str | Path, month: str | None = None) -> int:
        """Write expenses to a CSV file; returns the number of rows written."""
        rows = self.filtered(month=month)
        path = Path(destination).expanduser()
        if str(path.parent):
            path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["id", "date", "category", "amount", "note"])
            for expense in rows:
                writer.writerow(
                    [expense.id, expense.date, expense.category,
                     money(expense.value), expense.note]
                )
        return len(rows)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def format_expense(expense: Expense) -> str:
    line = (
        f"#{expense.id:<3} {expense.date}  {money(expense.value):>10}  "
        f"{expense.category}"
    )
    if expense.note:
        line += f"  - {expense.note}"
    return line


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="expense_tracker.py",
        description="Track personal expenses from the command line.",
    )
    parser.add_argument(
        "--file",
        default=os.environ.get(ENV_VAR, DEFAULT_FILE),
        help=f"expense JSON file (default: ${ENV_VAR} or {DEFAULT_FILE})",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="add an expense")
    p_add.add_argument("amount", help="amount, e.g. 12.50")
    p_add.add_argument("category", help="category, e.g. food")
    p_add.add_argument("-d", "--date", help="date YYYY-MM-DD (default: today)")
    p_add.add_argument("-n", "--note", default="", help="optional note")

    p_list = sub.add_parser("list", help="list expenses, oldest first")
    p_list.add_argument("--month", help="only this month, YYYY-MM")
    p_list.add_argument("-c", "--category", help="only this category")
    p_list.add_argument("-s", "--search", help="search notes and categories")

    p_delete = sub.add_parser("delete", help="delete an expense by ID")
    p_delete.add_argument("id", type=int, help="expense ID")

    p_summary = sub.add_parser("summary", help="totals by category")
    p_summary.add_argument("--month", help="only this month, YYYY-MM")

    p_export = sub.add_parser("export", help="export expenses to CSV")
    p_export.add_argument("destination", help="CSV file to write")
    p_export.add_argument("--month", help="only this month, YYYY-MM")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        store = ExpenseStore(args.file)

        if args.command == "add":
            expense = store.add(args.amount, args.category, args.date, args.note)
            print(
                f"Added #{expense.id}: {money(expense.value)} "
                f"{expense.category} on {expense.date}"
            )
        elif args.command == "list":
            expenses = store.filtered(args.month, args.category, args.search)
            if not expenses:
                print("No expenses found.")
            for expense in expenses:
                print(format_expense(expense))
            if expenses:
                total = sum((e.value for e in expenses), Decimal("0"))
                print(f"Total: {money(total)} ({len(expenses)} expenses)")
        elif args.command == "delete":
            removed = store.delete(args.id)
            print(
                f"Deleted #{removed.id}: {money(removed.value)} "
                f"{removed.category} on {removed.date}"
            )
        elif args.command == "summary":
            result = store.summary(args.month)
            heading = f"Summary for {result['month']}" if result["month"] else "Summary (all time)"
            print(heading)
            if not result["by_category"]:
                print("No expenses found.")
            for category, total in result["by_category"].items():
                print(f"{category:<20} {money(total):>10}")
            print(f"{'total':<20} {money(result['total']):>10}")
            print(f"expenses: {result['count']}")
        elif args.command == "export":
            count = store.export_csv(args.destination, args.month)
            print(f"Exported {count} expenses to {args.destination}")
    except ExpenseError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
