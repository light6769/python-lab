# Expense Tracker

**Python Lab Project**

A command-line expense tracker for personal spending. Expenses are stored
in a plain JSON file, so the data is easy to inspect, back up, or process
with other tools. Amounts are handled with Python's `decimal.Decimal` and
stored as strings, so totals are exact — three expenses of `0.10` total
`0.30`, never a floating-point approximation. Writes are atomic: new
content is written to a temporary file and moved into place, so an
interrupted write cannot leave a half-written expense file behind.

## Features

- Add, list, and delete expenses, each with an amount, category, date,
  and optional note
- Categories are normalised (`Food`, ` food ` and `FOOD` are one category)
- Monthly summary with totals broken down by category, largest first
- Filter listings by month, category, or a search term in notes/categories
- CSV export (all expenses or one month) for spreadsheets and analysis
- Amounts validated: positive, at most two decimal places — invalid input
  is rejected instead of being silently rounded
- Stable expense IDs that are never reused after a deletion
- Corrupt or invalid expense files are reported, never silently overwritten
- No dependencies — Python 3 standard library only
- Unit tests covering validation, storage, filtering, summaries, CSV
  export, and the CLI

## Usage

```bash
# Add expenses (date defaults to today)
python3 expense_tracker.py add 12.50 food -d 2026-12-01 -n Lunch
python3 expense_tracker.py add 3 transport -d 2026-12-02 -n "Bus fare"
python3 expense_tracker.py add 45 books

# List and summarise
python3 expense_tracker.py list
python3 expense_tracker.py summary --month 2026-12

# Filters
python3 expense_tracker.py list --month 2026-12
python3 expense_tracker.py list --category food
python3 expense_tracker.py list --search bus

# Export and delete
python3 expense_tracker.py export expenses.csv
python3 expense_tracker.py export december.csv --month 2026-12
python3 expense_tracker.py delete 2
```

Example session:

```text
$ python3 expense_tracker.py add 12.50 food -d 2026-12-01 -n Lunch
Added #1: 12.50 food on 2026-12-01
$ python3 expense_tracker.py add 3 transport -d 2026-12-02 -n "Bus fare"
Added #2: 3.00 transport on 2026-12-02
$ python3 expense_tracker.py add 45 books -d 2026-12-05
Added #3: 45.00 books on 2026-12-05
$ python3 expense_tracker.py list
#1   2026-12-01       12.50  food  - Lunch
#2   2026-12-02        3.00  transport  - Bus fare
#3   2026-12-05       45.00  books
Total: 60.50 (3 expenses)
$ python3 expense_tracker.py summary --month 2026-12
Summary for 2026-12
books                     45.00
food                      12.50
transport                  3.00
total                     60.50
expenses: 3
$ python3 expense_tracker.py export expenses.csv
Exported 3 expenses to expenses.csv
```

The exported CSV has `id,date,category,amount,note` columns:

```csv
id,date,category,amount,note
1,2026-12-01,food,12.50,Lunch
2,2026-12-02,transport,3.00,Bus fare
3,2026-12-05,books,45.00,
```

## Where expenses are stored

By default expenses go to `expenses.json` in the current directory. Use
`--file PATH` (before the subcommand) or set the `EXPENSE_FILE`
environment variable to keep separate files, for example one per year:

```bash
python3 expense_tracker.py --file ~/expenses-2026.json list
EXPENSE_FILE=~/expenses-2026.json python3 expense_tracker.py summary
```

## Commands

| Command | Description |
|---|---|
| `add AMOUNT CATEGORY [-d YYYY-MM-DD] [-n NOTE]` | Add an expense |
| `list [--month YYYY-MM] [-c CATEGORY] [-s TEXT]` | List expenses, oldest first, with a total |
| `delete ID` | Delete an expense |
| `summary [--month YYYY-MM]` | Totals by category, largest first |
| `export PATH [--month YYYY-MM]` | Export expenses to a CSV file |

## Run the tests

```bash
python3 -m unittest -v
```

## Requirements

- Python 3.10+
- No external packages

## Author

**light6769** — GitHub: [@light6769](https://github.com/light6769)

## License

This project is licensed under the MIT License. See the [LICENSE](../LICENSE) file for details.
